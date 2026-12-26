import dns.resolver
from django.test import override_settings

from ciponius.lookups import lookup_ip
from test_ciponius.base import DataTestCase


class IPAPITest(DataTestCase):
    def get(self, ip):
        response = self.client.get(f"/api/ip/{ip}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertIn("no-store", response["Cache-Control"])
        return response.json()

    def test_public_ip(self):
        info = self.get("8.8.8.8")
        self.assertRegex(info["network"].pop("data_date"), r"^\d{4}-\d\d-\d\d$")
        expected = {
            "ip": "8.8.8.8",
            "version": 4,
            "encapsulation": None,
            "original_ipv4": None,
            "type": "public",
            "ptr": ["dns.google"],
            "network": {
                "announced": True,
                "first_ip": "8.8.8.0",
                "last_ip": "8.8.8.255",
                "asn": 15169,
                "operator": "GOOGLE - Google LLC",
                "country": "US",
            },
            "errors": {},
        }
        self.assertEqual(info, expected)

    def test_embedded_ip(self):
        info = self.get("2002:808:808::1")
        self.assertEqual(info["encapsulation"], "6to4")
        self.assertEqual(info["original_ipv4"], "8.8.8.8")
        self.assertEqual(info["network"]["asn"], 15169)

    def test_non_public_ip(self):
        for ip, kind in [("10.0.0.1", "private"), ("100.64.0.1", "cgnat")]:
            info = self.get(ip)
            self.assertEqual(info["type"], kind)
            self.assertIsNone(info["ptr"])
            self.assertIsNone(info["network"])
        self.resolve.assert_not_called()

    def test_not_announced(self):
        info = self.get("9.0.0.1")
        self.assertFalse(info["network"]["announced"])
        self.assertIsNone(info["network"]["asn"])

    def test_same_information_as_the_pages(self):
        """Each value displayed on the page is in the answer of the API."""
        for ip in ("8.8.8.8", "2001:4860:4860::8888", "2002:808:808::1"):
            with self.subTest(ip=ip):
                info = self.get(ip)
                texts = " ".join(
                    text for section in lookup_ip(ip) for _, text in section["rows"]
                )
                self.assertIn(info["ip"], texts)
                self.assertIn(info["ptr"][0], texts)
                for key in ("first_ip", "last_ip", "asn", "operator", "country"):
                    self.assertIn(str(info["network"][key]), texts)

    def test_errors(self):
        self.path.unlink()
        self.resolve.side_effect = dns.resolver.NXDOMAIN()
        with self.assertLogs("ciponius.lookups", "ERROR"):
            info = self.get("8.8.8.8")
        self.assertEqual(info["errors"], {"ptr": "nxdomain", "network": "missing_data"})
        self.assertEqual(info["type"], "public")

    def test_invalid_ip(self):
        for ip in ("abc", "8.8.8", "8.8.8.8.8", "example.com"):
            with self.subTest(ip=ip):
                response = self.client.get(f"/api/ip/{ip}")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"error": "invalid_ip"})
        self.resolve.assert_not_called()


class ClientIPAPITest(DataTestCase):
    url = "/api/ip/"

    def test_same_answer_as_for_any_ip(self):
        for ip in ("8.8.8.8", "2001:4860:4860::8888", "10.0.0.1"):
            response = self.client.get(self.url, headers={"X-Real-IP": ip})
            self.assertEqual(response.json(), self.client.get(f"/api/ip/{ip}").json())
        self.assertEqual(self.client.get(self.url).json()["ip"], "127.0.0.1")
        response = self.client.get(self.url, headers={"X-Real-IP": "abc"})
        self.assertEqual(response.status_code, 400)

    @override_settings(ALLOWED_HOSTS=["ip.test", "ipv4.test"])
    def test_only_the_site_itself_can_read_the_answer(self):
        def allowed(url, origin):
            headers = {
                "Host": "ipv4.test",
                "X-Forwarded-Proto": "https",
                "Origin": origin,
            }
            response = self.client.get(url, headers=headers)
            self.assertEqual(response.status_code, 200)
            return response.get("Access-Control-Allow-Origin")

        for origin in ("https://ip.test", "https://ip.test:8443"):
            self.assertEqual(allowed(self.url, origin), origin)
        for origin in (
            "https://autre.org",
            "https://ip.test.autre.org",
            "http://ip.test",
            "null",
        ):
            with self.subTest(origin=origin):
                self.assertIsNone(allowed(self.url, origin))
        self.assertIsNone(allowed("/api/ip/8.8.8.8", "https://ip.test"))
        self.assertIn(
            "Origin", self.client.get(self.url, headers={"Host": "ip.test"})["Vary"]
        )
