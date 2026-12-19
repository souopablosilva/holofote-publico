"""Tipo de gasto a partir do elemento da despesa e da descrição.

Mesma ordem do `tipoGasto` em assets/lib.js. Nada de cidade ou fornecedor.
As listas vêm de pipeline/regras.json.
"""
import re
import unicodedata

from .regras import TIPO_GASTO

_ELEMENTO = dict(TIPO_GASTO["elemento"])
_TEXTO = tuple((nome, tuple(chaves)) for nome, chaves in TIPO_GASTO["texto"])


def _sem_acento(texto):
    base = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in base if unicodedata.category(c) != "Mn").lower()


def tipo_gasto(nat, desc, funcao=""):
    m = re.search(r"(\d)\.(\d)\.(\d{2})\.(\d{2})", str(nat or ""))
    code = m.group(4) if m else ""
    if code and code not in ("39", "36", "37"):
        return _ELEMENTO.get(code, "Serviços")
    d = _sem_acento(desc)
    for nome, chaves in _TEXTO:
        if any(k in d for k in chaves):
            return nome
    area = (funcao or "").strip()
    if area and area != "Sem área definida":
        return area
    return "Serviços"
