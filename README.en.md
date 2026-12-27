# Conferir

[![CI](https://github.com/Victor01266/conferir/actions/workflows/tests.yml/badge.svg)](https://github.com/Victor01266/conferir/actions/workflows/tests.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

*[Leia em português](README.md)*

**Invoice checking for purchasing teams, with evidence and a human decision.**

Conferir (Portuguese for "to check") compares a Brazilian electronic invoice (NF-e, in XML) with the purchase order and the
receiving records. It highlights what does not match and puts everything on one screen so the person in charge can review it
and record a decision.

Picture an order for **100 units at R$ 20** and an invoice with the same units at **R$ 23**. Conferir shows the documents
side by side and points out a **R$ 300 difference**.

![Demo: sign-in, queue, a R$ 300 difference, and the recorded decision](docs/img/demo.gif)

> The interface is in Portuguese.

## What it does

- Imports the invoice XML and looks up the order and the receipts in a simulated ERP.
- Finds differences in supplier, product, unit, quantity, price, and subtotal.
- Uses text search to suggest matches between product descriptions. An optional step asks a local model running on Ollama;
  the reviewer confirms the match.
- Records decisions with a reason and a history, and keeps track of the balance across invoices approved in this installation.
- Has a queue, filters, and made-up scenarios to try the whole flow.

## How it works

The rules compare, the search and the model only suggest, and a person decides. The model never approves an invoice and never
changes a match by itself. See [the architecture](docs/ARQUITETURA.md) (Portuguese).

## Run it

**Requirement:** Python 3.12. The model step is optional and needs Ollama with a local model.

On Windows, run `iniciar.cmd`. The address and a temporary access code show up in the terminal. On other systems:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m conferir
```

Open <http://127.0.0.1:8742> and use the code from the terminal. Set `CONFERIR_PORT` to use another port.

### A tour

1. Open **Diferença de preço** (price difference) and compare the invoice with the order and the receipt.
2. In **Embalagem com outro código** (package with another code), look at the suggested product and confirm the match.
3. Record a decision with a reason and check the history.
4. In the queue, download and import the sample XML. Import it again to see the duplicate being caught.

## Tests

```bash
python -m unittest discover -s tests -t . -v
python -m conferir.evaluate
```

The first command runs the test suite. The second runs 13 synthetic scenarios with and without text search. The samples are
small: they show that it works, they do not prove performance on real data.

## Security

The controls, mapped to the OWASP Top 10, and the known limits are in [SECURITY.md](SECURITY.md) (Portuguese). Please use
GitHub's private reporting for vulnerabilities.

## Scope and limits

This is a portfolio project for local use with fictional data. The ERP is simulated. It does not validate the digital
signature, the tax authorization, or the official NF-e schema. Freight, taxes, discounts, and payments are out of scope. Any
business use would need real integration, individual identities, tax validation, and an independent security review.

## License

[MIT](LICENSE)

## Author

Victor Paz · [LinkedIn](https://www.linkedin.com/in/victor-paz-oliveir/) · [GitHub](https://github.com/Victor01266)
