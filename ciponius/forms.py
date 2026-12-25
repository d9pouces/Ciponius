import re
from urllib.parse import urlsplit

from django import forms
from django.conf import settings
from django.core.validators import DomainNameValidator
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

INVALID_DOMAIN = _("Enter a valid domain name or URL.")


class IPForm(forms.Form):
    ip = forms.GenericIPAddressField(
        label=_("IP address"), widget=forms.TextInput(attrs={"placeholder": "8.8.8.8"})
    )


def extract_host(text):
    """Host name of a URL, with or without scheme (“example.com/page”)."""
    if not re.match(r"([a-z][a-z0-9+.-]*:)?//", text, re.IGNORECASE):
        text = f"//{text}"
    return urlsplit(text).hostname or ""


class DomainForm(forms.Form):
    domain = forms.CharField(
        label=_("Domain name or URL"),
        max_length=4096,
        widget=forms.TextInput(
            attrs={"placeholder": _("example.com or https://www.example.com/page")}
        ),
    )

    def clean_domain(self):
        """Returns the domain in lowercase ASCII form (punycode)."""
        try:
            host = extract_host(self.cleaned_data["domain"])
            domain = host.removesuffix(".").encode("idna").decode("ascii").lower()
        except ValueError:  # malformed URL or name that cannot be encoded
            raise forms.ValidationError(INVALID_DOMAIN)
        DomainNameValidator(accept_idna=False, message=INVALID_DOMAIN)(domain)
        return domain


class DownloadForm(forms.Form):
    size = forms.IntegerField(
        label=_("Size in bytes"),
        initial=min(10_000_000, settings.DOWNLOAD_MAX_SIZE),
        min_value=1,
        max_value=settings.DOWNLOAD_MAX_SIZE,
        help_text=format_lazy(
            _("1,000,000 bytes = 1 MB. Maximum: {size} MB."),
            size=f"{settings.DOWNLOAD_MAX_SIZE / 1e6:.10g}",
        ),
    )
