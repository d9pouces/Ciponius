import os
from threading import BoundedSemaphore

from django.conf import settings
from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_http_methods, require_safe

from ciponius.forms import DomainForm, DownloadForm, IPForm
from ciponius.lookups import lookup_domain, lookup_ip

# Headers added by nginx (see README.md).
SSL_HEADERS = [
    "X-Forwarded-Proto",
    "X-Forwarded-Protocol",
    "X-TLS-Cipher",
    "X-TLS-Early-Data",
    "X-TLS-Protocol",
    "X-TLS-Server-Name",
    "X-TLS-Session-Reused",
]


@require_safe
def home(request):
    def header(name):
        return request.headers.get(name) or _("not provided")

    # Without nginx, fall back to the address of the TCP connection.
    client_ip = request.headers.get("X-Real-IP") or request.META.get("REMOTE_ADDR", "")
    sections = [
        *lookup_ip(client_ip),
        {
            "title": _("Connection encryption"),
            "rows": [(name, header(name)) for name in SSL_HEADERS],
        },
    ]
    context = {
        "title": _("Your connection"),
        "links": settings.LINKS,
        "sections": sections,
    }
    return render(request, "page.html", context)


IP_NOTICE = gettext_lazy(
    "The IP address is not sent to any external site: the information comes from local data. "
    "Only the name associated with a public IP address (PTR) is requested from the DNS."
)
DOMAIN_NOTICE = gettext_lazy(
    "Warning: the domain name is sent to external DNS servers, which are queried to get its "
    "records."
)


form_page = require_http_methods(["GET", "HEAD", "POST"])


def search(request, title, notice, form_class, field, lookup):
    # POST forms: other sites cannot submit them, and the values are not kept in URLs and logs.
    form = form_class(request.POST if request.method == "POST" else None)
    sections = lookup(form.cleaned_data[field]) if form.is_valid() else []
    context = {"title": title, "notice": notice, "form": form, "sections": sections}
    return render(request, "page.html", context)


@form_page
def ip(request):
    return search(
        request, _("Look up an IP address"), IP_NOTICE, IPForm, "ip", lookup_ip
    )


@form_page
def domain(request):
    title = _("Look up a domain")
    return search(request, title, DOMAIN_NOTICE, DomainForm, "domain", lookup_domain)


# Each download keeps a server thread busy: they must not use all of them (see Dockerfile).
download_slots = BoundedSemaphore(8)


class RandomContent:
    """Random bytes, so that no compression on the way changes the amount of data sent.

    The same block is repeated: generating new data would be slower than some connections.
    Django calls close() at the end of the response, even if the client has disconnected.
    """

    def __init__(self, size):
        self.size = size
        self.closed = False

    def __iter__(self):
        block = os.urandom(min(self.size, 1_000_000))
        for start in range(0, self.size, len(block)):
            yield block[: self.size - start]

    def close(self):
        if not self.closed:
            self.closed = True
            download_slots.release()


@form_page
def download(request):
    form = DownloadForm(request.POST if request.method == "POST" else None)
    status = 200
    if form.is_valid():
        size = form.cleaned_data["size"]
        headers = {
            "Content-Length": size,
            "Content-Disposition": f'attachment; filename="ciponius-{size}.bin"',
        }
        if download_slots.acquire(blocking=False):
            content = RandomContent(size)
            return StreamingHttpResponse(
                content, content_type="application/octet-stream", headers=headers
            )
        form.add_error(
            None, _("Too many downloads in progress: try again in a moment.")
        )
        status = 503
    context = {
        "title": _("Download a test file"),
        "form": form,
        "submit": _("Download file"),
    }
    return render(request, "page.html", context, status=status)


@require_safe
def robots(request):
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")


def error_page(request, status, title, message):
    return render(
        request, "page.html", {"title": title, "message": message}, status=status
    )


def bad_request(request, exception):
    return error_page(
        request, 400, _("Invalid request"), _("The server cannot process it.")
    )


def permission_denied(request, exception):
    return error_page(
        request, 403, _("Access denied"), _("You cannot access this page.")
    )


def csrf_failure(request, reason=""):
    message = _(
        "The form has expired or cookies are blocked: reload the page and try again."
    )
    return error_page(request, 403, _("Form refused"), message)


def page_not_found(request, exception):
    return error_page(
        request, 404, _("Page not found"), _("This address does not exist.")
    )


def server_error(request):
    message = _("An unexpected error has occurred. Please try again later.")
    return error_page(request, 500, _("Internal error"), message)
