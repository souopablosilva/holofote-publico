"""Alertas que não estavam na última geração publicada.

Sem arquivo anterior, a lista fica vazia: a primeira carga não marca o ano
inteiro como novidade da semana.
"""
import json
from pathlib import Path


def ids_de(caminho):
    path = Path(caminho)
    if not path.is_file():
        return None
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {a.get("id") for a in (doc.get("itens") or []) if a.get("id")}


def diferenca(anteriores, atuais):
    if anteriores is None:
        return []
    return sorted(i for i in atuais if i not in anteriores)


def iso_de_rotulo(rotulo):
    dia, mes, ano = str(rotulo).split("/")
    return f"{int(ano):04d}-{int(mes):02d}-{int(dia):02d}"


def gravar(raiz, ids, rotulo, cfg=None):
    doc = {
        "atualizado_em": iso_de_rotulo(rotulo),
        "rotulo": rotulo,
        "ids": list(ids),
    }
    from .saida import pasta_dados

    destino = pasta_dados(raiz, cfg) / "novos.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return doc
