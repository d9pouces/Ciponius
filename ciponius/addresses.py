"""Classification of an IP address, by computation only."""

import ipaddress

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

CGNAT = ipaddress.ip_network("100.64.0.0/10")  # RFC 6598
NAT64 = ipaddress.ip_network("64:ff9b::/96")  # RFC 6052
PRIVATE = [
    ipaddress.ip_network(network)
    for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
]


# The codes are returned by the API, the labels are displayed on the pages.
KINDS = {
    "cgnat": gettext_lazy("CGNAT (shared by several subscribers)"),
    "private": gettext_lazy("private"),
    "loopback": gettext_lazy("loopback"),
    "link-local": gettext_lazy("link-local"),
    "multicast": gettext_lazy("multicast"),
    "public": gettext_lazy("public"),
    "reserved": gettext_lazy("reserved"),
    "invalid": gettext_lazy("invalid address"),
}
MECHANISMS = {
    "mapped": gettext_lazy("mapped IPv4"),
    "6to4": "6to4",
    "teredo": "Teredo",
    "nat64": "NAT64",
}


def embedded_ipv4(ip):
    """(mechanism, original IPv4) if the IPv6 address embeds an IPv4 one, else (None, None)."""
    if ip.version == 6:
        if ip.ipv4_mapped:
            return "mapped", ip.ipv4_mapped
        if ip.sixtofour:
            return "6to4", ip.sixtofour
        if ip.teredo:
            return "teredo", ip.teredo[1]  # (server, client)
        if ip in NAT64:
            return "nat64", ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return None, None


def kind(ip):
    if ip in CGNAT:
        return "cgnat"
    if any(ip in network for network in PRIVATE):
        return "private"
    if ip.is_loopback:
        return "loopback"
    if ip.is_link_local:
        return "link-local"
    if ip.is_multicast:
        return "multicast"
    return "public" if ip.is_global else "reserved"


def classify(value):
    """If the address embeds an IPv4 one, the type is the one of this original IPv4."""
    info = {
        "ip": value,
        "version": None,
        "encapsulation": None,
        "original_ipv4": None,
        "type": "invalid",
    }
    try:
        # Without the interface (fe80::1%en0).
        ip = ipaddress.ip_address(value.partition("%")[0])
    except ValueError:
        return info
    mechanism, original = embedded_ipv4(ip)
    return {
        "ip": str(ip),
        "version": ip.version,
        "encapsulation": mechanism,
        "original_ipv4": original and str(original),
        "type": kind(original or ip),
    }


def address_rows(info):
    """(label, value) pairs to display."""
    rows = [(_("IP address"), info["ip"])]
    if info["version"]:
        rows.append((_("IP version"), str(info["version"])))
    kind_label = _("Address type")
    if info["original_ipv4"]:
        mechanism = MECHANISMS[info["encapsulation"]]
        rows += [
            (_("Encapsulation"), _("IPv4 embedded in IPv6 (%s)") % mechanism),
            (_("Original IPv4"), info["original_ipv4"]),
        ]
        kind_label = _("Type of the original IPv4")
    return [*rows, (kind_label, str(KINDS[info["type"]]))]
