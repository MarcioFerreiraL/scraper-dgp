"""Compara duas extrações (grupos.json) e diz o que mudou no CNPq.

Uso:
    python comparar.py anterior/grupos.json atual/grupos.json > novidades.json

Saída (JSON):
    {"novos": [...], "removidos": [...], "alterados": [{"id", "nome", "secoes": [...]}],
     "resumo": {"novos": n, "removidos": n, "alterados": n, "total_atual": n}}
"""

import json
import sys


def _por_id(grupos):
    return {g["id"]: g for g in grupos}


def _secoes(g):
    return {s["secao"]: s for s in g.get("secoes", [])}


def _ident(g):
    return {"id": g["id"], "nome": g.get("titulo") or g.get("nome_busca", ""), "url": g.get("url", "")}


def comparar(anteriores, atuais):
    a, b = _por_id(anteriores), _por_id(atuais)
    novos = [_ident(b[i]) for i in b if i not in a]
    removidos = [_ident(a[i]) for i in a if i not in b]
    alterados = []
    for i in b:
        if i not in a:
            continue
        sa, sb = _secoes(a[i]), _secoes(b[i])
        mudaram = sorted(n for n in set(sa) | set(sb) if sa.get(n) != sb.get(n))
        if mudaram:
            alterados.append({**_ident(b[i]), "secoes": mudaram})
    return {
        "novos": novos,
        "removidos": removidos,
        "alterados": alterados,
        "resumo": {"novos": len(novos), "removidos": len(removidos),
                   "alterados": len(alterados), "total_atual": len(b)},
    }


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    carregar = lambda p: json.load(open(p, encoding="utf-8"))
    json.dump(comparar(carregar(argv[1]), carregar(argv[2])), sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
