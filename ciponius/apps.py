from django.apps import AppConfig
from django.conf import settings


class CiponiusConfig(AppConfig):
    name = "ciponius"
    dns_server_addresses = ()

    def ready(self):
        from ciponius.lookups import resolve_server

        if settings.DNS_SERVER:
            self.dns_server_addresses = resolve_server(settings.DNS_SERVER)
