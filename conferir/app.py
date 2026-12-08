"""Interface web, sessão, persistência e decisões do Conferir."""

import json
import os
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from time import time

from flask import Flask, Response, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.serving import make_server

from conferir.engine import parse_xml, reconcile
from conferir.erp import create_erp
from conferir.evaluate import evaluate
from conferir.examples import CASES, example
from conferir.investigator import investigate
from conferir.local_http import read_json


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


@contextmanager
def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=5000")
    try:
        with db:
            yield db
    finally:
        db.close()


def create_app(path, lookup, reviewer):
    """Monta a aplicação Flask com banco em ``path``, consulta de pedidos ``lookup`` e código de revisão."""
    app = Flask(__name__)
    inference_slot = threading.BoundedSemaphore(1)
    login_lock = threading.Lock()
    login_failures = []

    @app.template_filter("moeda")
    def moeda(value):
        # Preserve a precisão do preço unitário e exiba pelo menos dois centavos decimais.
        integer, _, fraction = format(Decimal(value), "f").partition(".")
        groups = f"{int(integer):,}".replace(",", ".")
        if integer == "-0":
            groups = "-0"
        return groups + "," + fraction.rstrip("0").ljust(2, "0")

    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=275_000,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_HTTPONLY=True,
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
    )
    with connect(path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, chave TEXT UNIQUE, titulo TEXT,
        nota TEXT, resultado TEXT, estado TEXT, versao INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, caso INTEGER, data TEXT, ator TEXT, evento TEXT);
        CREATE TABLE IF NOT EXISTS sessions(sid TEXT PRIMARY KEY, expires INTEGER NOT NULL);
        """)

    def store(raw, title, actor):
        invoice = parse_xml(raw)
        if title == "NF-e importada":
            refs = sorted({item["pedido"] for item in invoice["itens"] if item["pedido"]})
            title = "NF-e " + invoice["chave"][-6:] + (" · " + ", ".join(refs) if refs else "")
        with connect(path) as db:
            if db.execute("SELECT 1 FROM cases WHERE chave=?", (invoice["chave"],)).fetchone():
                raise ValueError("Essa chave de NF-e já foi importada.")
            result = reconcile(invoice, lookup)
            try:
                cid = db.execute(
                    "INSERT INTO cases(chave,titulo,nota,resultado,estado) VALUES(?,?,?,?,?)",
                    (invoice["chave"], title, json.dumps(invoice), json.dumps(result), "Em análise"),
                ).lastrowid
            except sqlite3.IntegrityError as exc:
                raise ValueError("Essa chave de NF-e já foi importada.") from exc
            db.execute(
                "INSERT INTO events(caso,data,ator,evento) VALUES(?,?,?,?)",
                (cid, now(), actor, "Importação e conferência com o ERP"),
            )
            return cid

    with connect(path) as db:
        fresh = not db.execute("SELECT 1 FROM cases LIMIT 1").fetchone()
    if fresh:
        for i in (0, 2, 6, 1):
            store(example(i), CASES[i][0], "Demonstração")

    def get_case(cid):
        with connect(path) as db:
            return db.execute("SELECT * FROM cases WHERE id=?", (cid,)).fetchone() or abort(404)

    @app.before_request
    def guard():
        session.setdefault("csrf", secrets.token_hex(24))
        if session.get("review"):
            with connect(path) as db:
                active = db.execute(
                    "SELECT 1 FROM sessions WHERE sid=? AND expires>?", (session.get("sid"), int(time()))
                ).fetchone()
            if not active:
                session.clear()
                session["csrf"] = secrets.token_hex(24)
        if (
            request.method == "GET"
            and request.endpoint in {"detail", "assessment", "sample"}
            and not session.get("review")
        ):
            return redirect(url_for("home"))
        if request.method == "POST":
            if not secrets.compare_digest(request.form.get("csrf", "").encode(), session["csrf"].encode()):
                abort(403)
            if request.endpoint != "login" and not session.get("review"):
                abort(403)

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Content-Security-Policy": (
                    "default-src 'self'; frame-ancestors 'none'; form-action 'self'; object-src 'none'; base-uri 'none'"
                ),
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
            }
        )
        return response

    @app.post("/acesso")
    def login():
        with login_lock:
            login_failures[:] = [t for t in login_failures if t > time() - 300]
            if len(login_failures) >= 5:
                flash("Muitas tentativas. Aguarde cinco minutos.", "error")
                return redirect("/")
            valid = secrets.compare_digest(request.form.get("code", "").encode(), reviewer.encode())
            if valid:
                login_failures.clear()
            else:
                login_failures.append(time())
        if not valid:
            app.logger.warning("Tentativa de acesso com código incorreto.")
            flash("Código de revisão incorreto.", "error")
        else:
            sid = secrets.token_hex(24)
            with connect(path) as db:
                db.execute("DELETE FROM sessions WHERE expires<=? OR sid=?", (int(time()), session.get("sid")))
                db.execute("INSERT INTO sessions VALUES(?,?)", (sid, int(time()) + 3600))
            session.clear()
            session.update(review=True, sid=sid, csrf=secrets.token_hex(24))
        return redirect("/")

    @app.post("/sair")
    def logout():
        with connect(path) as db:
            db.execute("DELETE FROM sessions WHERE sid=?", (session.get("sid"),))
        session.clear()
        return redirect("/")

    @app.get("/")
    def home():
        with connect(path) as db:
            cases = (
                [
                    dict(r)
                    for r in db.execute(
                        "SELECT id,titulo,estado,json_extract(resultado, '$.alertas') AS resultado "
                        "FROM cases ORDER BY id DESC"
                    )
                ]
                if session.get("review")
                else []
            )
        q = request.args.get("q", "").strip()[:100]
        state = request.args.get("estado", "").strip()[:30]
        for c in cases:
            c["alertas"] = json.loads(c.pop("resultado"))
        cases = [
            c
            for c in cases
            if (not state or c["estado"] == state) and (not q or q.casefold() in c["titulo"].casefold())
        ]
        return render_template("home.html", cases=cases, q=q, state=state)

    @app.get("/casos/<int:cid>")
    def detail(cid):
        c = get_case(cid)
        with connect(path) as db:
            events = db.execute("SELECT * FROM events WHERE caso=? ORDER BY id DESC", (cid,)).fetchall()
        return render_template("detail.html", c=c, r=json.loads(c["resultado"]), events=events)

    @app.post("/importar")
    def upload():
        f = request.files.get("xml")
        if not f or not (f.filename or "").lower().endswith(".xml"):
            flash("Selecione um arquivo .xml.")
            return redirect("/")
        try:
            cid = store(f.read(), "NF-e importada", "Revisor local")
        except ValueError as exc:
            flash(str(exc))
            return redirect("/")
        except OSError:
            abort(503)
        return redirect(url_for("detail", cid=cid))

    @app.post("/casos/<int:cid>/itens/<int:line>/<action>")
    def resolve_item(cid, line, action):
        c = get_case(cid)
        invoice = json.loads(c["nota"])
        if not 1 <= line <= len(invoice["itens"]) or action not in ("investigar", "vincular"):
            abort(404)
        if c["estado"] not in ("Em análise", "Revisão solicitada") or str(c["versao"]) != request.form.get("versao"):
            abort(409)
        item = invoice["itens"][line - 1]
        evidence = json.loads(c["resultado"])["linhas"][line - 1]
        if action == "investigar" and "Código sem vínculo" not in evidence["alertas"]:
            abort(400)
        try:
            order = lookup(item["pedido"])
            if not order or order["fornecedor"] != invoice["fornecedor"]:
                abort(409)
            if action == "investigar":
                if not inference_slot.acquire(blocking=False):
                    flash("Uma investigação está em andamento. Tente de novo ao terminar.")
                    return redirect(url_for("detail", cid=cid))
                try:
                    candidate = investigate(item["descricao"], order["itens"])
                finally:
                    inference_slot.release()
                message = f"Investigação por IA local do item {line}: {candidate or 'sem equivalente'}"
                result = json.loads(c["resultado"])
                result["linhas"][line - 1]["sugestao_ia"] = candidate
                result["linhas"][line - 1]["investigado"] = True
            else:
                candidate = request.form.get("sku", "").strip()
                if candidate not in {p["sku"] for p in order["itens"]}:
                    abort(400)
                message = f"Vínculo manual no item {line}: {item['sku']} → {candidate}. Regras recalculadas."
                item["codigo_original"] = item.get("codigo_original", item["sku"])
                item["sku"] = candidate
                result = reconcile(invoice, lookup)
        except (OSError, ValueError, KeyError, TypeError):
            flash("A consulta falhou. Verifique se o ERP e o modelo local estão disponíveis.")
            return redirect(url_for("detail", cid=cid))
        with connect(path) as db:
            result_json = json.dumps(result)
            changed = db.execute(
                "UPDATE cases SET nota=?,resultado=?,versao=versao+1 WHERE id=? AND versao=?",
                (json.dumps(invoice), result_json, cid, c["versao"]),
            )
            if changed.rowcount != 1:
                abort(409)
            db.execute(
                "INSERT INTO events(caso,data,ator,evento) VALUES(?,?,?,?)", (cid, now(), "Revisor local", message)
            )
        return redirect(url_for("detail", cid=cid))

    def render_detail_with_draft(cid, note, state):
        c = get_case(cid)
        with connect(path) as db:
            events = db.execute("SELECT * FROM events WHERE caso=? ORDER BY id DESC", (cid,)).fetchall()
        return render_template(
            "detail.html", c=c, r=json.loads(c["resultado"]), events=events, draft=note, selected=state
        )

    @app.post("/casos/<int:cid>/reconferir")
    def refresh_case(cid):
        c = get_case(cid)
        if c["estado"] not in ("Em análise", "Revisão solicitada") or str(c["versao"]) != request.form.get("versao"):
            abort(409)
        try:
            result = reconcile(json.loads(c["nota"]), lookup)
        except (OSError, ValueError, KeyError, TypeError):
            flash("Não foi possível consultar o ERP. Tente novamente.", "error")
            return redirect(url_for("detail", cid=cid))
        with connect(path) as db:
            updated = db.execute(
                "UPDATE cases SET resultado=?,versao=versao+1 WHERE id=? AND versao=? "
                "AND estado IN ('Em análise','Revisão solicitada')",
                (json.dumps(result), cid, c["versao"]),
            )
            if updated.rowcount != 1:
                abort(409)
            db.execute(
                "INSERT INTO events(caso,data,ator,evento) VALUES(?,?,?,?)",
                (cid, now(), "Revisor local", "Conferência atualizada com dados do ERP"),
            )
        flash("Conferência atualizada. Revise os dados antes de decidir.")
        return redirect(url_for("detail", cid=cid))

    @app.post("/casos/<int:cid>/decisao")
    def decide(cid):
        state = request.form.get("estado")
        note = request.form.get("motivo", "").strip()
        if state not in ("Aprovado", "Rejeitado", "Revisão solicitada") or not 1 <= len(note) <= 500:
            flash("Informe uma decisão e uma justificativa válida.", "error")
            return render_detail_with_draft(cid, note, state), 400
        with connect(path) as db:
            db.execute("BEGIN IMMEDIATE")
            if state == "Aprovado":
                current = db.execute("SELECT resultado, nota FROM cases WHERE id=?", (cid,)).fetchone()
                if not current:
                    abort(404)
                if json.loads(current["resultado"])["alertas"] and request.form.get("ciente") != "sim":
                    flash("Confirme que revisou as divergências antes de aprovar.", "error")
                    return render_detail_with_draft(cid, note, state), 400
                invoice = json.loads(current["nota"])
                try:
                    result = reconcile(invoice, lookup)
                except (OSError, ValueError, KeyError, TypeError):
                    flash("Não foi possível consultar o ERP para validar o saldo.", "error")
                    return render_detail_with_draft(cid, note, state), 503
                recorded = json.loads(current["resultado"])
                for row in recorded["linhas"]:
                    row.pop("sugestao_ia", None)
                    row.pop("investigado", None)
                if result != recorded:
                    flash(
                        "Os dados do ERP mudaram. Atualize a conferência e revise os dados antes de aprovar.", "error"
                    )
                    return render_detail_with_draft(cid, note, state), 409
                if any(not row.get("pedido") or row.get("comparacao_indisponivel") for row in result["linhas"]):
                    flash("Resolva os vínculos e unidades antes de aprovar.", "error")
                    return render_detail_with_draft(cid, note, state), 400
                totals = {}
                for previous in db.execute("SELECT nota FROM cases WHERE estado='Aprovado' AND id<>?", (cid,)):
                    for item in json.loads(previous["nota"])["itens"]:
                        key = (item["pedido"], item["sku"])
                        totals[key] = totals.get(key, Decimal(0)) + Decimal(item["quantidade"])
                for row in result["linhas"]:
                    item = row["nota"]
                    key = (item["pedido"], item["sku"])
                    totals[key] = totals.get(key, Decimal(0)) + Decimal(item["quantidade"])
                    received = sum((Decimal(x["quantidade"]) for x in row["recebimentos"]), Decimal(0))
                    if totals[key] > received or totals[key] > Decimal(row["pedido"]["quantidade"]):
                        flash("A aprovação excede o saldo recebido ou do pedido considerando notas aprovadas.", "error")
                        return render_detail_with_draft(cid, note, state), 400
            updated = db.execute(
                "UPDATE cases SET estado=?,versao=versao+1 WHERE id=? AND versao=? "
                "AND estado IN ('Em análise','Revisão solicitada')",
                (state, cid, request.form.get("versao")),
            )
            if updated.rowcount != 1:
                abort(409)
            db.execute(
                "INSERT INTO events(caso,data,ator,evento) VALUES(?,?,?,?)",
                (cid, now(), "Revisor local", state + " · " + note),
            )
        return redirect(url_for("detail", cid=cid))

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    @app.errorhandler(413)
    @app.errorhandler(405)
    @app.errorhandler(500)
    @app.errorhandler(503)
    def error_page(error):
        try:
            return render_template("error.html", code=error.code), error.code
        except AttributeError:  # host não confiável: sem rotas para montar a página
            return "Requisição inválida.", error.code

    @app.get("/avaliacao")
    def assessment():
        return render_template("eval.html", rows=evaluate())

    @app.get("/exemplo.xml")
    def sample():
        return Response(
            example(3),
            mimetype="application/xml",
            headers={"Content-Disposition": "attachment; filename=recebimento-ausente.xml"},
        )

    return app


def run():
    """Inicia o ERP simulado e a interface, ambos somente em 127.0.0.1."""
    token = secrets.token_urlsafe(32)
    server = make_server("127.0.0.1", 0, create_erp(token), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def lookup(number):
        import re

        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", number):
            return None
        return read_json(
            server.server_port, "/pedidos/" + number, headers={"Authorization": "Bearer " + token}, missing_ok=True
        )

    folder = Path(os.getenv("LOCALAPPDATA", Path.home())) / "ConferirDemo"
    folder.mkdir(parents=True, exist_ok=True)
    reviewer = secrets.token_urlsafe(18)
    app = create_app(folder / "demo.sqlite3", lookup, reviewer)
    port = int(os.getenv("CONFERIR_PORT", "8742"))
    print(f"Abra http://127.0.0.1:{port}   |   Código de revisão: {reviewer}", flush=True)
    make_server("127.0.0.1", port, app, threaded=True).serve_forever()


if __name__ == "__main__":
    run()
