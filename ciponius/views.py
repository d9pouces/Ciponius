import os
from threading import BoundedSemaphore
from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.http.request import split_domain_port, validate_host
from django.shortcuts import render
from django.utils.cache import patch_vary_headers
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_http_methods, require_safe

from ciponius.addresses import KINDS, MECHANISMS
from ciponius.forms import DomainForm, DownloadForm, IPForm
from ciponius.lookups import ERRORS, ip_info, lookup_domain, lookup_ip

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


def get_client_ip(request):
    # Without nginx, fall back to the address of the TCP connection.
    return request.headers.get("X-Real-IP") or request.META.get("REMOTE_ADDR", "")


def addresses_table():
    """Table filled by addresses.js, or None if no URL is configured."""
    urls = [("IPv4", settings.IPV4_INFO_URL), ("IPv6", settings.IPV6_INFO_URL)]
    if not any(url for label, url in urls):
        return None
    return {
        "columns": [(label, url) for label, url in urls if url],
        "rows": [
            ("ip", _("IP address")),
            ("version", _("IP version")),
            ("encapsulation", _("Encapsulation")),
            ("original_ipv4", _("Original IPv4")),
            ("type", _("Address type")),
            ("ptr", _("Associated name (PTR)")),
            ("announced", _("Announced on the Internet (BGP)")),
            ("range", _("Range")),
            ("operator", _("Operator")),
            ("country", _("Operator country")),
            ("data_date", _("Data from")),
        ],
        "texts": {
            "types": KINDS,
            "mechanisms": MECHANISMS,
            "errors": ERRORS,
            "yes": _("yes"),
            "no": _("no"),
            "none": _("none"),
            "unavailable": _("not available"),
        },
    }


@require_safe
def home(request):
    def header(name):
        return request.headers.get(name) or _("not provided")

    client_ip = get_client_ip(request)
    addresses = addresses_table()
    sections = [
        *([] if addresses else lookup_ip(client_ip)),
        {
            "title": _("Connection encryption"),
            "rows": [(name, header(name)) for name in SSL_HEADERS],
        },
    ]
    context = {
        "title": _("Your connection"),
        "links": settings.LINKS,
        "addresses": addresses,
        "client_ip": client_ip,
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


@require_safe
def ip_api(request, value):
    form = IPForm({"ip": value})
    if not form.is_valid():
        return JsonResponse({"error": "invalid_ip"}, status=400)
    return JsonResponse(ip_info(form.cleaned_data["ip"]))


def is_own_origin(request, origin):
    """True for the pages of this site, whatever the name in ALLOWED_HOSTS used to open them."""
    parts = urlsplit(origin)
    host, _port = split_domain_port(parts.netloc.lower())
    return (
        parts.scheme == request.scheme
        and bool(host)
        and validate_host(host, settings.ALLOWED_HOSTS)
    )


@require_safe
def client_ip_api(request):
    """Same answer as ip_api, about the address of the client."""
    info = ip_info(get_client_ip(request))
    if info["type"] == "invalid":
        response = JsonResponse({"error": "invalid_ip"}, status=400)
    else:
        response = JsonResponse(info)
    # The home page calls this URL with another host name, to choose between IPv4 and IPv6.
    patch_vary_headers(response, ["Origin"])
    origin = request.headers.get("Origin", "")
    if is_own_origin(request, origin):
        response["Access-Control-Allow-Origin"] = origin
    return response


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
