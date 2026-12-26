import os
from pathlib import Path

from django.core.management.utils import get_random_secret_key
from django.utils.csp import CSP

from ciponius.config import origins, parse_info_url, parse_links, parse_resolvers

BASE_DIR = Path(__file__).resolve().parent

DEBUG = os.environ.get("DEBUG") == "1"
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
# No session or signed cookie: a random key at each start is enough.
SECRET_KEY = os.environ.get("SECRET_KEY") or get_random_secret_key()

ROOT_URLCONF = "ciponius.urls"
INSTALLED_APPS = [
    "whitenoise.runserver_nostatic",  # same headers for the CSS in development
    "django.contrib.staticfiles",
    "ciponius",
]
MIDDLEWARE = [
    # Before WhiteNoise, to cover the CSS too.
    "ciponius.middleware.security_headers",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    # After WhiteNoise: pages are never cached, but the CSS can be.
    "django.views.decorators.cache.never_cache",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "OPTIONS": {
            "context_processors": ["django.template.context_processors.request"]
        },
    }
]

# URLs answering like /api/ip/, only reachable in IPv4 or in IPv6: the browser of the visitor calls
# them to display both of its addresses on the home page.
IPV4_INFO_URL = parse_info_url("IPV4_INFO_URL", os.environ.get("IPV4_INFO_URL"))
IPV6_INFO_URL = parse_info_url("IPV6_INFO_URL", os.environ.get("IPV6_INFO_URL"))

# Everything is forbidden, except what the pages need.
SECURE_CSP = {
    "default-src": [CSP.NONE],
    "style-src": [CSP.SELF],
    "img-src": [CSP.SELF, "data:"],  # favicon, and icons embedded in Pico CSS
    "form-action": [CSP.SELF],
    "base-uri": [CSP.NONE],
    "frame-ancestors": [CSP.NONE],
}
if IPV4_INFO_URL or IPV6_INFO_URL:  # the only use of JavaScript
    SECURE_CSP["script-src"] = [CSP.SELF]
    SECURE_CSP["connect-src"] = origins([IPV4_INFO_URL, IPV6_INFO_URL])
# Nothing is sent to other sites. "no-referrer" would also hide the origin of our own forms, which
# the CSRF protection needs.
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
# Set by nginx: the CSRF protection has to know that the original request uses HTTPS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = "ciponius.views.csrf_failure"
WHITENOISE_ALLOW_ALL_ORIGINS = False  # otherwise WhiteNoise allows every site (CORS)

DATA_DIR = Path(os.environ.get("DATA_DIR") or BASE_DIR.parent / "data")
# Resolvers queried by the application (not those of the machine, which may know internal names).
DNS_RESOLVERS = parse_resolvers(os.environ.get("DNS_RESOLVER") or "8.8.8.8")
# DNS server used in the example commands; its IPs are resolved at startup (apps.py).
DNS_SERVER = os.environ.get("DNS_SERVER", "").strip().removesuffix(".")
LINKS = parse_links(os.environ.get("LINKS"))  # displayed on the home page
# Largest file that the download page can generate, in bytes.
DOWNLOAD_MAX_SIZE = int(os.environ.get("DOWNLOAD_MAX_SIZE") or 1_000_000_000)
DATABASES = {}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}}

# By default, Django does not log errors when DEBUG is disabled.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "[{asctime}] [{levelname}] {name}: {message}",
            "style": "{",
        }
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "default"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL") or "INFO"},
    "loggers": {"django": {"handlers": [], "level": "NOTSET", "propagate": True}},
}

STATIC_URL = "static/"
WHITENOISE_USE_FINDERS = True  # serves the project files, without collectstatic

# The browser chooses the language; French is used if it accepts neither.
LANGUAGE_CODE = "fr"
LANGUAGES = [("en", "English"), ("fr", "Français")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "UTC"
USE_TZ = True
