from io import BytesIO
from unittest.mock import patch

from conferir.engine import parse_xml, reconcile
from conferir.erp import purchase
from conferir.examples import example
from tests.base import DemoTest


class AuditRegression(DemoTest):
    def test_changed_erp_values_require_review_even_when_alerts_match(self):
        import os

        from conferir.app import create_app

        changed = [False]

        def lookup(number):
            order = purchase(number)
            if order and changed[0]:
                order["itens"][0]["preco"] = "21.00"
            return order

        app = create_app(os.path.join(self.folder.name, "changed.db"), lookup, "codigo-de-teste")
        client = app.test_client()
        client.get("/")
        with client.session_transaction() as s:
            csrf = s["csrf"]
        client.post("/acesso", data={"csrf": csrf, "code": "codigo-de-teste"})
        with client.session_transaction() as s:
            csrf = s["csrf"]
        changed[0] = True
        response = client.post(
            "/casos/4/decisao",
            data={"csrf": csrf, "versao": 1, "estado": "Aprovado", "motivo": "Conferido", "ciente": "sim"},
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("dados do ERP mudaram", response.text)
        refreshed = client.post("/casos/4/reconferir", data={"csrf": csrf, "versao": 1}, follow_redirects=True)
        self.assertIn("Conferência atualizada", refreshed.text)
        self.assertIn("R$ 200,00", refreshed.text)
        approved = client.post(
            "/casos/4/decisao",
            data={"csrf": csrf, "versao": 2, "estado": "Aprovado", "motivo": "Conferido", "ciente": "sim"},
        )
        self.assertEqual(approved.status_code, 302)

    def test_reject_ambiguous_xml(self):
        xml = example(0).replace(b"</emit>", b"</emit><emit><CNPJ>00000000000001</CNPJ></emit>")
        with self.assertRaises(ValueError):
            parse_xml(xml)
        xml = example(0).replace(b"</prod>", b"</prod><prod><cProd>FAKE</cProd></prod>")
        with self.assertRaises(ValueError):
            parse_xml(xml)
        xml = example(0).replace(b"</cProd>", b"</cProd><cProd>FAKE</cProd>")
        with self.assertRaises(ValueError):
            parse_xml(xml)

    def test_different_unit_not_compared_as_if_equivalent(self):
        n = parse_xml(example(9))
        n["itens"][0].update(quantidade="150", preco="99", valor="14850")
        row = reconcile(n, purchase)["linhas"][0]
        self.assertIn("Unidade divergente", row["alertas"])
        self.assertIsNone(row["diferenca"])
        self.assertTrue(row.get("comparacao_indisponivel"))

    def test_failed_approval_preserves_note(self):
        self.login()
        r = self.client.post(
            "/casos/4/decisao",
            data={"csrf": self.csrf, "versao": 1, "estado": "Aprovado", "motivo": "Minha justificativa"},
            follow_redirects=True,
        )
        self.assertIn("Minha justificativa", r.text)

    def test_model_result_visible_in_item(self):
        self.login()
        with patch("conferir.app.investigate", return_value="CX-01"):
            r = self.client.post(
                "/casos/3/itens/1/investigar", data={"csrf": self.csrf, "versao": 1}, follow_redirects=True
            )
        self.assertIn("Sugestão da IA: CX-01", r.text)

    def test_invoice_upload_named_by_key_and_order(self):
        self.login()
        r = self.client.post(
            "/importar", data={"csrf": self.csrf, "xml": (BytesIO(example(3)), "nota.xml")}, follow_redirects=True
        )
        self.assertIn("PC-1044", r.text)
        self.assertNotIn("<h1>NF-e importada</h1>", r.text)

    def test_approval_prevents_double_billing(self):
        self.login()
        # Different invoice keys, same order and received goods.
        for i in (0, 1):
            r = self.client.post(
                f"/casos/{1 if i == 0 else 4}/decisao",
                data={"csrf": self.csrf, "versao": 1, "estado": "Aprovado", "motivo": "Conferido", "ciente": "sim"},
                follow_redirects=True,
            )
            if i == 1:
                self.assertIn("saldo recebido", r.text.lower())
        from conferir.app import connect

        with connect(self.db) as db:
            self.assertNotEqual(db.execute("SELECT estado FROM cases WHERE id=4").fetchone()[0], "Aprovado")

    def test_private_pages_require_login(self):
        self.assertEqual(self.client.get("/casos/1").status_code, 302)
        self.assertEqual(self.client.get("/avaliacao").status_code, 302)
        self.assertNotIn("Compra conferida", self.client.get("/").text)

    def test_login_attempt_limit(self):
        for _ in range(5):
            self.client.post("/acesso", data={"csrf": self.csrf, "code": "incorreto"})
        r = self.client.post("/acesso", data={"csrf": self.csrf, "code": "codigo-de-teste"}, follow_redirects=True)
        self.assertIn("Muitas tentativas", r.text)
        self.assertNotIn("Importar NF-e", r.text)

    def test_filter_and_search_cases(self):
        self.login()
        r = self.client.get("/?q=preço&estado=Em+análise")
        self.assertIn("Diferença de preço", r.text)
        self.assertNotIn("Compra conferida", r.text)

    def test_whitespace_reason_returns_friendly_page(self):
        self.login()
        r = self.client.post(
            "/casos/1/decisao", data={"csrf": self.csrf, "versao": 1, "estado": "Rejeitado", "motivo": "    "}
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("justificativa válida", r.text)
