"""Orquestra o experimento: carrega → features → treina → cruza → grava saída."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

# Permite `python3 -m experimentos.anomalia.rodar` a partir da raiz.
_RAIZ_EXP = Path(__file__).resolve().parent
_RAIZ_REPO = _RAIZ_EXP.parents[1]
if str(_RAIZ_REPO) not in sys.path:
    sys.path.insert(0, str(_RAIZ_REPO))

from experimentos.anomalia.carregar import (  # noqa: E402
    carregar_anos,
    carregar_cnpj_cache,
    ids_alertas,
    resumo_anos,
    so_fornecedor,
)
from experimentos.anomalia.features import montar_features, preparar_matriz  # noqa: E402
from experimentos.anomalia.modelo import frase_neutra, top_features_linha, treinar_e_pontuar  # noqa: E402

ANOS = [2021, 2022, 2023, 2024, 2025, 2026]
ANO_TESTE = 2026
SAIDA = _RAIZ_EXP / "saida"

# Órgãos / concessionárias óbvias (mesmo espírito de excluir_nome do pipeline).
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

# Descrições típicas de parcela / utilidade (ruído para anomalia de valor).
EXCLUIR_DESC = [
    "energia eletr", "energia elétr", "fornecimento de agua", "fornecimento de água",
    "agua e esgoto", "água e esgoto", "telefone", "telefonia", "folha de pagamento",
    "rateio", "bolsa educacao", "bolsa educação", "pensao aliment", "pensão aliment",
]


def _excluir_nome(nome: str) -> bool:
    n = (nome or "").upper()
    return any(p.upper() in n for p in EXCLUIR_NOME)


def _excluir_desc(desc: str) -> bool:
    d = (desc or "").lower()
    return any(p in d for p in EXCLUIR_DESC)


def _eh_parcela_recorrente(feat: dict) -> bool:
    """Heurística: valor já se repetiu várias vezes no histórico do fornecedor (±25%)."""
    n_sim = feat.get("forn_n_similares") or 0
    if n_sim >= 3:
        return True
    n = feat.get("forn_n_anteriores") or 0
    razao = feat.get("razao_valor_mediana_forn")
    if razao is None:
        return False
    return n >= 6 and 0.7 <= razao <= 1.4


# Abaixo disso o Isolation Forest pega “estranheza” de valor ínfimo (ex.: R$ 0,04),
# pouco útil para a pergunta cívica “merece explicação?”.
MIN_CENTAVOS_REVISAO = 500_000  # R$ 5.000


def marcar_ruido(feat: dict) -> str | None:
    if int(feat.get("bruto") or 0) < MIN_CENTAVOS_REVISAO:
        return "valor_baixo"
    if _excluir_nome(feat.get("nome") or ""):
        return "orgao_ou_concessionaria"
    if _excluir_desc(feat.get("descricao") or ""):
        return "utilidade_ou_folha_textual"
    if _eh_parcela_recorrente(feat):
        return "parcela_recorrente"
    return None


def _escrever_csv(caminho: Path, linhas: list[dict], campos: list[str]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        for row in linhas:
            w.writerow(row)


def main() -> dict:
    print("Carregando resumo por ano…", flush=True)
    resumos = resumo_anos(ANOS, _RAIZ_REPO)
    for r in resumos:
        print(
            f"  {r['ano']}: total={r['total']} forn+={r['fornecedor_bruto_positivo']} "
            f"bucket={r['por_bucket']} {r['data_min']}→{r['data_max']} "
            f"completo={r['calendario_completo']} folha_ausente={r['folha_ausente']}",
            flush=True,
        )

    print("Carregando pagamentos…", flush=True)
    todos = so_fornecedor(carregar_anos(ANOS, _RAIZ_REPO))
    cnpj = carregar_cnpj_cache(_RAIZ_REPO)
    print(f"  fornecedor bruto>0: {len(todos)}; cnpj em cache: {len(cnpj)}", flush=True)

    print("Montando features (sem vazamento temporal)…", flush=True)
    feats = montar_features(todos, cnpj)
    por_ano = {}
    for f in feats:
        por_ano.setdefault(f["ano"], []).append(f)
    for ano in ANOS:
        print(f"  features {ano}: {len(por_ano.get(ano, []))}", flush=True)

    treino = [f for f in feats if f["ano"] < ANO_TESTE]
    teste = [f for f in feats if f["ano"] == ANO_TESTE]
    Xtr, nomes, mapas = preparar_matriz(treino, ajustar_freq=True)
    Xte, _, _ = preparar_matriz(
        teste,
        freq_area=mapas["area"],
        freq_sub=mapas["sub"],
        freq_elemento=mapas["elemento"],
        ajustar_freq=False,
    )
    Xtr_a = np.asarray(Xtr, dtype=float)
    Xte_a = np.asarray(Xte, dtype=float)
    print(f"  matriz treino {Xtr_a.shape}, teste {Xte_a.shape}", flush=True)

    print("Treinando Isolation Forest + baselines…", flush=True)
    resultado = treinar_e_pontuar(Xtr_a, Xte_a, nomes)
    print(f"  LOF treinado com n={resultado['lof_n_treino']}", flush=True)

    alertados = ids_alertas(_RAIZ_REPO)
    print(f"  alertas pagamento_id únicos: {len(alertados)}", flush=True)

    enriquecidos = []
    for i, feat in enumerate(teste):
        top_f = top_features_linha(resultado["z_por_feature"][i], nomes, k=5)
        ruido = marcar_ruido(feat)
        row = {
            **feat,
            "iforest_score": float(resultado["iforest_score"][i]),
            "z_robusto": float(resultado["z_robusto"][i]),
            "lof_score": float(resultado["lof_score"][i]),
            "top_features": "; ".join(f"{k}={v:+.2f}" for k, v in top_f),
            "frase": frase_neutra(feat, top_f),
            "ja_alerta": int(feat["id"] in alertados),
            "filtro_ruido": ruido or "",
        }
        enriquecidos.append(row)

    # Ranking principal: Isolation Forest (bruto, sem filtro de ruído).
    enriquecidos.sort(key=lambda r: -r["iforest_score"])
    for rank, r in enumerate(enriquecidos, start=1):
        r["rank_iforest"] = rank

    # Rankings alternativos para o relatório.
    por_z = sorted(enriquecidos, key=lambda r: -r["z_robusto"])
    por_lof = sorted(enriquecidos, key=lambda r: -r["lof_score"])
    id_para_rank_z = {r["id"]: i + 1 for i, r in enumerate(por_z)}
    id_para_rank_lof = {r["id"]: i + 1 for i, r in enumerate(por_lof)}
    for r in enriquecidos:
        r["rank_z"] = id_para_rank_z[r["id"]]
        r["rank_lof"] = id_para_rank_lof[r["id"]]

    # Ranking útil para revisão: remove ruído óbvio (concessionária, utilidade, parcela).
    filtrados = [r for r in enriquecidos if not r["filtro_ruido"]]
    for rank, r in enumerate(filtrados, start=1):
        r["rank_iforest_filtrado"] = rank

    campos_csv = [
        "rank_iforest", "rank_iforest_filtrado", "rank_z", "rank_lof", "id", "data", "doc", "nome",
        "valor_reais", "bruto", "area", "sub", "elemento", "familia", "familia_grupo",
        "descricao", "iforest_score", "z_robusto", "lof_score",
        "log_valor", "forn_idade_dias", "forn_n_anteriores", "forn_n_similares",
        "forn_total_anterior_reais",
        "razao_valor_mediana_forn", "razao_valor_mediana_elem_area",
        "mes", "dia_semana", "top_features", "frase", "ja_alerta", "filtro_ruido",
    ]
    # CSVs pedidos pelo experimento = ranking filtrado (senão o top vira só CPFL/SABESP).
    # O ranking bruto permanece em meta.json / top30_bruto_revisao.json.
    top30 = filtrados[:30]
    top100 = filtrados[:100]
    top30_bruto = enriquecidos[:30]
    top100_bruto = enriquecidos[:100]
    for r in enriquecidos:
        r.setdefault("rank_iforest_filtrado", "")
    _escrever_csv(SAIDA / "top30.csv", top30, campos_csv)
    _escrever_csv(SAIDA / "top100.csv", top100, campos_csv)
    _escrever_csv(SAIDA / "top30_bruto.csv", top30_bruto, campos_csv)

    filtrados_z = [r for r in por_z if not r["filtro_ruido"]]
    filtrados_lof = [r for r in por_lof if not r["filtro_ruido"]]

    meta = {
        "resumos": resumos,
        "n_treino": len(treino),
        "n_teste": len(teste),
        "n_teste_apos_filtro_ruido": len(filtrados),
        "n_cnpj_cache": len(cnpj),
        "n_alertas_pagamento_id": len(alertados),
        "lof_n_treino": resultado["lof_n_treino"],
        "importancia_global": resultado["importancia_global"],
        "top30_em_alerta": sum(r["ja_alerta"] for r in top30),
        "top100_em_alerta": sum(r["ja_alerta"] for r in top100),
        "top30_bruto_em_alerta": sum(r["ja_alerta"] for r in top30_bruto),
        "top100_bruto_em_alerta": sum(r["ja_alerta"] for r in top100_bruto),
        "top30_ids_novos": [r["id"] for r in top30 if not r["ja_alerta"]],
        "top100_ids_novos": [r["id"] for r in top100 if not r["ja_alerta"]],
        "top30_bruto_ids_novos": [r["id"] for r in top30_bruto if not r["ja_alerta"]],
        "overlap_top30_z": len({r["id"] for r in top30} & {r["id"] for r in filtrados_z[:30]}),
        "overlap_top30_lof": len({r["id"] for r in top30} & {r["id"] for r in filtrados_lof[:30]}),
        "overlap_top30_bruto_z": len({r["id"] for r in top30_bruto} & {r["id"] for r in por_z[:30]}),
        "overlap_top30_bruto_lof": len({r["id"] for r in top30_bruto} & {r["id"] for r in por_lof[:30]}),
        "top30_bruto_com_filtro_ruido": sum(1 for r in top30_bruto if r["filtro_ruido"]),
        "n_marcados_ruido_2026": sum(1 for r in enriquecidos if r["filtro_ruido"]),
    }
    (SAIDA / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    # Snapshot leve do top30 para o relatório / revisão.
    snap = []
    for r in top30:
        snap.append({
            "rank": r["rank_iforest_filtrado"],
            "rank_bruto": r["rank_iforest"],
            "id": r["id"],
            "data": r["data"],
            "nome": r["nome"],
            "doc": r["doc"],
            "valor_reais": r["valor_reais"],
            "area": r["area"],
            "elemento": r["elemento"],
            "familia": r["familia"],
            "descricao": (r["descricao"] or "")[:180],
            "iforest_score": r["iforest_score"],
            "z_robusto": r["z_robusto"],
            "lof_score": r["lof_score"],
            "rank_z": r["rank_z"],
            "rank_lof": r["rank_lof"],
            "top_features": r["top_features"],
            "frase": r["frase"],
            "ja_alerta": r["ja_alerta"],
            "filtro_ruido": r["filtro_ruido"],
            "razao_forn": r["razao_valor_mediana_forn"],
            "razao_grupo": r["razao_valor_mediana_elem_area"],
            "forn_n": r["forn_n_anteriores"],
            "forn_n_similares": r.get("forn_n_similares"),
        })
    (SAIDA / "top30_revisao.json").write_text(
        json.dumps(snap, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    snap_bruto = []
    for r in top30_bruto:
        snap_bruto.append({
            "rank": r["rank_iforest"],
            "id": r["id"],
            "nome": r["nome"],
            "valor_reais": r["valor_reais"],
            "filtro_ruido": r["filtro_ruido"],
            "ja_alerta": r["ja_alerta"],
            "descricao": (r["descricao"] or "")[:120],
        })
    (SAIDA / "top30_bruto_revisao.json").write_text(
        json.dumps(snap_bruto, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Gravado {SAIDA / 'top30.csv'} e top100.csv (ranking filtrado)", flush=True)
    print(
        f"Top30 filtrado já em alerta: {meta['top30_em_alerta']}/30; "
        f"top100: {meta['top100_em_alerta']}/100; "
        f"bruto com ruído: {meta['top30_bruto_com_filtro_ruido']}/30; "
        f"overlap Z: {meta['overlap_top30_z']}; LOF: {meta['overlap_top30_lof']}",
        flush=True,
    )
    return meta


if __name__ == "__main__":
    main()
