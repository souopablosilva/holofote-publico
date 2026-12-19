"""Título curto do gasto. A camada de IA grava data/titulos_ia.json.

O site não chama API. Com a IA ligada na config, o título versionado entra.
Sem ele, ou com a IA desligada, fica a descrição limpa.
"""
import json
import re
import unicodedata
from pathlib import Path

_PREFIXOS = (
    "contrato de rateio que tem por objeto a execucao de ",
    "contrato de rateio que tem por objeto a ",
    "contrato de rateio que tem por objeto o ",
    "contrato de rateio que tem por objeto ",
    "contrato de rateio que estabelecem o ",
    "contrato de rateio que estabelece o ",
    "contrato de rateio que estabelecem a ",
    "contrato de rateio que estabelece a ",
    "contrato de rateio que estabelecem ",
    "contrato de rateio que estabelece ",
    "contrato de rateio para ",
    "contrato de rateio ",
    "contratacao de empresa ou consorcio de empresas especializadas no ramo de engenharia para o fornecimento e a instalacao de ",
    "contratacao de empresa ou consorcio de empresas especializadas no ramo de engenharia para o fornecimento e a instalacao ",
    "contratacao de empresa ou consorcio de empresas especializadas para ",
    "contratacao de empresa ou consorcio de empresas para ",
    "contratacao de empresa especializada para a realizacao da ",
    "contratacao de empresa especializada para a realizacao de ",
    "contratacao de empresa especializada na prestacao de servico de ",
    "contratacao de empresa especializada na prestacao de serviçode ",
    "contratacao de empresa especializada em ",
    "contratacao de empresa especializada para ",
    "contratacao de empresa para prestacao de servicos de ",
    "contratacao de empresa para ",
    "restituicao de convenio estadual referente a ",
    "restituicao de convenio estadual referente ",
    "concessao do servico de ",
    "pagamento referente a ",
    "despesa com ",
    "contratacao de ",
    "servico de ",
    "locacao de ",
)
_MIUDAS = {"de", "da", "do", "das", "dos", "e", "em", "para", "com", "a", "o", "na", "no"}
_CORTA = _MIUDAS | {"medindo", "incluindo", "conforme", "aproximadamente", "minimo", "mínimo"}
# Cauda incompleta após tirar letra solta (ex.: "tamanho g", "classe i", "cond c").
_CAUDA = {"tamanho", "tam", "cond", "classe", "tipo", "modelo", "grau", "x"}


def _dobrar(texto):
    base = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in base if unicodedata.category(c) != "Mn").lower()


def _miolo(desc):
    bruto = (desc or "").split("|")[0].strip()
    bruto = re.sub(r"(?i)^(lote|item)\s*\d+\s*[-:]\s*", "", bruto)
    bruto = re.sub(r"(?i)^(lote|item)\s*\d+\s*[-:]\s*", "", bruto)
    chave = _dobrar(bruto)
    for prefixo in _PREFIXOS:
        if chave.startswith(prefixo):
            bruto = bruto[len(prefixo):].strip(" -–—")
            chave = _dobrar(bruto)
            break
    bruto = re.split(r"[:;,.]", bruto, maxsplit=1)[0]
    bruto = re.sub(r"\s+", " ", bruto).strip(" .;,")
    return bruto


def _frase(texto):
    texto = (texto or "").strip()
    if not texto:
        return "Pagamento sem descrição"
    return texto[:1].upper() + texto[1:].lower()


def titulo_limpo(desc):
    """Descrição original, sem o prefixo administrativo. Pode passar de 6 palavras."""
    miolo = _miolo(desc)
    if not miolo:
        return "Pagamento sem descrição"
    return _frase(miolo)


