import base64
import hashlib
from pathlib import Path

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def stylesheet(name):
    """Link to a stylesheet, with the SRI digest of the served file."""
    digest = hashlib.sha384(Path(finders.find(name)).read_bytes()).digest()
    # The digest in the URL prevents an old cached version from being rejected by SRI.
    return format_html(
        '<link rel="stylesheet" href="{}?v={}" integrity="sha384-{}">',
        static(name),
        digest.hex()[:12],
        base64.b64encode(digest).decode(),
    )
