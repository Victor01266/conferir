"""Consultas de serviço restritas à interface local, sem proxy ou redirecionamento."""

import json
from http.client import HTTPConnection, HTTPException


def read_json(port, path, *, headers=None, data=None, timeout=2, missing_ok=False):
    conn = HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET" if data is None else "POST", path, body=data, headers=headers or {})
        response = conn.getresponse()
        if missing_ok and response.status == 404:
            return None
        if response.status != 200:
            raise OSError("Serviço local indisponível.")
        raw = response.read(65_537)
        if len(raw) > 65_536:
            raise OSError("Resposta do serviço excede o limite.")
        return json.loads(raw)
    except (HTTPException, ValueError) as exc:
        raise OSError("Resposta inválida do serviço local.") from exc
    finally:
        conn.close()
