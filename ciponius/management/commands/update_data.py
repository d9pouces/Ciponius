import os
import zlib
from http.client import HTTPException
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ciponius.localdata import ASN_FILE, ASN_URL, parse


class Command(BaseCommand):
    help = "Downloads the embedded data (IP networks and operators)."
    requires_system_checks = ()

    def handle(self, **options):
        try:
            request = Request(ASN_URL, headers={"User-Agent": "ip-lookup/1.0"})
            with urlopen(request, timeout=60) as response:  # nosec B310 - constant HTTPS URL
                content = response.read()
            if not parse(content):
                raise ValueError("empty file")
        except (OSError, HTTPException, EOFError, ValueError, zlib.error) as error:
            # The previous file, if any, is kept.
            raise CommandError(f"Download failed: {error}") from error
        # Atomic replacement: the application never reads an incomplete file.
        settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        temporary = settings.DATA_DIR / f"{ASN_FILE}.tmp"
        temporary.write_bytes(content)
        os.replace(temporary, settings.DATA_DIR / ASN_FILE)
        self.stdout.write(f"{ASN_FILE} : {len(content) / 1e6:.1f} MB")
