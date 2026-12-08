"""Avaliação das regras (com e sem busca textual) nos cenários sintéticos."""

from time import perf_counter

from conferir.engine import parse_xml, reconcile
from conferir.erp import purchase
from conferir.examples import CASES, example


def evaluate():
    results = []
    for assisted in [False, True]:
        start = perf_counter()
        exact = missed = false = helpful = wrong = 0
        for i, (_, _, expected, target) in enumerate(CASES):
            r = reconcile(parse_xml(example(i)), purchase, assisted)
            got = set(r["alertas"])
            exact += got == set(expected)
            missed += bool(set(expected) - got)
            false += bool(got - set(expected))
            guesses = r["sugestoes"]
            helpful += target is not None and guesses == [target]
            wrong += bool(guesses) and guesses != [target]
        results.append(
            {
                "modo": "Regras + busca textual" if assisted else "Regras",
                "casos": len(CASES),
                "exatos": exact,
                "omitidos": missed,
                "indevidos": false,
                "sugestoes_corretas": helpful,
                "sugestoes_erradas": wrong,
                "elegiveis": sum(c[3] is not None for c in CASES),
                "ms": round((perf_counter() - start) * 1000, 1),
            }
        )
    return results


if __name__ == "__main__":
    import json

    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
