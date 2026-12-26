import base64
import hashlib
from pathlib import Path

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


def with_digest(html, name):
    """HTML element loading a static file, with the SRI digest of the served file."""
    digest = hashlib.sha384(Path(finders.find(name)).read_bytes()).digest()
    # The digest in the URL prevents an old cached version from being rejected by SRI.
    url = f"{static(name)}?v={digest.hex()[:12]}"
    return format_html(html, url, base64.b64encode(digest).decode())


@register.simple_tag
def stylesheet(name):
    return with_digest('<link rel="stylesheet" href="{}" integrity="sha384-{}">', name)


@register.simple_tag
def script(name):
    return with_digest('<script defer src="{}" integrity="sha384-{}"></script>', name)
