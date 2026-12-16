"""Tipo de gasto a partir do elemento da despesa e da descrição.

Mesma ordem do `tipoGasto` em assets/lib.js. Nada de cidade ou fornecedor.
"""
import re
import unicodedata

_ELEMENTO = {
    "18": "Bolsas",
    "30": "Materiais",
    "32": "Distribuição",
    "35": "Consultoria",
    "40": "Tecnologia",
    "51": "Obras",
    "52": "Equipamentos",
    "71": "Dívida",
}

_TEXTO = (
    ("Eventos", (
        "show", "apresenta", "artist", "decora", "natal", "palco", "tenda",
        "espetac", "festival", "atrac", "sonoriz", "ecad", "infla", "brinquedo",
        "campeonato", "e-sport", "e sport",
    )),
    ("Alimentação", ("buffet", "coffee", "coffe")),
    ("Locação de imóvel", (
        "locacao de imovel", "locacao do imovel", "locacao de imoveis",
    )),
    ("Limpeza", ("limpeza", "lavanderia")),
    ("Obras", ("demoli", "construc", "reforma", "manutenc", "conserva", "revitaliz")),
    ("Transporte", ("transporte coletivo", "transporte escolar")),
)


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