def _cortar_curtas(palavras):
    """≤6 palavras; tira miúdas, letra solta (exceto unidade após número) e cauda incompleta."""
    curtas = list(palavras[:6])
    while len(curtas) > 1:
        last = _dobrar(curtas[-1]).strip(".,;-")
        prev = _dobrar(curtas[-2]).strip(".,;-") if len(curtas) > 1 else ""
        if last in _CORTA or last in _CAUDA:
            curtas.pop()
            continue
        if len(last) == 1 and last.isalpha():
            if re.search(r"\d$", prev):
                break
            curtas.pop()
            continue
        break
    return curtas


def titulo_ia_de(desc):
    """Até 6 palavras. É o título que a camada de IA grava no arquivo."""
    miolo = _miolo(desc)
    palavras = [p for p in re.split(r"\s+", miolo) if p]
    if not palavras:
        return "Pagamento sem descrição"
    curtas = _cortar_curtas(palavras)
    return _frase(" ".join(curtas)).rstrip(".,;")


# Data no título (ex.: "Gira carrossel – 02/09" ou "Folha – 08/2026") — a meta já mostra a data.
_DATA_NO_TITULO = re.compile(
    r"\s*[–—-]\s*(?:\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{1,2}/\d{4})\s*$"
)


def sem_data_no_titulo(titulo):
    """Tira sufixo de data do título; a meta diferencia pagamentos iguais."""
    return _DATA_NO_TITULO.sub("", str(titulo or "")).strip()


def limpar_titulo_gravado(titulo):
    """Remove data no fim, token solto e cauda incompleta de um título já gravado."""
    bruto = sem_data_no_titulo(titulo)
    if not bruto:
        return str(titulo or "").strip()
    palavras = [p for p in re.split(r"\s+", bruto) if p]
    if not palavras:
        return bruto
    curtas = _cortar_curtas(palavras)
    # Mantém a grafia já gravada; só corta a cauda.
    novo = " ".join(curtas).rstrip(" .,;-")
    return novo or bruto


def carregar(caminho):
    path = Path(caminho)
    if not path.is_file():
        return {"habilitada": False, "por_pagamento": {}}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if "por_pagamento" not in doc:
        doc = {"habilitada": True, "por_pagamento": doc}
    return doc


def agrupar_gastos(itens, faixas=None):
    """Um gasto por pagamento. Atenção alta primeiro, depois o maior valor."""
    faixas = faixas or {"alta": 70, "media": 45}
    alta = int(faixas.get("alta", 70))
    media = int(faixas.get("media", 45))
    grupos = {}
    for item in itens or []:
        grupos.setdefault(item.get("pagamento_id"), []).append(item)
    gastos = []
    for pid, lista in grupos.items():
        lista = sorted(lista, key=lambda a: (-int(a.get("severidade") or 0), str(a.get("id") or "")))
        principal = lista[0]
        sev = int(principal.get("severidade") or 0)
        if sev >= alta:
            ordem, nivel = 0, "Atenção alta"
        elif sev >= media:
            ordem, nivel = 1, "Atenção média"
        else:
            ordem, nivel = 2, "Atenção baixa"
        gastos.append({
            "pagamento_id": pid,
            "principal": principal,
            "alertas": lista,
            "ordem": ordem,
            "nivel": nivel,
            "valor": int(principal.get("valor") or 0),
        })
    gastos.sort(key=lambda g: (g["ordem"], -g["valor"], str(g["pagamento_id"])))
    return gastos


def titulo_do_gasto(cfg, pagamento_id, desc, doc=None, raiz=None):
    """Respeita ia.habilitada. Sem título no arquivo, usa a descrição limpa."""
    ia = (cfg or {}).get("ia") or {}
    from .regras import PADRAO_TITULOS_IA

    if not ia.get("habilitada", PADRAO_TITULOS_IA.get("habilitada")):
        return titulo_limpo(desc)
    if doc is None:
        caminho = ia.get("titulos") or "data/titulos_ia.json"
        path = Path(caminho)
        if raiz is not None and not path.is_absolute():
            path = Path(raiz) / path
        doc = carregar(path)
    from .regras import PADRAO_TITULOS_IA

    if not doc.get("habilitada", PADRAO_TITULOS_IA.get("habilitada")):
        return titulo_limpo(desc)
    mapa = doc.get("por_pagamento") or {}
    achado = mapa.get(str(pagamento_id))
    if achado:
        return sem_data_no_titulo(achado) or titulo_ia_de(desc)
    # Sem entrada no arquivo: ainda assim corta em ≤6 palavras (mesmo gerador da IA).
    return titulo_ia_de(desc)


