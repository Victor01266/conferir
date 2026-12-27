# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [1.0.1] - 2026-12-27

### Adicionado
- README em inglês.

### Alterado
- scikit-learn 1.10.0 e narwhals 2.31.0; `actions/checkout` 7 e `actions/setup-python` 7 no CI.

## [1.0.0] - 2026-12-08

### Adicionado
- Conferência de NF-e (XML) com pedido e recebimento em ERP simulado.
- Alertas de fornecedor, produto, unidade, quantidade, preço e subtotal.
- Busca textual e investigação opcional com modelo local (Ollama); decisão sempre humana.
- Fila com busca e filtro, histórico de decisões e controle de saldo entre notas aprovadas.
- Acesso por código temporário, CSRF, limite de tentativas, CSP e leitura segura de XML.
- Testes automatizados, avaliação de 13 cenários, CI com lint e análises de segurança.
