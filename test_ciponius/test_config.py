from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from ciponius.config import origins, parse_info_url, parse_links, parse_resolvers


class ConfigTest(SimpleTestCase):
    def test_invalid_links(self):
        self.assertEqual(parse_links(None), [])
        for text in (
            "pas du json",
            '["https://x.test"]',
            '{"x": "javascript:alert(1)"}',
            '{"x": 1}',
        ):
            with self.subTest(text=text), self.assertRaises(ImproperlyConfigured):
                parse_links(text)

    def test_parse_resolvers(self):
        self.assertEqual(
            parse_resolvers("8.8.8.8, 2001:db8::1"), ["8.8.8.8", "2001:db8::1"]
        )
        for text in ("dns.example.net", "8.8.8.8,", "https://dns.example.net/"):
            with self.subTest(text=text), self.assertRaises(ImproperlyConfigured):
                parse_resolvers(text)

    def test_info_urls(self):
        self.assertEqual(parse_info_url("X", None), "")
        for url in ("https://ipv4.example.net/api/ip/", "http://localhost:8000/x?y=1"):
            self.assertEqual(parse_info_url("X", url), url)
        for text in (
            "ipv4.example.net",
            "ftp://x.test/",
            "/api/ip/",
            "https://a.test;script-src *",
            "https://user@a.test/",
        ):
            with self.subTest(text=text), self.assertRaises(ImproperlyConfigured):
                parse_info_url("X", text)
        urls = [
            "https://b.test:8443/x",
            "",
            "https://a.test/api/ip/",
            "https://a.test/",
        ]
        self.assertEqual(origins(urls), ["https://a.test", "https://b.test:8443"])
