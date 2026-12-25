"""Embedded data, downloaded by “manage.py update_data” and kept in memory."""

import gzip
import ipaddress
from bisect import bisect_right
from datetime import datetime
from threading import Lock

from django.conf import settings

ASN_FILE = "ip2asn-combined.tsv.gz"
ASN_URL = f"https://iptoasn.com/data/{ASN_FILE}"

_cache = None, []
_lock = Lock()


def parse(content):
    """Raw lines of the file: find_network only decodes the ones it compares."""
    return gzip.decompress(content).splitlines()


def load():
    """Content of the data file, read again only if it has been updated."""
    global _cache
    path = settings.DATA_DIR / ASN_FILE
    with _lock:
        key = path, path.stat().st_mtime_ns
        if _cache[0] != key:
            _cache = key, parse(path.read_bytes())
        return _cache[1]


def updated_at():
    return datetime.fromtimestamp((settings.DATA_DIR / ASN_FILE).stat().st_mtime)


def _sort_key(ip):
    return ip.version, int(ip)


def find_network(ip):
    """Range containing the address: (start, end, AS number, country, operator), or None."""
    ip = ipaddress.ip_address(ip)
    lines = load()  # sorted by start address, IPv4 then IPv6
    index = bisect_right(
        lines,
        _sort_key(ip),
        key=lambda line: _sort_key(
            ipaddress.ip_address(line.split(b"\t", 1)[0].decode())
        ),
    )
    if not index:
        return None
    start, end, asn, country, name = (
        lines[index - 1].decode(errors="replace").split("\t")
    )
    if asn == "0" or _sort_key(ip) > _sort_key(ipaddress.ip_address(end)):
        return None
    return start, end, asn, country, name
