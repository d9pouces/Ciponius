from threading import BoundedSemaphore
from unittest.mock import patch

from django.conf import settings

from test_ciponius.base import DataTestCase


class DownloadTest(DataTestCase):
    def test_download_page(self):
        response = self.client.get("/download/")
        self.assertContains(response, 'value="10000000"')
        self.assertContains(response, "Télécharger")
        for size in ("", "0", "-1", "abc", "1.5", str(settings.DOWNLOAD_MAX_SIZE + 1)):
            with self.subTest(size=size):
                response = self.client.post("/download/", {"size": size})
                self.assertContains(response, 'class="errorlist')

    def test_download(self):
        for size in (1, 999_999, 1_000_000, 1_000_001, 2_500_000):
            with self.subTest(size=size):
                response = self.client.post("/download/", {"size": size})
                self.assertEqual(len(b"".join(response)), size)
                self.assertEqual(response["Content-Length"], str(size))
                self.assertEqual(response["Content-Type"], "application/octet-stream")
                self.assertEqual(
                    response["Content-Disposition"],
                    f'attachment; filename="ciponius-{size}.bin"',
                )
                self.assertIn("no-store", response["Cache-Control"])

    def test_simultaneous_downloads_are_limited(self):
        def start():
            return self.client.post("/download/", {"size": 5})

        with patch("ciponius.views.download_slots", BoundedSemaphore(2)):
            first, second = start(), start()
            self.assertContains(start(), "Trop de téléchargements", status_code=503)
            first.close()  # interrupted before the first byte
            third = start()
            self.assertEqual(len(b"".join(third)), 5)
            second.close()
            third.close()
            self.assertEqual(start().status_code, 200)
