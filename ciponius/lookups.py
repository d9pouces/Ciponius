"""Lookups about an IP address (local data and reverse DNS) or a domain (DNS)."""

import ipaddress
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import dns.exception
import dns.rdatatype
import dns.resolver
from django.apps import apps
from django.conf import settings
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from ciponius import localdata
from ciponius.addresses import address_rows, classify

logger = logging.getLogger(__name__)

TIMEOUT = 8  # seconds
REVERSE_DNS_TIMEOUT = 2  # shorter: every visit to the home page waits for it
DNS_TYPES = ["A", "AAAA", "CNAME", "MX", "NS", "TXT", "SOA", "CAA"]

# The codes are returned by the API, the messages are displayed on the pages.
ERRORS = {
    "nxdomain": gettext_lazy("no such name (NXDOMAIN)"),
    "timeout": gettext_lazy("no answer from the DNS server"),
    "server_error": gettext_lazy("DNS server error"),
    "missing_data": gettext_lazy("Missing local data: run “manage.py update_data”."),
    "unavailable": gettext_lazy("Source unavailable or unreadable answer."),
}


def query(function, *args):
    """(result, None) or (None, error code): a failing source must not hide the others."""
    try:
        return function(*args), None
    except dns.resolver.NXDOMAIN:
        return None, "nxdomain"
    except dns.exception.Timeout:
        return None, "timeout"
    except dns.resolver.NoNameservers:
        return None, "server_error"
    except FileNotFoundError:
        logger.error("Missing local data: run “manage.py update_data”")
        return None, "missing_data"
    except Exception:  # unreadable data or misconfigured resolver
        logger.exception("Lookup failed: %s%s", function.__name__, args)
        return None, "unavailable"


def dns_text(record):
    if record.rdtype == dns.rdatatype.TXT:  # text split into 255-byte chunks
        return b"".join(record.strings).decode(errors="replace")
    if record.rdtype == dns.rdatatype.PTR:
        return record.target.to_text(omit_final_dot=True)
    return record.to_text()


def resolve(name, record_type, timeout=TIMEOUT, **options):
    """Queries the configured resolvers, trying the next one after a second without answer."""
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = settings.DNS_RESOLVERS
    resolver.timeout = 1
    return resolver.resolve(f"{name}.", record_type, lifetime=timeout, **options)


def dns_values(name, record_type, timeout=TIMEOUT):
    answer = resolve(name, record_type, timeout, raise_on_no_answer=False)
    return [dns_text(record) for record in answer.rrset or []]


def reverse_dns(ip):
    name = ipaddress.ip_address(ip).reverse_pointer
    return dns_values(name, "PTR", REVERSE_DNS_TIMEOUT)


def network(ip):
    found = localdata.find_network(ip)
    start, end, asn, country, name = found or [None] * 5
    return {
        "announced": bool(found),
        "first_ip": start,
        "last_ip": end,
        "asn": asn and int(asn),
        "operator": name,
        "country": None if country == "None" else country,
        "data_date": localdata.updated_at().date().isoformat(),
    }


def ip_info(ip):
    """Everything that is known about an IP address, independently of the language.

    The pages and the API only use this function, so that they give the same information.
    """
    info = {**classify(ip), "ptr": None, "network": None, "errors": {}}
    # No reverse DNS for the others: it would reveal the names of the internal network.
    if info["type"] == "public":
        public_ip = info["original_ipv4"] or info["ip"]
        for key, function in (("ptr", reverse_dns), ("network", network)):
            info[key], error = query(function, public_ip)
            if error:
                info["errors"][key] = error
    return info


def network_rows(info):
    data_date = (_("Data from"), date_format(date.fromisoformat(info["data_date"])))
    if not info["announced"]:
        return [(_("Announced on the Internet (BGP)"), _("no")), data_date]
    rows = [
        (_("Announced on the Internet (BGP)"), _("yes")),
        (_("Range"), f"{info['first_ip']} – {info['last_ip']}"),
        (_("Operator"), f"AS{info['asn']} – {info['operator']}"),
        (_("Operator country"), info["country"]),
        data_date,
    ]
    return [(label, text) for label, text in rows if text]


def lookup_ip(ip):
    """Sections to display about an IP address."""
    info = ip_info(ip)
    errors = {key: str(ERRORS[code]) for key, code in info["errors"].items()}
    rows = address_rows(info)
    sections = [{"title": _("Address"), "rows": rows}]
    if info["type"] == "public":
        name = errors.get("ptr") or "\n".join(info["ptr"]) or _("none")
        rows.append((_("Associated name (PTR)"), name))
        sections.append(
            {
                "title": _("Network and operator"),
                "rows": network_rows(info["network"]) if info["network"] else [],
                "error": errors.get("network", ""),
            }
        )
    return sections


def dns_records(domain):
    with ThreadPoolExecutor(len(DNS_TYPES)) as pool:
        results = pool.map(lambda kind: query(dns_values, domain, kind), DNS_TYPES)
        rows = [
            (kind, ERRORS[error] if error else "\n".join(values))
            for kind, (values, error) in zip(DNS_TYPES, results, strict=True)
        ]
    return [(kind, text) for kind, text in rows if text]


def resolve_server(fqdn):
    """Addresses of the DNS server, in IPv4 and IPv6 when available.

    Without any address, its name is used instead: dig and kdig also accept it.
    """
    addresses = []
    for record_type in ("A", "AAAA"):
        try:
            addresses.append(resolve(fqdn, record_type)[0].to_text())
        except dns.exception.DNSException:
            continue
    if not addresses:
        logger.error("Unable to resolve the DNS server %s", fqdn)
    return addresses or [fqdn]


def dns_commands(domain):
    """(protocol, commands, note) to query the configured DNS server."""
    server = settings.DNS_SERVER
    addresses = apps.get_app_config("ciponius").dns_server_addresses

    def for_each_ip(command):
        return [command.format(ip=ip, domain=domain) for ip in addresses]

    def openssl(port, alpn):
        command = f"openssl s_client -connect {server}:{port} -servername {server}"
        return [f"{command} -alpn {alpn} -brief </dev/null"]

    return [
        ("DNS over UDP", for_each_ip("dig @{ip} {domain}"), ""),
        ("DNS over TCP", for_each_ip("dig +tcp @{ip} {domain}"), ""),
        (
            "DNS over QUIC (DoQ)",
            for_each_ip(f"kdig @{{ip}} {{domain}} +quic +tls-hostname={server}"),
            "",
        ),
        (
            "DNS over TLS (DoT)",
            for_each_ip(f"kdig @{{ip}} {{domain}} +tls +tls-hostname={server}")
            + openssl(853, "dot"),
            "",
        ),
        (
            "DNS over HTTPS (DoH)",
            for_each_ip(f"kdig @{{ip}} {{domain}} +https +tls-hostname={server}")
            + for_each_ip("dig +https @{ip} {domain} AAAA")
            + openssl(443, "h2"),
            _("The +https option requires dig 9.18 or later."),
        ),
    ]


def lookup_domain(domain):
    title = _("DNS records of %s") % domain
    sections = [{"title": title, "rows": dns_records(domain)}]
    if settings.DNS_SERVER:
        title = _("Query %s from the command line") % settings.DNS_SERVER
        sections.append({"title": title, "commands": dns_commands(domain)})
    return sections
