"""Regras de conferência: leitura segura do XML, comparação e busca textual de produtos."""

import re
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from sklearn.feature_extraction.text import TfidfVectorizer

from conferir.erp import CATALOG

D = Decimal
NS = "{http://www.portalfiscal.inf.br/nfe}"


def amount(value, positive=False):
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,10})?", value or ""):
        raise ValueError("Campo numérico ausente ou inválido.")
    n = D(value)
    if positive and n <= 0:
        raise ValueError("A quantidade deve ser positiva.")
    return n


def parse_xml(raw):
    """Valida e extrai chave, emissor e itens de uma NF-e; levanta ValueError se o XML não for aceito."""
    if len(raw) > 256_000:
        raise ValueError("O XML excede 256 KB.")
    try:
        root = ElementTree.fromstring(raw, forbid_dtd=True)
    except (ElementTree.ParseError, DefusedXmlException, LookupError, ValueError) as exc:
        raise ValueError("O arquivo não é um XML de NF-e aceito.") from exc
    nfe = root if root.tag == NS + "NFe" else root.find(NS + "NFe") if root.tag == NS + "nfeProc" else None
    if root.tag == NS + "nfeProc" and len(root.findall(NS + "NFe")) != 1:
        raise ValueError("Envie uma NF-e por arquivo.")
    if nfe is not None and len(nfe.findall(NS + "infNFe")) != 1:
        raise ValueError("Identificação da NF-e ambígua.")
    info = nfe.find(NS + "infNFe") if nfe is not None else None
    if info is None or not re.fullmatch(r"NFe[0-9]{44}", info.get("Id", "")):
        raise ValueError("A NF-e precisa de uma chave com 44 dígitos.")

    def field(node, path):
        return (node.findtext("/".join(NS + x for x in path.split("/"))) or "").strip()

    if len(info.findall(NS + "emit")) != 1 or len(info.find(NS + "emit").findall(NS + "CNPJ")) != 1:
        raise ValueError("Emissor ambíguo na NF-e.")
    issuer = field(info, "emit/CNPJ")
    if not re.fullmatch(r"[0-9]{14}", issuer):
        raise ValueError("CNPJ do emissor ausente ou inválido.")
    items = []
    for line in info.findall(NS + "det"):
        p = line.find(NS + "prod")
        if p is None or len(line.findall(NS + "prod")) != 1:
            raise ValueError("Item sem produto ou com produto ambíguo.")
        if (
            any(len(p.findall(NS + name)) != 1 for name in ("cProd", "xProd", "uCom", "qCom", "vUnCom", "vProd"))
            or len(p.findall(NS + "xPed")) > 1
        ):
            raise ValueError("Campos do produto ausentes ou ambíguos.")
        item = {
            k: field(p, v)
            for k, v in {
                "sku": "cProd",
                "descricao": "xProd",
                "unidade": "uCom",
                "quantidade": "qCom",
                "preco": "vUnCom",
                "valor": "vProd",
                "pedido": "xPed",
            }.items()
        }
        amount(item["quantidade"], True)
        amount(item["preco"])
        amount(item["valor"])
        if not item["sku"] or not item["descricao"] or not item["unidade"]:
            raise ValueError("Produto sem identificação, descrição ou unidade.")
        limits = {"sku": 60, "descricao": 400, "unidade": 12, "pedido": 40}
        if any(len(item[k]) > size for k, size in limits.items()):
            raise ValueError("Código, descrição, unidade ou pedido acima do limite.")
        items.append(item)
    if not 1 <= len(items) <= 100:
        raise ValueError("São aceitos de 1 a 100 itens por nota.")
    return {"chave": info.get("Id")[3:], "fornecedor": issuer, "itens": items}


@lru_cache(maxsize=1)
def index():
    rows = [(sku, name) for sku, names in CATALOG.items() for name in names]
    model = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), strip_accents="unicode")
    return rows, model, model.fit_transform([name for _, name in rows])


def suggest(description):
    """Sugere o SKU do catálogo mais parecido com a descrição, ou None se a evidência for fraca."""
    rows, model, matrix = index()
    sims = (matrix @ model.transform([description]).T).toarray().ravel()
    scores = {sku: max(float(s) for (k, _), s in zip(rows, sims, strict=False) if k == sku) for sku in CATALOG}
    first, second, *_ = sorted(scores, key=scores.get, reverse=True)
    return first if scores[first] >= 0.48 and scores[first] - scores[second] >= 0.18 else None


def reconcile(invoice, lookup, assisted=True):
    """Compara a nota com pedido e recebimentos (via ``lookup``) e devolve evidências por linha e alertas."""
    evidence, orders, alerts, candidates = [], {}, [], []
    used = {}
    for pos, item in enumerate(invoice["itens"], 1):
        number = item["pedido"]
        if number not in orders:
            orders[number] = lookup(number) if re.fullmatch(r"[A-Za-z0-9_-]{1,40}", number) else None
        order = orders[number]
        tags = []
        row = {"linha": pos, "nota": item, "pedido": None, "recebimentos": [], "sugestao": None, "diferenca": None}
        row["emissor"] = invoice["fornecedor"]
        row["fornecedor_pedido"] = order["fornecedor"] if order else None
        if not order:
            tags.append("Pedido ausente")
        elif order["fornecedor"] != invoice["fornecedor"]:
            tags.append("Fornecedor divergente")
        else:
            row["opcoes"] = [{"sku": p["sku"], "descricao": p["descricao"]} for p in order["itens"]]
            product = next((p for p in order["itens"] if p["sku"] == item["sku"]), None)
            if product is None:
                tags.append("Código sem vínculo")
                guess = suggest(item["descricao"]) if assisted else None
                if guess and any(p["sku"] == guess for p in order["itens"]):
                    row["sugestao"] = guess
                    candidates.append(guess)
            else:
                row["pedido"] = product
                receipts = [r for r in order["recebimentos"] if r["sku"] == item["sku"]]
                row["recebimentos"] = receipts
                qty, price = D(item["quantidade"]), D(item["preco"])
                if product["unidade"] != item["unidade"]:
                    tags.append("Unidade divergente")
                    row["comparacao_indisponivel"] = True
                    if not receipts:
                        tags.append("Recebimento ausente")
                else:
                    key = (number, item["sku"])
                    used[key] = used.get(key, D(0)) + qty
                    if used[key] > D(product["quantidade"]):
                        tags.append("Acima do pedido")
                    if not receipts:
                        tags.append("Recebimento ausente")
                    elif used[key] > sum(D(r["quantidade"]) for r in receipts):
                        tags.append("Acima do recebido")
                    if price != D(product["preco"]):
                        tags.append("Preço divergente")
                        row["diferenca"] = str(
                            ((price - D(product["preco"])) * qty).quantize(D(".01"), rounding=ROUND_HALF_UP)
                        )
        if (D(item["preco"]) * D(item["quantidade"])).quantize(D(".01"), rounding=ROUND_HALF_UP) != D(item["valor"]):
            tags.append("Subtotal inconsistente")
        row["alertas"] = tags
        alerts.extend(tags)
        evidence.append(row)
    return {"linhas": evidence, "alertas": list(dict.fromkeys(alerts)), "sugestoes": candidates}
