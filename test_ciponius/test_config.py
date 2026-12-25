from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from ciponius.config import parse_links, parse_resolvers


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
