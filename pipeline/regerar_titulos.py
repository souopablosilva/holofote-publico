"""Regrava em data/titulos_ia.json o título dos pagamentos com mais de um item.

Pagamento de 1 item mantém o título gravado. Pagamento de vários itens ganha o
título do objeto da licitação (data/proc.json) ou o resumo do conjunto.

Uso: python3 -m pipeline.regerar_titulos [ano]
"""
import json
import sys
from pathlib import Path

from .titulos import n_itens_da_desc, titulo_multi_itens

RAIZ = Path(__file__).resolve().parent.parent


def objeto_do_pagamento(proc, pagamento_id):
    """Objeto da licitação vinculada ao pagamento em proc.json, ou None."""
    elo = (proc.get("porPag") or {}).get(str(pagamento_id))
    if not elo:
        return None
    return ((proc.get("proc") or {}).get(elo[0]) or {}).get("objeto")


def linhas_pagamento(pag):
    """(id, desc) de cada linha do pag.json colunar."""
    campos = {nome: i for i, nome in enumerate(pag["fields"])}
    descs = pag["dicts"]["desc"]
    for linha in pag["rows"]:
        yield linha[campos["id"]], descs[linha[campos["desc"]]]


def corrigir(mapa, pag, proc):
    """Devolve (novo_mapa, quantos_multi). Só mexe nos pagamentos de vários itens."""
    novo = dict(mapa)
    multi = 0
    for pid, desc in linhas_pagamento(pag):
        if n_itens_da_desc(desc) > 1:
            novo[str(pid)] = titulo_multi_itens(desc, objeto_do_pagamento(proc, pid))
            multi += 1
    return novo, multi


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ano = argv[0] if argv else "2026"
    pag = json.loads((RAIZ / "data" / "anos" / ano / "pag.json").read_text(encoding="utf-8"))
    proc = json.loads((RAIZ / "data" / "proc.json").read_text(encoding="utf-8"))
    caminho = RAIZ / "data" / "titulos_ia.json"
    doc = json.loads(caminho.read_text(encoding="utf-8"))
    doc["por_pagamento"], multi = corrigir(doc["por_pagamento"], pag, proc)
    caminho.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{multi} pagamentos de vários itens regravados em {caminho.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
