import gzip
import tempfile
from pathlib import Path
from unittest.mock import patch

import dns.resolver
import dns.rrset
from django.test import SimpleTestCase, override_settings

from ciponius import localdata

ASN_LINES = [
    "8.8.4.0\t8.8.4.255\t15169\tUS\tGOOGLE",
    "8.8.8.0\t8.8.8.255\t15169\tUS\tGOOGLE - Google LLC",
    "9.0.0.0\t9.0.0.255\t0\tNone\tNot routed",
    "2001:4860::\t2001:4860:ffff:ffff:ffff:ffff:ffff:ffff\t15169\tUS\tGOOGLE-V6",
]
ASN_CONTENT = gzip.compress("\n".join(ASN_LINES).encode())


class FakeAnswer:
    def __init__(self, record_type):
        data = {"PTR": "dns.google.", "TXT": '"v=spf1 " "-all"'}.get(record_type)
        self.rrset = data and dns.rrset.from_text("x.", 60, "IN", record_type, data)


class DataTestCase(SimpleTestCase):
    """Fake local data; no real DNS query.

    Without Accept-Language, pages are in French: these tests also check the translation.
    """

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.data_dir = Path(directory.name)
        self.path = self.data_dir / localdata.ASN_FILE
        self.path.write_bytes(ASN_CONTENT)
        self.enterContext(
            override_settings(
                DATA_DIR=self.data_dir, LINKS=[], IPV4_INFO_URL="", IPV6_INFO_URL=""
            )
        )
        self.resolve = self.enterContext(
            patch(
                "dns.resolver.Resolver.resolve",
                side_effect=lambda name, kind, **kw: FakeAnswer(kind),
            )
        )
