"""Limpezas do ranking de anomalia (treino + pós-score).

1. Excluir utilidades/concessionárias do treino e do ranking.
2. Agrupar pagamentos recorrentes do mesmo credor/objeto.
3. Reduzir peso de medicamento comprado por pregão.
"""
from __future__ import annotations

import re
import unicodedata

# Órgãos / concessionárias (mesmo espírito de excluir_nome do pipeline).
EXCLUIR_NOME = [
    "COMPANHIA PAULISTA", "FORCA E LUZ", "FORÇA E LUZ", "CPFL",
    "SANEAMENTO", "SANASA", "CORREIOS", "BANCO ", "CAIXA ECONOMICA", "CAIXA ECONÔMICA",
    "TRIBUNAL", "MINISTERIO", "MINISTÉRIO", "SEGURO SOCIAL",
    "MUNICIPIO DE", "MUNICÍPIO DE", "PREFEITURA", "UNIÃO", "UNIAO",
    "ESTADO DE SAO", "ESTADO DE SÃO", "FUNDO MUNICIPAL", "FUNDO ESTADUAL",
    "CAMARA MUNICIPAL", "CÂMARA MUNICIPAL", "PRODESP", "SERPRO",
    "TELEFONICA", "TELEFÔNICA", "VIVO S", "CLARO S", "TIM S",
    "ENERGISA", "SABESP",
]

EXCLUIR_DESC = [
    "energia eletr", "energia elétr", "fornecimento de agua", "fornecimento de água",
    "agua e esgoto", "água e esgoto", "telefone", "telefonia", "folha de pagamento",
    "rateio", "bolsa educacao", "bolsa educação", "pensao aliment", "pensão aliment",
]

FARMA_DESC = (
    "medicament", "farmac", "comprimido", "capsula", "cápsula", "ampola",
    "solucao injet", "solução injet", "vacina", "insulina", "antibio",
)

MIN_CENTAVOS_REVISAO = 500_000  # R$ 5.000
PESO_MED_PREGAO = 0.35


def _sem_acento(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", s or "")
        if not unicodedata.combining(c)
    )


def normalizar_descricao(desc: str) -> str:
    t = _sem_acento(desc or "").lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def excluir_nome(nome: str) -> bool:
    n = (nome or "").upper()
    return any(p.upper() in n for p in EXCLUIR_NOME)


def excluir_desc(desc: str) -> bool:
    d = (desc or "").lower()
    return any(p in d for p in EXCLUIR_DESC)


def natureza_folha(natureza: str) -> bool:
    """Elementos 3.1.* (pessoal) ainda no bucket fornecedor."""
    el = (natureza or "").split("—", 1)[0].strip()
    return el.startswith("3.1.") or el.startswith("31")


def elegivel_treino(pag: dict) -> bool:
    """Quem entra no fit do Isolation Forest (e no universo do ranking)."""
    if int(pag.get("bruto") or 0) <= 0:
        return False
    if (pag.get("bucket") or "") != "fornecedor":
        return False
    if excluir_nome(pag.get("nome") or ""):
        return False
    if excluir_desc(pag.get("descricao") or ""):
        return False
    if natureza_folha(pag.get("natureza") or pag.get("elemento") or ""):
        return False
    return True


def eh_parcela_recorrente(feat: dict) -> bool:
    n_sim = feat.get("forn_n_similares") or 0
    if n_sim >= 3:
        return True
    n = feat.get("forn_n_anteriores") or 0
    razao = feat.get("razao_valor_mediana_forn")
    if razao is None:
        return False
    return n >= 6 and 0.7 <= razao <= 1.4


def marcar_ruido(feat: dict) -> str | None:
    """Rede de segurança pós-score (além da exclusão no treino)."""
    if int(feat.get("bruto") or 0) < MIN_CENTAVOS_REVISAO:
        return "valor_baixo"
    if excluir_nome(feat.get("nome") or ""):
        return "orgao_ou_concessionaria"
    if excluir_desc(feat.get("descricao") or ""):
        return "utilidade_ou_folha_textual"
    if eh_parcela_recorrente(feat):
        return "parcela_recorrente"
    return None


def eh_medicamento_pregao(feat: dict) -> bool:
    familia_grupo = feat.get("familia_grupo") or ""
    if familia_grupo != "licitacao":
        return False
    el = (feat.get("elemento") or "").replace(" ", "")
    if el.startswith("3.3.90.32") or el.startswith("339032"):
        return True
    if el.startswith("3.3.90.30") or el.startswith("339030"):
        d = (feat.get("descricao") or "").lower()
        if any(p in d for p in FARMA_DESC):
            return True
    d = (feat.get("descricao") or "").lower()
    return any(p in d for p in FARMA_DESC) and int(feat.get("forn_n_anteriores") or 0) >= 3


def peso_medicamento_pregao(feat: dict) -> float:
    """Multiplicador do score (1.0 = sem mudança)."""
    if eh_medicamento_pregao(feat):
        return PESO_MED_PREGAO
    return 1.0


def chave_grupo(feat: dict, tol_rel: float = 0.15) -> str:
    """Agrupa recorrentes: credor + objeto normalizado + faixa de valor."""
    doc = str(feat.get("doc") or "")
    desc = normalizar_descricao(feat.get("descricao") or "")
    bruto = int(feat.get("bruto") or 0)
    # Balde logarítmico grosso + tolerância relativa via arredondamento.
    if bruto <= 0:
        faixa = "0"
    else:
        # Arredonda para a tol_rel mais próxima (ex.: 15%).
        passo = max(int(bruto * tol_rel), 1)
        faixa = str((bruto // passo) * passo)
    return f"{doc}|{desc}|{faixa}"


def agrupar_recorrentes(linhas: list[dict]) -> list[dict]:
    """Mantém o maior score de cada grupo (credor+objeto+valor±tol)."""
    melhor: dict[str, dict] = {}
    for row in linhas:
        k = chave_grupo(row)
        atual = melhor.get(k)
        if atual is None or float(row.get("score_ajuste") or row.get("iforest_score") or 0) > float(
            atual.get("score_ajuste") or atual.get("iforest_score") or 0
        ):
            melhor[k] = row
    return list(melhor.values())
