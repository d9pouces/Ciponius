import base64
import hashlib
import re
from unittest.mock import patch

import dns.resolver
import dns.rrset
from django.test import Client, override_settings

from test_ciponius.base import DataTestCase


class PagesTest(DataTestCase):
    def test_language(self):
        for language, code, texts in [
            (
                "en-US,en;q=0.9",
                "en",
                ["Your connection", "not provided", "Address type"],
            ),
            ("fr-CA", "fr", ["Votre connexion", "non transmis", "Type d&#x27;adresse"]),
            ("de", "fr", ["Votre connexion"]),
        ]:
            with self.subTest(language=language):
                response = self.client.get("/", headers={"Accept-Language": language})
                self.assertContains(response, f'<html lang="{code}">')
                for text in texts:
                    self.assertContains(response, text)

    def test_dns_messages_are_translated(self):
        # DNS queries run in threads, which do not know the language of the request.
        self.resolve.side_effect = dns.resolver.NXDOMAIN()
        for language, text in [("en", "no such name"), ("fr", "nom inexistant")]:
            for url, data in (
                ("/domain/", {"domain": "example.com"}),
                ("/ip/", {"ip": "8.8.8.8"}),
            ):
                response = self.client.post(
                    url, data, headers={"Accept-Language": language}
                )
                self.assertContains(response, text)

    def test_stylesheets(self):
        with override_settings(IPV4_INFO_URL="https://ipv4.test/api/ip/"):
            html = self.client.get("/").text
        self.assertNotIn("<style", html)
        self.assertNotIn("style=", html)
        links = re.findall(r'(?:href|src)="([^"]+)" integrity="sha384-(.+?)">', html)
        self.assertEqual(len(links), 3)  # two stylesheets and one script
        for url, integrity in links:
            response = self.client.get(url)  # DEBUG is disabled here
            self.assertEqual(response.status_code, 200)
            self.assertRegex(response["Content-Type"], r"^text/(css|javascript)")
            digest = hashlib.sha384(b"".join(response)).digest()
            self.assertEqual(base64.b64encode(digest).decode(), integrity)
            response.close()

    def test_favicon(self):
        self.assertContains(
            self.client.get("/"), 'type="image/svg+xml" href="/static/favicon.svg"'
        )
        self.assertContains(self.client.get("/ip/"), '<img src="/static/favicon.svg"')
        response = self.client.get("/static/favicon.svg")
        self.assertEqual(response["Content-Type"], "image/svg+xml")
        self.assertNotIn(b"style=", b"".join(response))
        response.close()

    def test_privacy_notices(self):
        self.assertContains(self.client.get("/ip/"), "transmise à aucun site externe")
        self.assertContains(
            self.client.get("/domain/"), "communiqué à l&#x27;extérieur"
        )
        self.assertNotContains(self.client.get("/"), 'role="note"')

    def test_invalid_input_sends_no_request(self):
        for url, data in [
            ("/ip/", {}),
            ("/ip/", {"ip": ""}),
            ("/ip/", {"ip": "abc"}),
            ("/domain/", {}),
            ("/domain/", {"domain": "localhost"}),
            ("/domain/", {"domain": "a..b"}),
            ("/domain/", {"domain": "https:///chemin"}),
            ("/domain/", {"domain": "http://[::1"}),
            ("/domain/", {"domain": "http://8.8.8.8/"}),
        ]:
            with self.subTest(url=url, data=data):
                response = self.client.post(url, data) if data else self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual('class="errorlist' in response.text, bool(data))
        self.resolve.assert_not_called()

    def test_error_pages(self):
        with self.assertLogs("django.request", "WARNING"):
            response = self.client.get("/absente/")
        self.assertContains(response, "Page introuvable", status_code=404)
        self.assertContains(response, "pico.classless", status_code=404)
        with self.assertLogs("django.security.DisallowedHost", "ERROR"):
            response = self.client.get("/", headers={"Host": "autre.org"})
        self.assertContains(response, "Requête invalide", status_code=400)
        client = Client(raise_request_exception=False)
        with (
            patch("ciponius.views.lookup_ip", side_effect=RuntimeError("panne")),
            self.assertLogs("django.request", "ERROR") as logs,
        ):
            response = client.get("/", headers={"Accept-Language": "en"})
        self.assertContains(response, "Internal error", status_code=500)
        self.assertNotContains(response, "panne", status_code=500)
        self.assertIn("RuntimeError: panne", logs.output[0])

    def test_robots(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.text, "User-agent: *\nDisallow: /\n")
        self.assertEqual(response["Content-Type"], "text/plain")