_METODO = re.compile(
    r"\s*\([^)]*(?:leitura|nota\s*\d|estat[ií]stica|score|camada|severidade)[^)]*\)",
    re.I,
)
_PREFIXO_MERECE = re.compile(r"(?i)^merece explica[cç][aã]o\s*[:—-]?\s*")


def limpar_porque(texto):
    """Tira método, nota e score. Mantido para testes e legado."""
    bruto = (texto or "").strip()
    if not bruto:
        return ""
    bruto = _METODO.sub("", bruto)
    bruto = re.sub(r"(?i)\bleitura da descri[cç][aã]o\b[,:]?\s*", "", bruto)
    bruto = re.sub(r"(?i)\bnota\s*\d+\b[,:]?\s*", "", bruto)
    bruto = re.sub(r"(?i)\bseveridade\s*\d+\b[,:]?\s*", "", bruto)
    bruto = re.sub(r"(?i)[,.]?\s*a leitura marcou[^.]*\.?", "", bruto)
    bruto = re.sub(r"(?i)[,.]?\s*a leitura (?:autom[aá]tica|do texto)[^.]*\.?", "", bruto)
    bruto = re.sub(r"(?i)\b(estat[ií]stica|score|camada de regra)\b[^.]*\.?", "", bruto)
    bruto = _PREFIXO_MERECE.sub("", bruto)
    bruto = re.sub(r"\s+", " ", bruto).strip(" .;")
    if not bruto:
        return ""
    return bruto[:1].upper() + bruto[1:]


def textos_porque(alertas):
    """Legado: um parágrafo por apontamento, sem método."""
    saida = []
    vistos = set()
    for item in alertas or []:
        limpo = limpar_porque(item.get("porque") or "")
        chave = _dobrar(limpo)
        if not limpo or chave in vistos:
            continue
        vistos.add(chave)
        saida.append(limpo)
    return saida


def fonte_cadastro(alerta):
    """CEIS, CNEP ou doação do TSE quando a prova é o cadastro. Senão None."""
    regra = (alerta or {}).get("regra") or ""
    porque = _dobrar((alerta or {}).get("porque") or "")
    if regra == "empresa_punida" or "ceis" in porque or "cnep" in porque:
        if "cnep" in porque:
            return "Sanção vigente no CNEP."
        return "Sanção vigente no CEIS."
    if regra == "doou_para_campanha" or "doacao" in porque or "tse" in porque:
        return "Doação eleitoral registrada no TSE."
    return None


def paragrafos_porque(alerta, pag, titulo, grupo=None):
    """Dois parágrafos curtos e neutros: o que chamou atenção e o que esclarecer."""
    from .lai import reais

    bruto = alerta.get("valor") if alerta.get("valor") is not None else (pag or {}).get("bruto")
    valor = reais(bruto)
    objeto = (titulo or "").strip() or "o objeto publicado no portal"
    if objeto and objeto[0].isupper() and not objeto[:3].isupper():
        objeto_frase = objeto[:1].lower() + objeto[1:]
    else:
        objeto_frase = objeto
    p1 = f"O pagamento de {valor} tem por objeto {objeto_frase}."
    cadastro = None
    for item in grupo or [alerta]:
        cadastro = fonte_cadastro(item)
        if cadastro:
            break
    if cadastro:
        p1 = f"{p1} {cadastro}"
    p2 = (
        "A prefeitura pode esclarecer o que foi contratado, "
        "a quantidade e como o preço foi formado."
    )
    return [p1, p2]


def fecho_porque():
    """Removido do site. Mantido vazio para não quebrar imports antigos."""
    return ""
