"""Verificações alinhadas ao OWASP Top 10 (controle de acesso, configuração, injeção e erros)."""

from conferir.engine import parse_xml
from conferir.examples import example
from tests.base import DemoTest

XXE = (
    b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>'
    b'<NFe xmlns="http://www.portalfiscal.inf.br/nfe">&e;</NFe>'
)


class OwaspChecks(DemoTest):
    def test_a01_private_pages_require_session(self):
        for path in ("/casos/1", "/avaliacao", "/exemplo.xml"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 302, path)
        self.assertNotIn("NF-e", self.client.get("/").get_data(as_text=True))

    def test_a01_post_requires_session_and_csrf(self):
        self.assertEqual(self.client.post("/importar").status_code, 403)
        self.assertEqual(self.client.post("/importar", data={"csrf": "errado"}).status_code, 403)
        self.assertEqual(self.client.post("/importar", data={"csrf": self.csrf}).status_code, 403)

    def test_a02_security_headers(self):
        r = self.client.get("/")
        csp = r.headers["Content-Security-Policy"]
        for part in ("default-src 'self'", "frame-ancestors 'none'", "object-src 'none'"):
            self.assertIn(part, csp)
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(r.headers["Cache-Control"], "no-store")
        self.assertEqual(r.headers["Referrer-Policy"], "no-referrer")
        self.assertTrue(self.app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(self.app.config["SESSION_COOKIE_SAMESITE"], "Strict")

    def test_a02_untrusted_host_is_rejected(self):
        self.assertEqual(self.client.get("/", headers={"Host": "evil.example"}).status_code, 400)

    def test_a05_xxe_and_dtd_are_rejected(self):
        with self.assertRaises(ValueError):
            parse_xml(XXE)

    def test_a05_oversized_xml_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_xml(example(0) + b" " * 300_000)

    def test_a05_user_text_is_escaped(self):
        self.login()
        payload = "<script>alert(1)</script>"
        r = self.client.post(
            "/casos/1/decisao",
            data={"csrf": self.csrf, "motivo": payload, "estado": "Rejeitado", "versao": 1},
            follow_redirects=True,
        )
        text = r.get_data(as_text=True)
        self.assertNotIn(payload, text)
        self.assertIn("&lt;script&gt;", text)

    def test_a07_login_is_rate_limited(self):
        for _ in range(5):
            self.client.post("/acesso", data={"csrf": self.csrf, "code": "errado"})
        self.client.post("/acesso", data={"csrf": self.csrf, "code": "codigo-de-teste"})
        self.assertEqual(self.client.get("/casos/1").status_code, 302)

    def test_a10_errors_use_friendly_page_without_details(self):
        self.login()
        r = self.client.get("/casos/999")
        self.assertEqual(r.status_code, 404)
        text = r.get_data(as_text=True)
        self.assertNotIn("Traceback", text)
        self.assertEqual(self.client.delete("/").status_code, 405)
