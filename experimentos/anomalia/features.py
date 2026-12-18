"""Montagem de features sem vazamento temporal.

Histórico do fornecedor e medianas de (elemento, área) usam só pagamentos
estritamente anteriores à data do pagamento corrente (empate de data: id menor).
Só biblioteca padrão — os testes unitários da montagem não precisam do venv ML.
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime
from typing import Any


def data_para_dt(data: int) -> datetime:
    s = str(int(data))
    return datetime(int(s[:4]), int(s[4:6]), int(s[6:8]))


def _mediana(valores: list[float]) -> float | None:
    if not valores:
        return None
    ordenados = sorted(valores)
    n = len(ordenados)
    meio = n // 2
    if n % 2:
        return float(ordenados[meio])
    return (ordenados[meio - 1] + ordenados[meio]) / 2.0


def _idade_cnpj_dias(abertura: str | None, data_pag: int) -> float | None:
    if not abertura:
        return None
    texto = str(abertura).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            ab = datetime.strptime(texto, fmt)
            return float((data_para_dt(data_pag) - ab).days)
        except ValueError:
            continue
    return None


def montar_features(
    pagamentos: list[dict],
    cnpj_cache: dict[str, dict] | None = None,
) -> list[dict[str, Any]]:
    """Devolve uma linha de features por pagamento, na ordem cronológica processada.

    Entrada: lista já filtrada (ex.: só fornecedor). Não altera os dicts originais.
    """
    cnpj_cache = cnpj_cache or {}
    ordenados = sorted(pagamentos, key=lambda p: (p["data"], p["id"]))

    # Estado acumulado: só o que já foi "visto" (pagamentos anteriores).
    forn_primeiro: dict[str, int] = {}
    forn_n: dict[str, int] = defaultdict(int)
    forn_total: dict[str, int] = defaultdict(int)  # centavos
    forn_valores: dict[str, list[float]] = defaultdict(list)  # reais
    grupo_valores: dict[tuple[str, str], list[float]] = defaultdict(list)  # (elemento, area_slug)

    linhas: list[dict[str, Any]] = []
    for p in ordenados:
        doc = p.get("doc") or ""
        data = int(p["data"])
        bruto = int(p["bruto"])
        valor_reais = bruto / 100.0
        dt = data_para_dt(data)
        area_slug = p.get("area_slug") or ""
        elemento = p.get("elemento") or p.get("natureza") or ""
        chave_grupo = (elemento, area_slug)

        # --- histórico estritamente anterior ---
        n_ant = forn_n[doc]
        total_ant = forn_total[doc]
        med_forn = _mediana(forn_valores[doc])
        med_grupo = _mediana(grupo_valores[chave_grupo])
        if doc in forn_primeiro:
            idade_dias = (dt - data_para_dt(forn_primeiro[doc])).days
        else:
            idade_dias = 0

        razao_forn = (valor_reais / med_forn) if med_forn and med_forn > 0 else None
        razao_grupo = (valor_reais / med_grupo) if med_grupo and med_grupo > 0 else None

        # Quantos pagamentos anteriores do mesmo fornecedor caem em ±25% do valor atual.
        n_similares = 0
        if valor_reais > 0:
            lo, hi = valor_reais * 0.75, valor_reais * 1.25
            for v in forn_valores[doc]:
                if lo <= v <= hi:
                    n_similares += 1

        info_cnpj = cnpj_cache.get(doc) if doc else None
        cnpj_idade = None
        cnpj_mei = None
        if info_cnpj:
            cnpj_idade = _idade_cnpj_dias(info_cnpj.get("abertura"), data)
            cnpj_mei = 1.0 if info_cnpj.get("mei") else 0.0

        feat = {
            "id": p["id"],
            "data": data,
            "ano": p.get("ano") or data // 10000,
            "doc": doc,
            "nome": p.get("nome") or "",
            "descricao": p.get("descricao") or "",
            "bruto": bruto,
            "valor_reais": valor_reais,
            "log_valor": math.log1p(max(valor_reais, 0.0)),
            "area_slug": area_slug,
            "area": p.get("area") or "",
            "sub": p.get("sub") or "",
            "elemento": elemento,
            "natureza": p.get("natureza") or "",
            "familia": p.get("familia") or "nao_informada",
            "familia_grupo": p.get("familia_grupo") or "outro",
            "modalidade": p.get("modalidade") or "",
            "mes": dt.month,
            "dia_semana": dt.weekday(),  # 0=segunda … 6=domingo
            "forn_idade_dias": float(idade_dias),
            "forn_n_anteriores": float(n_ant),
            "forn_total_anterior_reais": total_ant / 100.0,
            "forn_n_similares": float(n_similares),
            "razao_valor_mediana_forn": razao_forn,
            "razao_valor_mediana_elem_area": razao_grupo,
            "cnpj_idade_dias": cnpj_idade,
            "cnpj_mei": cnpj_mei,
            "tem_cnpj_cache": 1.0 if info_cnpj else 0.0,
        }
        linhas.append(feat)

        # --- atualiza estado depois de emitir a linha ---
        if doc not in forn_primeiro:
            forn_primeiro[doc] = data
        forn_n[doc] += 1
        forn_total[doc] += bruto
        forn_valores[doc].append(valor_reais)
        grupo_valores[chave_grupo].append(valor_reais)

    return linhas


# Colunas numéricas usadas pelos modelos (após imputação).
FEATURES_MODELO = [
    "log_valor",
    "mes",
    "dia_semana",
    "forn_idade_dias",
    "forn_n_anteriores",
    "forn_total_anterior_log",
    "log_razao_valor_mediana_forn",
    "log_razao_valor_mediana_elem_area",
    "freq_area",
    "freq_sub",
    "freq_elemento",
    "fam_dispensa",
    "fam_inexigibilidade",
    "fam_licitacao",
    "fam_outro",
    "cnpj_idade_dias",
    "cnpj_mei",
    "tem_cnpj_cache",
]


def _freq_map(valores: list[str]) -> dict[str, float]:
    n = len(valores) or 1
    cont: dict[str, int] = defaultdict(int)
    for v in valores:
        cont[v] += 1
    return {k: c / n for k, c in cont.items()}


def preparar_matriz(
    linhas: list[dict[str, Any]],
    freq_area: dict[str, float] | None = None,
    freq_sub: dict[str, float] | None = None,
    freq_elemento: dict[str, float] | None = None,
    ajustar_freq: bool = False,
) -> tuple[list[list[float]], list[str], dict[str, dict[str, float]]]:
    """Converte linhas de features em matriz numérica.

    Frequências categóricas: se ajustar_freq, estima no próprio conjunto (treino);
    senão usa os mapas passados (aplicação em 2026). Categorias novas → freq 0.
    """
    if ajustar_freq:
        freq_area = _freq_map([r["area_slug"] for r in linhas])
        freq_sub = _freq_map([r["sub"] for r in linhas])
        freq_elemento = _freq_map([r["elemento"] for r in linhas])
    else:
        freq_area = freq_area or {}
        freq_sub = freq_sub or {}
        freq_elemento = freq_elemento or {}

    mapas = {"area": freq_area, "sub": freq_sub, "elemento": freq_elemento}
    matriz: list[list[float]] = []

    for r in linhas:
        razao_f = r["razao_valor_mediana_forn"]
        razao_g = r["razao_valor_mediana_elem_area"]
        # Sem histórico: razão neutra 1.0 (não infla anomalia só por ser o 1º pagamento).
        if razao_f is None:
            razao_f = 1.0
        if razao_g is None:
            razao_g = 1.0
        # log1p da razão: comprime caudas sem igualar todos os extremos num teto único.
        log_razao_f = math.log1p(max(float(razao_f), 0.0))
        log_razao_g = math.log1p(max(float(razao_g), 0.0))

        total_ant = r["forn_total_anterior_reais"]
        cnpj_idade = r["cnpj_idade_dias"]
        cnpj_mei = r["cnpj_mei"]
        grupo = r["familia_grupo"]

        vetor = [
            float(r["log_valor"]),
            float(r["mes"]),
            float(r["dia_semana"]),
            float(r["forn_idade_dias"]),
            float(r["forn_n_anteriores"]),
            math.log1p(max(total_ant, 0.0)),
            float(log_razao_f),
            float(log_razao_g),
            float(freq_area.get(r["area_slug"], 0.0)),
            float(freq_sub.get(r["sub"], 0.0)),
            float(freq_elemento.get(r["elemento"], 0.0)),
            1.0 if grupo == "dispensa" else 0.0,
            1.0 if grupo == "inexigibilidade" else 0.0,
            1.0 if grupo == "licitacao" else 0.0,
            1.0 if grupo == "outro" else 0.0,
            float(cnpj_idade) if cnpj_idade is not None else -1.0,
            float(cnpj_mei) if cnpj_mei is not None else -1.0,
            float(r["tem_cnpj_cache"]),
        ]
        matriz.append(vetor)

    return matriz, list(FEATURES_MODELO), mapas
