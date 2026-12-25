"""Parsing of the environment variables, with explicit errors at startup."""

import ipaddress
import json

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
