"""Security Center: what a URL may carry, and where plain http is refused.

The matrix asks for encryption in transit. The app talks https to services but serves
a dashboard and a phone bridge over plain http on the local network, and nothing
decided which of those may carry a key.

- https is allowed to any host;
- plain http is allowed to loopback, refused to a public host, and to a private LAN
  address only when the caller says LAN-only and no credentials;
- a URL with a username or password inside is refused, because those end up in logs;
- a scheme that is not http or https is refused;
- the verdict carries the reason, so a refusal can be shown instead of a mystery.
"""
import unittest

from core import transport_security as transport


class WhereTests(unittest.TestCase):
    def test_loopback_private_and_public_are_told_apart(self):
        self.assertEqual(transport.describe("http://127.0.0.1:8000/"), transport.LOOPBACK)
        self.assertEqual(transport.describe("http://localhost:8000/"), transport.LOOPBACK)
        self.assertEqual(transport.describe("http://[::1]:8000/"), transport.LOOPBACK)
        self.assertEqual(transport.describe("http://192.168.1.5/"), transport.PRIVATE)
        self.assertEqual(transport.describe("http://10.0.0.7/"), transport.PRIVATE)
        self.assertEqual(transport.describe("https://example.com/"), transport.PUBLIC)
        self.assertEqual(transport.describe("https://api.openai.com/v1"), transport.PUBLIC)

    def test_a_url_without_a_host_is_an_error(self):
        with self.assertRaises(transport.TransportSecurityError):
            transport.describe("https:///nothing")


class VerdictTests(unittest.TestCase):
    def test_https_is_allowed_anywhere(self):
        for url in ("https://example.com/x", "https://api.openai.com/v1/chat",
                    "https://192.168.1.5/admin"):
            with self.subTest(url=url):
                self.assertTrue(transport.check(url)["allowed"])

    def test_plain_http_to_loopback_is_allowed(self):
        verdict = transport.check("http://127.0.0.1:8000/api")
        self.assertTrue(verdict["allowed"])
        self.assertIn("loopback", verdict["reason"])

    def test_plain_http_to_a_public_host_is_refused_whatever_it_carries(self):
        for credentials in (True, False):
            with self.subTest(carries_credentials=credentials):
                verdict = transport.check("http://example.com/api", carries_credentials=credentials)
                self.assertFalse(verdict["allowed"])
                self.assertIn("public host", verdict["reason"])

    def test_plain_http_on_the_lan_is_refused_with_credentials(self):
        verdict = transport.check("http://192.168.1.5/api", carries_credentials=True,
                                  allow_private_http=True)
        self.assertFalse(verdict["allowed"])
        self.assertIn("in clear", verdict["reason"])

    def test_plain_http_on_the_lan_is_allowed_only_when_the_caller_says_so(self):
        self.assertFalse(transport.check("http://192.168.1.5/api", carries_credentials=False)["allowed"])
        verdict = transport.check("http://192.168.1.5/api", carries_credentials=False,
                                  allow_private_http=True)
        self.assertTrue(verdict["allowed"])

    def test_a_url_with_a_password_inside_is_refused(self):
        with self.assertRaises(transport.TransportSecurityError) as raised:
            transport.check("https://user:secret@example.com/api")
        self.assertIn("password", str(raised.exception))

    def test_another_scheme_is_refused(self):
        for url in ("ftp://example.com/file", "file:///etc/passwd", "example.com/api"):
            with self.subTest(url=url):
                with self.assertRaises(transport.TransportSecurityError):
                    transport.check(url)

    def test_require_raises_with_the_reason(self):
        self.assertEqual(transport.require("https://example.com/"), "https://example.com/")
        with self.assertRaises(transport.TransportSecurityError) as raised:
            transport.require("http://example.com/")
        self.assertIn("refused", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
