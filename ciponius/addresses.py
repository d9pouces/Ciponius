"""Classification of an IP address, by computation only."""

import ipaddress

from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop

CGNAT = ipaddress.ip_network("100.64.0.0/10")  # RFC 6598
NAT64 = ipaddress.ip_network("64:ff9b::/96")  # RFC 6052
PRIVATE = [
    ipaddress.ip_network(network)
    for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
]


def embedded_ipv4(ip):
    """(mechanism, original IPv4) if the IPv6 address embeds an IPv4 one, else None."""
    if ip.version == 4:
        return None
    if ip.ipv4_mapped:
        return _("mapped IPv4"), ip.ipv4_mapped
    if ip.sixtofour:
        return "6to4", ip.sixtofour
    if ip.teredo:
        return "Teredo", ip.teredo[1]  # (server, client)
    if ip in NAT64:
        return "NAT64", ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return None


def kind(ip):
    """Untranslated kind of address."""
    if ip in CGNAT:
        return gettext_noop("CGNAT (shared by several subscribers)")
    if any(ip in network for network in PRIVATE):
        return gettext_noop("private")
    if ip.is_loopback:
        return gettext_noop("loopback")
    if ip.is_link_local:
        return gettext_noop("link-local")
    if ip.is_multicast:
        return gettext_noop("multicast")
    return gettext_noop("public") if ip.is_global else gettext_noop("reserved")


def describe(value):
    """(rows to display, public IP to look up or None).

    If the address embeds an IPv4 one, this original IPv4 is classified and looked up.
    """
    try:
        ip = ipaddress.ip_address(
            value.partition("%")[0]
        )  # without the interface (fe80::1%en0)
    except ValueError:
        return [
            (_("IP address"), value),
            (_("Address type"), _("invalid address")),
        ], None
    rows = [(_("IP address"), str(ip)), (_("IP version"), str(ip.version))]
    kind_label = _("Address type")
    if embedded := embedded_ipv4(ip):
        mechanism, ip = embedded
        rows += [
            (_("Encapsulation"), _("IPv4 embedded in IPv6 (%s)") % mechanism),
            (_("Original IPv4"), str(ip)),
        ]
        kind_label = _("Type of the original IPv4")
    address_kind = kind(ip)
    rows.append((kind_label, _(address_kind)))
    return rows, str(ip) if address_kind == "public" else None
