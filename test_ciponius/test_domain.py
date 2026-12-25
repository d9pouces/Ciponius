from unittest.mock import patch

import dns.resolver
import dns.rrset
from django.apps import apps
from django.test import override_settings
from django.utils.html import escape

from ciponius.forms import DomainForm
from ciponius.lookups import resolve_server
from test_ciponius.base import DataTestCase, FakeAnswer


class DomainTest(DataTestCase):
    def test_domain(self):
        response = self.client.post("/domain/", {"domain": "Example.COM."})
        self.assertContains(response, "Enregistrements DNS de example.com")
        self.assertContains(response, "v=spf1 -all")
        self.assertEqual(
            {call.args[0] for call in self.resolve.mock_calls}, {"example.com."}
        )

    def test_international_domain(self):
        response = self.client.post("/domain/", {"domain": "académie-française.fr"})
        self.assertContains(response, "DNS de xn--")

    def test_domain_is_extracted_from_url(self):
        for text in [
            "https://www.example.com/chemin/page.html?q=autre.org#ancre",
            "HTTPS://WWW.Example.COM",
            "http://user:secret@www.example.com:8080/",
            "ftp://www.example.com./",
            "//www.example.com/x",
            "www.example.com/x?u=https://autre.org/",
            "www.example.com:443",
            "www.example.com?q=1",
            "  https://www.example.com/  ",
        ]:
            with self.subTest(text=text):
                form = DomainForm({"domain": text})
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data["domain"], "www.example.com")

    def test_dns_errors_are_displayed(self):
        for error, message in [
            (dns.resolver.NXDOMAIN(), "NXDOMAIN"),
            (dns.resolver.LifetimeTimeout(timeout=1, errors=[]), "pas de réponse"),
            (dns.resolver.NoNameservers(), "erreur du serveur DNS"),
        ]:
            self.resolve.side_effect = error
            response = self.client.post("/domain/", {"domain": "example.com"})
            self.assertContains(response, message)

    def test_configured_resolvers_are_used(self):
        used = []

        def fake_resolve(resolver, name, record_type, **options):
            used.append([str(server) for server in resolver.nameservers])
            return FakeAnswer(record_type)

        with (
            override_settings(DNS_RESOLVERS=["192.0.2.1", "2001:db8::1"]),
            patch("dns.resolver.Resolver.resolve", fake_resolve),
        ):
            self.client.post("/domain/", {"domain": "example.com"})
            self.client.post("/ip/", {"ip": "8.8.8.8"})
        self.assertEqual(used, [["192.0.2.1", "2001:db8::1"]] * 9)


class DNSCommandsTest(DataTestCase):
    @override_settings(DNS_SERVER="dns.example.net")
    def test_dns_commands(self):
        config = apps.get_app_config("ciponius")
        ipv4, ipv6 = "192.0.2.53", "2001:db8::53"
        for addresses in ([ipv4, ipv6], [ipv4], [ipv6], ["dns.example.net"]):
            with (
                self.subTest(addresses=addresses),
                patch.object(config, "dns_server_addresses", addresses),
            ):
                response = self.client.post(
                    "/domain/", {"domain": "https://www.example.com/x"}
                )
                for port, alpn in ((853, "dot"), (443, "h2")):
                    command = (
                        f"openssl s_client -connect dns.example.net:{port}"
                        f" -servername dns.example.net -alpn {alpn} -brief </dev/null"
                    )
                    self.assertContains(
                        response, f"<code>{escape(command)}</code>", count=1
                    )
                for ip in addresses:
                    for command in (
                        f"dig @{ip} www.example.com",
                        f"dig +tcp @{ip} www.example.com",
                        f"kdig @{ip} www.example.com +quic +tls-hostname=dns.example.net",
                        f"kdig @{ip} www.example.com +tls +tls-hostname=dns.example.net",
                        f"kdig @{ip} www.example.com +https +tls-hostname=dns.example.net",
                        f"dig +https @{ip} www.example.com AAAA",
                    ):
                        self.assertContains(
                            response, f"<code>{escape(command)}</code>", count=1
                        )
                self.assertContains(response, "<code>", count=6 * len(addresses) + 2)
                self.assertContains(response, "dig 9.18 ou plus", count=1)

    @override_settings(DNS_SERVER="")
    def test_no_dns_commands_without_server(self):
        response = self.client.post("/domain/", {"domain": "example.com"})
        self.assertNotContains(response, "kdig")

    def test_resolve_server(self):
        ipv4 = dns.rrset.from_text("x.", 60, "IN", "A", "192.0.2.53")
        ipv6 = dns.rrset.from_text("x.", 60, "IN", "AAAA", "2001:db8::53")
        error = dns.resolver.NXDOMAIN()
        v4, v6 = "192.0.2.53", "2001:db8::53"
        for effect, expected in [
            ([ipv4, ipv6], [v4, v6]),
            ([ipv4, error], [v4]),
            ([error, ipv6], [v6]),
        ]:
            self.resolve.side_effect = effect
            self.assertEqual(resolve_server("dns.example.net"), expected)
        self.resolve.side_effect = error
        with self.assertLogs("ciponius.lookups", "ERROR"):
            self.assertEqual(resolve_server("dns.example.net"), ["dns.example.net"])
