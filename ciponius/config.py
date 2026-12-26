"""Parsing of the environment variables, with explicit errors at startup."""

import ipaddress
import json
import re
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


def parse_links(text):
    """List of (title, URL) from a JSON object: {"Title": "https://…", …}."""
    try:
        links = list(json.loads(text or "{}").items())
    except (ValueError, AttributeError):
        raise ImproperlyConfigured(
            'LINKS must be a JSON object: {"Title": "https://…"}'
        )
    for title, url in links:
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            raise ImproperlyConfigured(
                f"LINKS: the URL of “{title}” must start with http(s)://"
            )
    return links


def parse_resolvers(text):
    """IP addresses of the DNS resolvers, separated by commas."""
    try:
        return [str(ipaddress.ip_address(ip.strip())) for ip in text.split(",")]
    except ValueError as error:
        raise ImproperlyConfigured(f"DNS_RESOLVER must contain IP addresses: {error}")


def parse_info_url(name, text):
    """Absolute URL, whose origin can be written in the Content-Security-Policy header."""
    url = (text or "").strip()
    if url and not re.fullmatch(
        r"https?://[a-z0-9.-]+(:\d+)?(/\S*)?", url, re.IGNORECASE
    ):
        raise ImproperlyConfigured(
            f"{name} must be a URL such as https://ipv4.example.net/api/ip/"
        )
    return url


def origins(urls):
    return sorted(
        {"{0.scheme}://{0.netloc}".format(urlsplit(url)) for url in urls if url}
    )
