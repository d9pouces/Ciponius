from django.test import TestCase


class IndexTest(TestCase):
    def test_index(self):
        response = self.client.get("/")
        self.assertContains(response, "<h1>Ciponius</h1>", html=True)

    def test_admin_login(self):
        response = self.client.get("/admin/login/")
        self.assertEqual(response.status_code, 200)
