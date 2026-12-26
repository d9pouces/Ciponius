from django.test import override_settings

from ciponius.config import parse_links
from test_ciponius.base import DataTestCase


class HomeTest(DataTestCase):
    def test_home(self):
        ssl = {
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Protocol": "HTTP/2.0",
            "X-TLS-Cipher": "TLS_AES_256_GCM_SHA384",
            "X-TLS-Early-Data": "1",
            "X-TLS-Protocol": "TLSv1.3",
            "X-TLS-Server-Name": "<i>ip.example.com",
            "X-TLS-Session-Reused": "r",
        }
        headers = {**ssl, "X-Real-IP": "192.0.2.7", "User-Agent": "navigateur-secret"}
        response = self.client.get("/", REMOTE_ADDR="198.51.100.1", headers=headers)
        client, ssl_section = response.context["sections"]
        self.assertEqual(client["rows"][0], ("Adresse IP", "192.0.2.7"))
        self.assertEqual(dict(ssl_section["rows"]), ssl)
        self.assertContains(response, "&lt;i&gt;ip.example.com")
        self.assertNotContains(response, "navigateur-secret")
        self.assertNotContains(response, "198.51.100.1")

    def test_home_without_proxy(self):
        response = self.client.get("/", REMOTE_ADDR="198.51.100.1")
        self.assertContains(response, "198.51.100.1")
        self.assertContains(response, "non transmis", count=7)

    def test_invalid_client_ip(self):
        self.assertContains(
            self.client.get("/", headers={"X-Real-IP": "abc"}), "adresse invalide"
        )
        self.resolve.assert_not_called()

    def test_links(self):
        links = parse_links(
            '{"Doc <1>": "https://example.com/?a=1&b=2", "Wiki": "http://wiki.test/"}'
        )
        with override_settings(LINKS=links):
            response = self.client.get("/")
        self.assertContains(
            response,
            '<a href="https://example.com/?a=1&amp;b=2">Doc &lt;1&gt;</a>',
            count=1,
        )
        self.assertLess(response.text.index("Doc "), response.text.index("Wiki"))
        self.assertLess(response.text.index("<aside>"), response.text.index("<h1>"))
        with override_settings(LINKS=[]):
            self.assertNotContains(self.client.get("/"), "<aside>")

    def test_addresses_table(self):
        urls = {
            "IPV4_INFO_URL": "https://ipv4.test/api/ip/",
            "IPV6_INFO_URL": "https://ipv6.test/api/ip/?a=1&b=2",
        }
        with override_settings(**urls):
            response = self.client.get("/", headers={"X-Real-IP": "8.8.8.8"})
        self.assertContains(response, 'data-url="https://ipv4.test/api/ip/">IPv4</th>')
        self.assertContains(
            response, 'data-url="https://ipv6.test/api/ip/?a=1&amp;b=2">IPv6</th>'
        )
        self.assertContains(response, "8.8.8.8", count=1)  # without JavaScript
        texts = response.context["addresses"]["texts"]
        self.assertEqual(str(texts["types"]["public"]), "publique")
        self.assertEqual(len(response.context["sections"]), 1)
        self.resolve.assert_not_called()
        with override_settings(IPV4_INFO_URL=urls["IPV4_INFO_URL"]):
            self.assertNotContains(self.client.get("/"), "IPv6</th>")
        response = self.client.get("/")
        self.assertNotContains(response, "<script")
        self.assertNotContains(response, 'id="addresses"')
