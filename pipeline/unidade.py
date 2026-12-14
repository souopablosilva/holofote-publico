"""Quantidade e unidade no texto do pagamento.

Regex quando a frase é explícita. Um arquivo de rótulos, no mesmo modelo da
camada de IA, cobre o que a regex não lê. Sem quantidade no texto, não há preço
unitário: não se inventa número.
"""
import hashlib
import json
import re
from pathlib import Path

from pipeline.funcoes import dobrar

UNIDADES = {
    "km": "km",
    "kwh": "kWh",
    "m2": "m²",
    "aluno": "aluno",
    "litro": "litro",
    "hora": "hora",
    "unidade": "unidade",
}


def _numero(texto):
    s = (texto or "").strip()
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        valor = float(s)
    except ValueError:
        return None
    if valor <= 0 or valor > 1_000_000:
        return None
    if 1990 <= valor <= 2035 and "." not in texto and "," not in texto:
        return None
    return valor


def _centavos_de_reais(reais):
    return int(round(reais * 100))


def _janela_ruim(texto, inicio, fim):
    antes = texto[max(0, inicio - 40):inicio]
    depois = texto[fim:fim + 24]
    if any(p in antes for p in ("capacidade", "tanque", "codigo", "processo", "rodovia", "estrada", "br ", " sp ")):
        return True
    if antes.rstrip().endswith("sp") or antes.rstrip().endswith("br"):
        return True
    if "semanais" in depois or "consumidora" in depois:
        return True
    return False


def extrair(texto):
    """Devolve unidade, quantidade, preço em centavos e confiança. Ou None."""
    t = dobrar(texto).replace("m²", "m2").replace("metros quadrados", "m2")
    if not t:
        return None
    taxa = re.search(
        r"(?:r\$\s*)?(\d{1,4})\s+(\d{2})\s*/\s*(km|kwh|m2|aluno)\b",
        t,
    )
    if taxa and not _janela_ruim(t, taxa.start(), taxa.end()):
        reais = int(taxa.group(1)) + int(taxa.group(2)) / 100
        return _saida(taxa.group(3), None, _centavos_de_reais(reais), "alta", "regex")
    taxa = re.search(r"(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})\s*/\s*(km|kwh|m2|aluno)\b", t)
    if taxa and not _janela_ruim(t, taxa.start(), taxa.end()):
        reais = _numero(taxa.group(1))
        if reais:
            return _saida(taxa.group(2), None, _centavos_de_reais(reais), "alta", "regex")
    rota = re.search(r"rota\s+\d+\s+km\s+(\d{1,3}(?:\.\d{3})*,\d+|\d+(?:,\d+)?)\b", t)
    if rota and not _janela_ruim(t, rota.start(), rota.end()):
        quantidade = _numero(rota.group(1))
        if quantidade:
            return _saida("km", quantidade, None, "media", "regex")
    qtd = re.search(
        r"(?<![\d/])(\d{1,3}(?:\.\d{3})*,\d+|\d+(?:,\d+)?)\s*(km|kwh|m2|alunos|litros)\b",
        t,
    )
    if qtd and not _janela_ruim(t, qtd.start(), qtd.end()):
        unidade = {"alunos": "aluno", "litros": "litro"}.get(qtd.group(2), qtd.group(2))
        quantidade = _numero(qtd.group(1))
        if quantidade:
            return _saida(unidade, quantidade, None, "media", "regex")
    return None


def _saida(unidade, quantidade, preco, confianca, origem):
    return {
        "unidade": unidade,
        "rotulo": UNIDADES.get(unidade, unidade),
        "quantidade": quantidade,
        "preco": preco,
        "confianca": confianca,
        "origem": origem,
    }


def chave_texto(texto):
    nucleo = dobrar(texto or "")[:180]
    return hashlib.sha256(nucleo.encode("utf-8")).hexdigest()[:16]


def ler_rotulos(caminho):
    path = Path(caminho) if caminho else None
    if not path or not path.is_file():
        return {}
    bruto = json.loads(path.read_text(encoding="utf-8"))
    saida = {}
    for item in bruto.get("rotulos") or []:
        if item.get("chave"):
            saida[item["chave"]] = item
    return saida


def do_rotulo(texto, rotulos):
    item = (rotulos or {}).get(chave_texto(texto))
    if not item or not item.get("unidade"):
        return None
    quantidade = item.get("quantidade")
    preco = item.get("preco")
    if quantidade is not None:
        quantidade = float(quantidade)
    if preco is not None:
        preco = int(preco)
    if not quantidade and not preco:
        return None
    return _saida(
        item["unidade"],
        quantidade,
        preco,
        item.get("confianca") or "media",
        "arquivo",
    )


def medida(texto, rotulos=None):
    """Regex primeiro. O rótulo lido entra só quando a regex não acha."""
    achado = extrair(texto)
    if achado:
        return achado
    return do_rotulo(texto, rotulos)


ORDEM_CONFIANCA = {"baixa": 0, "media": 1, "alta": 2}


def aceita_confianca(conf, minima):
    return ORDEM_CONFIANCA.get(conf or "baixa", 0) >= ORDEM_CONFIANCA.get(minima or "media", 1)


def _mediana_inteira(valores):
    import statistics
    return int(statistics.median(valores))


def faixa_unidade(itens, rc):
    """Faixa regional só com a mesma unidade. Menos cidades que o mínimo: preço local, sem alerta.

    Cada item: local (bool), cidade, preco (centavos), confianca.
    O ano não entra aqui: quem chama já recortou os pagamentos.
    """
    rc = rc or {}
    minima = rc.get("confianca_minima") or "media"
    min_cidades = int(rc.get("min_cidades") or 3)
    mult = float(rc.get("multiplicador") or 2.5)
    uteis = [i for i in itens or [] if i.get("preco") and aceita_confianca(i.get("confianca"), minima)]
    vizinhos = {}
    locais = []
    for item in uteis:
        if item.get("local"):
            locais.append(int(item["preco"]))
        else:
            vizinhos.setdefault(item.get("cidade") or "", []).append(int(item["preco"]))
    por_viz = {c: _mediana_inteira(v) for c, v in vizinhos.items() if c and v}
    local = _mediana_inteira(locais) if locais else None
    base = {
        "cidades": len(por_viz),
        "mediana": None,
        "min": None,
        "max": None,
        "local": local,
        "acima": False,
        "vezes": None,
    }
    if len(por_viz) < min_cidades or not local:
        return base
    valores = list(por_viz.values())
    mediana = _mediana_inteira(valores)
    if mediana <= 0:
        return base
    teto = max(valores)
    vezes = local / mediana
    base.update({
        "mediana": mediana,
        "min": min(valores),
        "max": teto,
        "vezes": round(vezes, 1),
        "acima": local >= mult * mediana and local > teto,
    })
    return base


def preco_efetivo(medida_info, bruto):
    """Centavos por unidade. Taxa declarada no texto prevalece sobre total/quantidade."""
    if not medida_info:
        return None
    if medida_info.get("preco"):
        return int(medida_info["preco"])
    qtd = medida_info.get("quantidade") or 0
    if qtd > 0 and bruto and bruto > 0:
        return int(bruto / qtd)
    return None
