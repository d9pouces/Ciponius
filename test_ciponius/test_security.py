import re

from django.test import Client

from test_ciponius.base import DataTestCase


class SecurityTest(DataTestCase):
    def test_csrf_protection(self):
        origin = {
            "Host": "testserver",
            "Origin": "https://testserver",
            "X-Forwarded-Proto": "https",
        }
        for url, data in [
            ("/ip/", {"ip": "8.8.8.8"}),
            ("/domain/", {"domain": "example.com"}),
            ("/download/", {"size": 5}),
        ]:
            with (
                self.subTest(url=url),
                self.assertLogs("django.security.csrf", "WARNING"),
            ):
                client = Client(enforce_csrf_checks=True)
                response = client.post(url, data, headers=origin)
                self.assertContains(response, "Formulaire refusé", status_code=403)
                token = re.search(
                    r'csrfmiddlewaretoken" value="(.+?)"', client.get(url).text
                )[1]
                data = {**data, "csrfmiddlewaretoken": token}
                response = client.post(url, data, headers=origin)
                self.assertEqual(response.status_code, 200)
                response.close()
                evil = {**origin, "Origin": "https://autre.org"}
                self.assertEqual(client.post(url, data, headers=evil).status_code, 403)
        cookie = client.cookies["csrftoken"]
        self.assertTrue(cookie["httponly"] and cookie["samesite"] == "Strict")

    def test_values_in_url_are_ignored(self):
        self.client.get("/ip/?ip=8.8.8.8")
        self.client.get("/domain/?domain=example.com")
        self.resolve.assert_not_called()
        self.assertContains(self.client.get("/download/?size=5"), "<form")

    def test_security_headers(self):
        for url in ("/", "/ip/?ip=8.8.8.8", "/ip", "/absente/", "/static/ciponius.css"):
            with self.subTest(url=url):
                response = self.client.get(url, headers={"Origin": "https://autre.org"})
                response.close()
                csp = response["Content-Security-Policy"]
                self.assertIn("default-src 'none'", csp)
                self.assertNotIn("unsafe", csp)
                for name, value in {
                    "Referrer-Policy": "same-origin",
                    "Cross-Origin-Opener-Policy": "same-origin",
                    "Cross-Origin-Resource-Policy": "same-origin",
                    "Cross-Origin-Embedder-Policy": "require-corp",
                    "X-Content-Type-Options": "nosniff",
                    "X-Frame-Options": "DENY",
                }.items():
                    self.assertEqual(response[name], value)
                self.assertIn("geolocation=()", response["Permissions-Policy"])
                self.assertNotIn("Access-Control-Allow-Origin", response)
        self.assertEqual(self.client.options("/").status_code, 405)

    def test_pages_are_never_cached(self):
        for url in ("/", "/ip/", "/ip/?ip=8.8.8.8", "/domain/", "/ip", "/absente/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertIn("no-store", response["Cache-Control"])
                self.assertIn("private", response["Cache-Control"])
                self.assertIn("Expires", response)
