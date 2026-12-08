"""Execute sob demanda com Ollama ativo. Não usa serviço de nuvem."""

from time import perf_counter

from conferir.engine import parse_xml
from conferir.erp import purchase
from conferir.examples import CASES, example
from conferir.investigator import investigate


def run():
    correct = total = 0
    start = perf_counter()
    for i, (name, _, alerts, target) in enumerate(CASES):
        if "Código sem vínculo" not in alerts:
            continue
        item = parse_xml(example(i))["itens"][0]
        guess = investigate(item["descricao"], purchase(item["pedido"])["itens"])
        print(f"{name}: esperado {target or 'sem vínculo'}, obtido {guess or 'sem vínculo'}")
        correct += guess == target
        total += 1
    print(f"{correct}/{total} respostas esperadas em {perf_counter() - start:.1f} s")


if __name__ == "__main__":
    run()
