import unittest
from unittest.mock import patch

from conferir.app import connect
from conferir.engine import parse_xml, reconcile
from conferir.erp import create_erp, purchase
from conferir.examples import CASES, example
from tests.base import DemoTest


class AppTest(DemoTest):
    def test_evidence_and_golden_set(self):
        for i, (_, _, alerts, target) in enumerate(CASES):
            with self.subTest(i=i):
                r = reconcile(parse_xml(example(i)), purchase)
                self.assertEqual(set(r["alertas"]), set(alerts))
                self.assertEqual(r["sugestoes"], [target] if target else [])
        self.assertEqual(reconcile(parse_xml(example(1)), purchase)["linhas"][0]["diferenca"], "300.00")
        n = parse_xml(example(0))
        n["itens"] *= 2
        self.assertIn("Acima do recebido", reconcile(n, purchase)["alertas"])

    def test_upload_replay_and_decision(self):
        from io import BytesIO

        self.login()

        def send():
            return self.client.post(
                "/importar", data={"csrf": self.csrf, "xml": (BytesIO(example(3)), "nota.xml")}, follow_redirects=True
            )

        self.assertIn("Recebimento ausente", send().text)
        self.assertIn("já foi importada", send().text)
        form = {"csrf": self.csrf, "estado": "Rejeitado", "motivo": "Preço excedente", "versao": 1}
        self.assertIn("Preço excedente", self.client.post("/casos/4/decisao", data=form, follow_redirects=True).text)
        self.assertEqual(self.client.post("/casos/4/decisao", data=form).status_code, 409)

    def test_login_and_roles(self):
        for form in ({"csrf": self.csrf}, {"csrf": "invalido"}):
            self.assertEqual(self.client.post("/casos/1/decisao", data=form).status_code, 403)
        self.login()
        self.assertEqual(self.client.post("/casos/1/decisao", data={}).status_code, 403)
        erp = create_erp("token-teste").test_client()
        self.assertEqual(erp.get("/pedidos/PC-1042").status_code, 401)
        self.assertEqual(erp.get("/pedidos/PC-1042", headers={"Authorization": "Bearer token-teste"}).status_code, 200)

    def test_investigation_link_and_history(self):
        self.login()
        with patch("conferir.app.investigate", return_value="CX-01"):
            self.assertIn(
                "Investigação por IA",
                self.client.post(
                    "/casos/3/itens/1/investigar", data={"csrf": self.csrf, "versao": 1}, follow_redirects=True
                ).text,
            )
        result = self.client.post(
            "/casos/3/itens/1/vincular", data={"csrf": self.csrf, "versao": 2, "sku": "CX-01"}, follow_redirects=True
        )
        self.assertIn("EXT-1", result.text)
        self.assertIn("Conferido", result.text)
        self.assertIn("Vínculo manual", result.text)

    def test_document_limits(self):
        for raw in [b"not XML", b"x" * 256001, example(0).replace(b">100<", b">-1<"), b"<!DOCTYPE n><n/>"]:
            with self.assertRaises(ValueError):
                parse_xml(raw)

    def test_approval_requires_acknowledgment_and_reason(self):
        self.login()
        form = {"estado": "Aprovado", "motivo": "Conferência manual", "versao": 1, "csrf": self.csrf}
        decision = "/casos/4/decisao"
        self.assertIn("Confirme que revisou", self.client.post(decision, data=form, follow_redirects=True).text)
        form["ciente"] = "sim"
        self.assertIn(
            "Aprovado · Conferência manual", self.client.post(decision, data=form, follow_redirects=True).text
        )
        self.assertEqual(self.client.post(decision, data=form).status_code, 409)

    def test_session_revoked_and_expires(self):
        self.login()
        with self.client.session_transaction() as sess:
            sid = sess["sid"]
        self.client.post("/sair", data={"csrf": self.csrf})
        with connect(self.db) as db:
            self.assertIsNone(db.execute("SELECT sid FROM sessions WHERE sid=?", (sid,)).fetchone())
        self.client.get("/")
        with self.client.session_transaction() as sess:
            self.csrf = sess["csrf"]
        self.login()
        with connect(self.db) as db:
            db.execute("UPDATE sessions SET expires=0")
        self.assertIn("Acesso de revisão", self.client.get("/").text)

    def test_model_failure_is_recoverable(self):
        self.login()
        form = {"csrf": self.csrf, "versao": 1}
        route = "/casos/3/itens/1/investigar"
        with patch("conferir.app.investigate", side_effect=TimeoutError):
            self.assertIn("A consulta falhou", self.client.post(route, data=form, follow_redirects=True).text)
        with patch("conferir.app.investigate", return_value=None):
            self.assertIn("sem equivalente", self.client.post(route, data=form, follow_redirects=True).text)

    def test_long_field_and_mixed_notes(self):
        with self.assertRaises(ValueError):
            parse_xml(example(0).replace(b"CX-01", b"a" * 61))
        from defusedxml import ElementTree

        n = ElementTree.fromstring(example(0))
        from xml.etree.ElementTree import Element, tostring

        wrapper = Element("{http://www.portalfiscal.inf.br/nfe}nfeProc")
        wrapper.extend([n, n])
        with self.assertRaises(ValueError):
            parse_xml(tostring(wrapper))


if __name__ == "__main__":
    unittest.main()
