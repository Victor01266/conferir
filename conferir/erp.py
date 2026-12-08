"""ERP fictício. O serviço expõe apenas a consulta de um pedido e seus recebimentos."""

import secrets

from flask import Flask, abort, request

SUPPLIER = "00000000000000"
CATALOG = {
    "CX-01": ["Caixa de papelão ondulado", "caixa ondulada de papelao", "embalagem caixa papelao kraft"],
    "FT-02": ["Fita adesiva transparente", "fita transparente para embalagem", "fita adesiva de empacotamento"],
    "ET-03": ["Etiqueta térmica adesiva", "etiqueta para impressora termica", "rotulo termico adesivo"],
}


def purchase(number):
    if number not in {"PC-1042", "PC-1043", "PC-1044"}:
        return None
    return {
        "pedido": number,
        "fornecedor": SUPPLIER,
        "itens": [
            {"sku": sku, "descricao": names[0], "unidade": "UN", "quantidade": "100", "preco": price}
            for (sku, names), price in zip(CATALOG.items(), ("20.00", "8.50", "3.00"), strict=False)
        ],
        "recebimentos": []
        if number == "PC-1044"
        else [
            {"registro": "REC-" + number[3:], "sku": sku, "quantidade": "80" if number == "PC-1043" else "100"}
            for sku in CATALOG
        ],
    }


def create_erp(token):
    app = Flask("erp")

    @app.get("/pedidos/<number>")
    def get_purchase(number):
        if not secrets.compare_digest(request.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()):
            abort(401)
        return purchase(number) or abort(404)

    return app
