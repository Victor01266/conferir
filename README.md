# Conferir

[![CI](https://github.com/Victor01266/conferir/actions/workflows/tests.yml/badge.svg)](https://github.com/Victor01266/conferir/actions/workflows/tests.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)
[![Segurança](https://img.shields.io/badge/seguran%C3%A7a-OWASP%20Top%2010-informational)](SECURITY.md)

*[Read in English](README.en.md)*

**Conferência de notas fiscais para compras, com evidências e decisão humana.**

O Conferir cruza dados de uma NF-e em XML com o pedido de compra e os registros de recebimento. A aplicação destaca diferenças e reúne as informações para que o responsável revise e registre sua decisão.

Imagine um pedido de **100 unidades a R$ 20** e uma nota com as mesmas unidades a **R$ 23**. O Conferir apresenta os documentos lado a lado e aponta **R$ 300 de diferença**.

![Demonstração: acesso, fila, diferença de R$ 300 e decisão registrada](docs/img/demo.gif)

## Funcionalidades

- Importação de XML e consulta de pedido e recebimentos em um ERP simulado.
- Identificação de divergências de fornecedor, produto, unidade, quantidade, preço e subtotal.
- Busca textual para sugerir equivalências entre descrições de produtos. Uma investigação opcional usa um modelo instalado no Ollama; o revisor confirma o vínculo.
- Decisões com justificativa e histórico, além de controle do saldo considerando notas aprovadas nesta instalação.
- Fila de conferências, filtros e cenários fictícios para experimentar o fluxo.

## Como funciona

```mermaid
flowchart LR
    U[Pessoa revisora] --> WEB[Interface web]
    XML[XML da NF-e] --> WEB
    WEB --> APP[Aplicação Flask]
    APP --> ERP[ERP simulado: pedido e recebimento]
    APP --> MOTOR[Regras de conferência]
    ERP --> MOTOR
    MOTOR --> BUSCA[Busca textual de produtos]
    APP -. investigação opcional .-> IA[Ollama: modelo local]
    MOTOR --> APP
    BUSCA --> APP
    IA -. sugestão .-> APP
    APP --> DB[(SQLite: casos e histórico)]
    APP --> WEB
```

A aplicação analisa a nota, consulta os dados fictícios e mostra as diferenças. A busca e o modelo apenas sugerem vínculos; a decisão é registrada pela pessoa revisora. Para detalhes, consulte [a arquitetura](docs/ARQUITETURA.md).

## Executar localmente

**Requisito:** Python 3.12. O recurso de investigação por modelo é opcional e requer Ollama e um modelo local instalado.

No Windows, execute `iniciar.cmd`. O endereço e o código temporário de acesso aparecem no terminal. Mantenha a janela aberta enquanto usa a aplicação.

Em outros sistemas, ou para configurar manualmente:

```bash
python -m venv .venv
```

Ative o ambiente virtual com `.venv\Scripts\activate` no Windows ou `source .venv/bin/activate` no macOS/Linux. Em seguida:

```bash
python -m pip install -r requirements.txt
python -m conferir
```

Acesse <http://127.0.0.1:8742> e use o código exibido no terminal. Para escolher outra porta, defina `CONFERIR_PORT` antes da execução. Os dados persistem na pasta `ConferirDemo` dentro de `LOCALAPPDATA` no Windows ou da pasta pessoal nos demais sistemas.

### Roteiro para conhecer o sistema

1. Abra **Diferença de preço** e compare a nota com o pedido e o recebimento.
2. Em **Embalagem com outro código**, examine a sugestão de produto e confirme o vínculo no item.
3. Registre uma decisão com justificativa e consulte o histórico.
4. Na fila, baixe e importe o XML de exemplo. Repita a importação para verificar a detecção de duplicidade.
5. Em **Avaliação**, compare as regras com e sem busca textual nos cenários de demonstração.

Para usar **Investigar com IA local**, inicie o Ollama e instale `gemma3:4b`, ou informe outro modelo local pela variável `CONFERIR_MODEL`. O modelo não aprova notas nem altera vínculos automaticamente.

## Testes

```bash
python -m unittest discover -s tests -t . -v
python -m conferir.evaluate
```

O primeiro comando executa a suíte de testes; o segundo apresenta os resultados de 13 cenários sintéticos. Para avaliar o modelo local em quatro exemplos adicionais, com Ollama em execução:

```bash
python -m conferir.avaliar_modelo
```

As amostras são pequenas e servem para demonstrar o funcionamento, não para comprovar desempenho em dados reais.

## Tecnologias e estrutura

Python, Flask, SQLite, scikit-learn, HTML, CSS e JavaScript. Ollama é opcional.

| Caminho | Responsabilidade |
| --- | --- |
| `conferir/app.py` | Rotas, sessão, persistência e decisões |
| `conferir/engine.py` | Leitura do XML, comparação e busca textual |
| `conferir/erp.py` | Dados e serviço de ERP fictício |
| `conferir/investigator.py` | Consulta opcional ao modelo local |
| `conferir/templates/` e `conferir/static/` | Interface |
| `conferir/examples.py` e `conferir/evaluate.py` | Cenários e avaliação |
| `tests/` | Testes automatizados, incluindo verificações de segurança |
| `docs/` | Arquitetura e imagens |

## Segurança

Os controles, mapeados ao OWASP Top 10, e os limites conhecidos estão em [SECURITY.md](SECURITY.md). Para relatar uma vulnerabilidade, use o relato privado do GitHub.

## Contribuição

Veja [CONTRIBUTING.md](CONTRIBUTING.md) e o [CHANGELOG](CHANGELOG.md). Este projeto segue o [Código de conduta](CODE_OF_CONDUCT.md).

## Escopo e limites

Este é um projeto de portfólio para uso local com dados fictícios. A integração de ERP é simulada. O saldo considera somente aprovações registradas nesta instalação, sem conciliação com notas externas ou cancelamentos. A aplicação não valida assinatura digital, autorização fiscal ou o esquema oficial da NF-e; frete, impostos, descontos e pagamentos estão fora do escopo.

Antes de qualquer uso empresarial são necessárias integração e conciliação reais, identidade individual, validação fiscal, revisão independente de segurança e testes com as regras do processo. Consulte [a arquitetura e os limites](docs/ARQUITETURA.md).

## Licença

[MIT](LICENSE).

## Autor

Victor Paz · [LinkedIn](https://www.linkedin.com/in/victor-paz-oliveir/) · [GitHub](https://github.com/Victor01266)
