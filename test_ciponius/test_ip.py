import dns.resolver
import dns.rrset

from test_ciponius.base import DataTestCase, FakeAnswer


class IPTest(DataTestCase):
    def test_ip(self):
        for ip in ("8.8.8.8", "2002:808:808::1"):  # the second one embeds the first one
            response = self.client.post("/ip/", {"ip": ip})
            self.assertContains(response, "AS15169")
            self.assertContains(response, "8.8.8.0 – 8.8.8.255")
            self.assertEqual(self.resolve.call_args.args[0], "8.8.8.8.in-addr.arpa.")
        response = self.client.post("/ip/", {"ip": "2001:4860:4860::8888"})
        self.assertContains(response, "GOOGLE-V6")
        response = self.client.post("/ip/", {"ip": "192.168.1.1"})
        self.assertContains(response, "privée")
        self.assertNotIn("192.in-addr", str(self.resolve.mock_calls))
        self.assertNotContains(response, "Réseau et opérateur")

    def test_same_ip_information_on_both_pages(self):
        for ip in (
            "8.8.8.8",
            "2001:4860:4860::8888",
            "2002:808:808::1",
            "10.0.0.1",
            "100.64.0.1",
        ):
            with self.subTest(ip=ip):
                home = self.client.get("/", headers={"X-Real-IP": ip})
                search = self.client.post("/ip/", {"ip": ip})
                self.assertEqual(
                    home.context["sections"][:-1], search.context["sections"]
                )
                rows = dict(home.context["sections"][0]["rows"])
                expected = None if ip.startswith("10") else "dns.google"
                self.assertEqual(rows.get("Nom associé (PTR)"), expected)

    def test_reverse_dns_errors_are_displayed(self):
        empty = FakeAnswer("A")
        for effect, message in [
            (dns.resolver.NXDOMAIN(), "NXDOMAIN"),
            (dns.resolver.LifetimeTimeout(timeout=1, errors=[]), "pas de réponse"),
            ([empty], "aucun"),
        ]:
            self.resolve.side_effect = effect
            response = self.client.post("/ip/", {"ip": "8.8.8.8"})
            rows = dict(response.context["sections"][0]["rows"])
            self.assertIn(message, rows["Nom associé (PTR)"])
            self.assertContains(response, "AS15169")

    def test_missing_data(self):
        self.path.unlink()
        with self.assertLogs("ciponius.lookups", "ERROR"):
            response = self.client.post("/ip/", {"ip": "8.8.8.8"})
        self.assertContains(response, "update_data")
        self.assertContains(response, "publique")
