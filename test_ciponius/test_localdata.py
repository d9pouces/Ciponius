import gzip
import io
import os
from unittest.mock import patch

from django.core.management import CommandError, call_command

from ciponius import localdata
from test_ciponius.base import ASN_CONTENT, ASN_LINES, DataTestCase


class LocalDataTest(DataTestCase):
    def test_find_network_boundaries(self):
        for ip, start in [
            ("8.8.8.0", "8.8.8.0"),
            ("8.8.8.255", "8.8.8.0"),
            ("8.8.9.0", None),  # between two ranges
            ("1.1.1.1", None),  # before the first one
            ("9.0.0.1", None),  # not routed
            ("2001:4860::", "2001:4860::"),
            ("2001:4861::", None),
        ]:
            with self.subTest(ip=ip):
                found = localdata.find_network(ip)
                self.assertEqual(found and found[0], start)

    def test_updated_file_is_reloaded(self):
        self.assertIsNotNone(localdata.find_network("8.8.8.8"))
        self.path.write_bytes(gzip.compress(ASN_LINES[0].encode()))
        os.utime(self.path, (1, 1))
        self.assertIsNone(localdata.find_network("8.8.8.8"))


class UpdateDataTest(DataTestCase):
    command = "ciponius.management.commands.update_data.urlopen"

    def test_download(self):
        self.path.unlink()
        with patch(self.command, return_value=io.BytesIO(ASN_CONTENT)):
            call_command("update_data", stdout=io.StringIO())
        self.assertEqual(
            [p.name for p in self.data_dir.iterdir()], [localdata.ASN_FILE]
        )
        self.assertEqual(self.path.read_bytes(), ASN_CONTENT)

    def test_bad_download_keeps_previous_file(self):
        for content in (b"<html>", b"", ASN_CONTENT[:-20]):
            with (
                self.subTest(content=content),
                patch(self.command, return_value=io.BytesIO(content)),
                self.assertRaises(CommandError),
            ):
                call_command("update_data", stdout=io.StringIO())
        self.assertEqual(self.path.read_bytes(), ASN_CONTENT)
