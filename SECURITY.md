# Política de segurança

## Escopo

O Conferir é um projeto de portfólio para **execução local com dados fictícios**. Ele escuta apenas em `127.0.0.1` e não deve ser exposto à internet nem a uma rede corporativa sem uma revisão independente.

## Como relatar uma vulnerabilidade

Use **Security → Report a vulnerability** (relato privado) na página do repositório no GitHub. Não abra uma issue pública com detalhes de exploração. A resposta será dada assim que possível.

## Versões com suporte

Somente a versão mais recente da branch `main`.

## Controles implementados e verificados

Verificação feita com os testes de `tests/test_security.py`, com o Bandit (análise estática) e com o `pip-audit` (dependências).

| OWASP Top 10:2025 | Controle no projeto |
| --- | --- |
| A01 Controle de acesso | Todas as páginas de dados exigem sessão de revisão; formulários exigem token CSRF; cookie `HttpOnly` e `SameSite=Strict`; `TRUSTED_HOSTS` restrito a localhost. |
| A02 Configuração incorreta | Cabeçalhos CSP (`default-src 'self'`, `frame-ancestors 'none'`, `object-src 'none'`, `base-uri 'none'`), `nosniff`, `no-store`, `no-referrer`; sem modo debug; ERP simulado em porta local com token temporário. |
| A03 Cadeia de suprimentos | Dependências com versões fixadas, `pip-audit` e Bandit no CI, Dependabot para pip e GitHub Actions. |
| A04 Falhas criptográficas | Segredos gerados com `secrets` a cada execução; comparação em tempo constante. Nenhum segredo no repositório. |
| A05 Injeção | SQL parametrizado; XML lido com `defusedxml` (DTD e entidades bloqueadas), com limite de tamanho e campos ambíguos rejeitados; Jinja2 com escape automático; resposta da IA restrita às opções do pedido. |
| A06 Design inseguro | A IA apenas sugere; a decisão é humana, com justificativa e histórico; controle de versão evita sobrescrita; saldo verificado em transação. |
| A07 Falhas de autenticação | Código aleatório por execução, limite de 5 tentativas em 5 minutos, sessões com prazo de 1 hora e invalidação ao sair. |
| A08 Integridade | Fluxo de CI com testes, lint e análises a cada push; ações com permissões mínimas (`contents: read`). |
| A09 Registro e alertas | Histórico de decisões por caso no banco; tentativas de acesso incorretas são registradas no log. |
| A10 Condições excepcionais | Páginas de erro sem detalhes internos (400, 403, 404, 405, 409, 413, 500, 503); falhas do ERP ou da IA não aprovam nada. |

## Limites conhecidos

- Conta única de revisão (sem identidade individual) e cookie sem `Secure`, porque o uso é em HTTP local.
- O limite de tentativas vive na memória do processo e reinicia com ele.
- Sem validação de assinatura digital, autorização fiscal ou esquema oficial da NF-e.
- O SQLite não declara chaves estrangeiras no esquema.
- Isto não substitui um teste de invasão nem uma auditoria independente.
