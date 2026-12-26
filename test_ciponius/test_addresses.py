from django.test import SimpleTestCase

from ciponius.addresses import address_rows, classify


def describe(ip):
    info = classify(ip)
    public_ip = info["original_ipv4"] or info["ip"]
    return address_rows(info), public_ip if info["type"] == "public" else None


class DescribeTest(SimpleTestCase):
    def test_kinds(self):
        for ip, expected in [
            ("8.8.8.8", "IPv4 publique"),
            ("2001:4860:4860::8888", "IPv6 publique"),
            ("10.1.2.3", "IPv4 privée"),
            ("172.31.255.255", "IPv4 privée"),
            ("172.32.0.0", "IPv4 publique"),
            ("192.168.1.1", "IPv4 privée"),
            ("fd00::1", "IPv6 privée"),
            ("100.63.255.255", "IPv4 publique"),
            ("100.64.0.0", "IPv4 CGNAT (partagée entre plusieurs abonnés)"),
            ("100.127.255.255", "IPv4 CGNAT (partagée entre plusieurs abonnés)"),
            ("100.128.0.0", "IPv4 publique"),
            ("127.0.0.1", "IPv4 locale à la machine"),
            ("::1", "IPv6 locale à la machine"),
            ("169.254.1.1", "IPv4 locale au lien"),
            ("fe80::1%en0", "IPv6 locale au lien"),
            ("224.0.0.1", "IPv4 multicast"),
            ("192.0.2.1", "IPv4 réservée"),
        ]:
            with self.subTest(ip=ip):
                rows, public_ip = describe(ip)
                rows = dict(rows)
                version = rows["Version IP"]
                self.assertEqual(f"IPv{version} {rows["Type d'adresse"]}", expected)
                self.assertEqual(public_ip, ip if "publique" in expected else None)

    def test_embedded_ipv4(self):
        for ip, mechanism, origin, public in [
            ("::ffff:8.8.8.8", "IPv4 mappée", "8.8.8.8", True),
            ("::ffff:192.168.1.1", "IPv4 mappée", "192.168.1.1", False),
            ("2002:808:808::1", "6to4", "8.8.8.8", True),
            # Example of RFC 4380: the bits of the client address are inverted.
            ("2001:0:4136:e378:8000:63bf:3fff:fdd2", "Teredo", "192.0.2.45", False),
            ("64:ff9b::808:808", "NAT64", "8.8.8.8", True),
        ]:
            with self.subTest(ip=ip):
                rows, public_ip = describe(ip)
                self.assertEqual(dict(rows)["Version IP"], "6")
                self.assertIn(mechanism, dict(rows)["Encapsulation"])
                self.assertEqual(dict(rows)["IPv4 d'origine"], origin)
                self.assertEqual(public_ip, origin if public else None)
