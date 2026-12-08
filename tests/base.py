"""Base compartilhada dos testes de interface."""

import os
import tempfile
import unittest

from conferir.app import create_app
from conferir.erp import purchase


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db = os.path.join(self.folder.name, "demo.db")
        self.app = create_app(self.db, purchase, "codigo-de-teste")
        self.client = self.app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.csrf = session["csrf"]

    def login(self):
        self.client.post("/acesso", data={"code": "codigo-de-teste", "csrf": self.csrf})
        with self.client.session_transaction() as session:
            self.csrf = session["csrf"]
