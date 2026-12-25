"""Lookups about an IP address (local data and reverse DNS) or a domain (DNS).

Each lookup function returns a list of (label, value) pairs.
"""

import ipaddress
import logging
from concurrent.futures import ThreadPoolExecutor

import dns.exception
import dns.rdatatype
import dns.resolver
from django.apps import apps
from django.conf import settings
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from ciponius import localdata
from ciponius.addresses import describe

logger = logging.getLogger(__name__)

TIMEOUT = 8  # seconds
REVERSE_DNS_TIMEOUT = 2  # shorter: every visit to the home page waits for it
DNS_TYPES = ["A", "AAAA", "CNAME", "MX", "NS", "TXT", "SOA", "CAA"]


def network(ip):
    date = date_format(localdata.updated_at())
    found = localdata.find_network(ip)
    if not found:
        return [(_("Announced on the Internet (BGP)"), _("no")), (_("Data from"), date)]
    start, end, asn, country, name = found
    return [
        (_("Announced on the Internet (BGP)"), _("yes")),
        (_("Range"), f"{start} – {end}"),
        (_("Operator"), f"AS{asn} – {name}"),
        (_("Operator country"), "" if country == "None" else country),
        (_("Data from"), date),
    ]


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


def dns_query(name, record_type, timeout=TIMEOUT):
    """One row with the records of this type, or the reason why there is none.

    Messages are lazy: this runs in threads which do not know the language of the request.
    """
    try:
        answer = resolve(name, record_type, timeout, raise_on_no_answer=False)
    except dns.resolver.NXDOMAIN:
        return [(record_type, gettext_lazy("no such name (NXDOMAIN)"))]
    except dns.exception.Timeout:
        return [(record_type, gettext_lazy("no answer from the DNS server"))]
    except dns.resolver.NoNameservers:
        return [(record_type, gettext_lazy("DNS server error"))]
    return [(record_type, "\n".join(dns_text(record) for record in answer.rrset or []))]


def reverse_dns(ip):
    return dns_query(
        ipaddress.ip_address(ip).reverse_pointer, "PTR", REVERSE_DNS_TIMEOUT
    )


def dns_records(domain):
    with ThreadPoolExecutor(len(DNS_TYPES)) as pool:
        results = pool.map(
            lambda record_type: dns_query(domain, record_type), DNS_TYPES
        )
        return [row for rows in results for row in rows]


def run(title, function, value):
    """Runs a lookup; a failing source must not hide the others."""
    section = {"title": title, "rows": [], "error": ""}
    try:
        section["rows"] = [(label, text) for label, text in function(value) if text]
    except FileNotFoundError:
        logger.error("Missing local data: run “manage.py update_data”")
        section["error"] = _("Missing local data: run “manage.py update_data”.")
    except Exception:  # unreadable data or misconfigured resolver
        logger.exception("Lookup failed: %s", title)
        section["error"] = _("Source unavailable or unreadable answer.")
    return section


def lookup_ip(ip):
    """Information about an IP address, from local data and reverse DNS."""
    rows, public_ip = describe(ip)
    address = {"title": _("Address"), "rows": rows}
    if (
        not public_ip
    ):  # no reverse DNS: it would reveal the names of the internal network
        return [address]
    ptr = run("PTR", reverse_dns, public_ip)
    name = (
        ptr["error"] or "\n".join(str(text) for label, text in ptr["rows"]) or _("none")
    )
    rows.append((_("Associated name (PTR)"), name))
    return [address, run(_("Network and operator"), network, public_ip)]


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

    def query(command):
        return [command.format(ip=ip, domain=domain) for ip in addresses]

    def openssl(port, alpn):
        command = f"openssl s_client -connect {server}:{port} -servername {server}"
        return [f"{command} -alpn {alpn} -brief </dev/null"]

    return [
        ("DNS over UDP", query("dig @{ip} {domain}"), ""),
        ("DNS over TCP", query("dig +tcp @{ip} {domain}"), ""),
        (
            "DNS over QUIC (DoQ)",
            query(f"kdig @{{ip}} {{domain}} +quic +tls-hostname={server}"),
            "",
        ),
        (
            "DNS over TLS (DoT)",
            query(f"kdig @{{ip}} {{domain}} +tls +tls-hostname={server}")
            + openssl(853, "dot"),
            "",
        ),
        (
            "DNS over HTTPS (DoH)",
            query(f"kdig @{{ip}} {{domain}} +https +tls-hostname={server}")
            + query("dig +https @{ip} {domain} AAAA")
            + openssl(443, "h2"),
            _("The +https option requires dig 9.18 or later."),
        ),
    ]


def lookup_domain(domain):
    sections = [run(_("DNS records of %s") % domain, dns_records, domain)]
    if settings.DNS_SERVER:
        title = _("Query %s from the command line") % settings.DNS_SERVER
        sections.append({"title": title, "commands": dns_commands(domain)})
    return sections
