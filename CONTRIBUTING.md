# Como contribuir

Obrigado pelo interesse! Sugestões, relatos de erro e melhorias são bem-vindos.

## Ambiente

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install ruff bandit pip-audit
```

## Antes de abrir um pull request

```bash
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -s tests -t .
python -m conferir.evaluate
python -m bandit -q -c pyproject.toml -r conferir
```

## Convenções

- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/pt-br/), por exemplo `fix: bloqueia aprovação com unidade divergente`.
- **Branches:** `feat/...`, `fix/...`, `docs/...`, sempre a partir de `main`.
- **Testes:** todo comportamento novo ou corrigido precisa de teste em `tests/`.
- **Escopo:** pull requests pequenos e com uma única finalidade. Descreva o problema e como verificou.
- **Dados:** nunca inclua dados reais (notas, CNPJs, chaves de acesso, segredos).

Falhas de segurança devem seguir o [SECURITY.md](SECURITY.md), não issues públicas.
