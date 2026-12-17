"""Gera e lê o ranking limpo do modelo para montar a fila."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from rotulagem.config import raiz_repo


def caminho_ranking(municipio_id: str, exercicio: int, raiz: Path | None = None) -> Path:
    raiz = raiz or raiz_repo()
    return raiz / "data" / "rotulagem" / municipio_id / f"ranking_{exercicio}.json"


def carregar_ranking(municipio_id: str, exercicio: int, raiz: Path | None = None) -> dict | None:
    caminho = caminho_ranking(municipio_id, exercicio, raiz)
    if not caminho.is_file():
        return None
    return json.loads(caminho.read_text(encoding="utf-8"))


def gerar_ranking(
    municipio_id: str,
    exercicio: int,
    *,
    anos_treino: list[int] | None = None,
    raiz: Path | None = None,
) -> dict:
    """Roda Isolation Forest com limpezas e grava ranking_*.json (sem vazar score na UI)."""
    raiz = raiz or raiz_repo()
    if str(raiz) not in sys.path:
        sys.path.insert(0, str(raiz))

    from experimentos.anomalia.carregar import carregar_anos, carregar_cnpj_cache, so_fornecedor
    from experimentos.anomalia.features import montar_features, preparar_matriz
    from experimentos.anomalia.limpeza import (
        agrupar_recorrentes,
        elegivel_treino,
        marcar_ruido,
        peso_medicamento_pregao,
    )
    from experimentos.anomalia.modelo import treinar_e_pontuar

    anos_treino = anos_treino or list(range(exercicio - 5, exercicio))
    anos = [*anos_treino, exercicio]
    todos = so_fornecedor(carregar_anos(anos, raiz))
    elegiveis = [p for p in todos if elegivel_treino(p)]
    cnpj = carregar_cnpj_cache(raiz)
    feats = montar_features(elegiveis, cnpj)
    treino = [f for f in feats if f["ano"] < exercicio]
    teste = [f for f in feats if f["ano"] == exercicio]
    if not treino or not teste:
        raise RuntimeError(
            f"Sem dados para treinar/pontuar (treino={len(treino)}, teste={len(teste)})."
        )

    Xtr, nomes, mapas = preparar_matriz(treino, ajustar_freq=True)
    Xte, _, _ = preparar_matriz(
        teste,
        freq_area=mapas["area"],
        freq_sub=mapas["sub"],
        freq_elemento=mapas["elemento"],
        ajustar_freq=False,
    )
    resultado = treinar_e_pontuar(np.asarray(Xtr, float), np.asarray(Xte, float), nomes)

    linhas = []
    for i, feat in enumerate(teste):
        bruto = float(resultado["iforest_score"][i])
        peso = peso_medicamento_pregao(feat)
        ruido = marcar_ruido(feat)
        linhas.append({
            "pagamento_id": str(feat["id"]),
            "iforest_score": bruto,
            "score_ajuste": bruto * peso,
            "peso_med_pregao": peso,
            "filtro_ruido": ruido or "",
            "doc": feat.get("doc"),
            "descricao": feat.get("descricao"),
            "bruto": feat.get("bruto"),
            "nome": feat.get("nome"),
        })

    candidatos = [r for r in linhas if not r["filtro_ruido"]]
    candidatos.sort(key=lambda r: -r["score_ajuste"])
    limpos = agrupar_recorrentes(candidatos)
    limpos.sort(key=lambda r: -r["score_ajuste"])

    ranking = []
    for i, r in enumerate(limpos, start=1):
        ranking.append({
            "pagamento_id": r["pagamento_id"],
            "rank": i,
            "score": r["score_ajuste"],  # só no artefato interno
            "tags": (
                (["medicamento_pregao"] if r["peso_med_pregao"] < 1 else [])
            ),
        })

    artefato = {
        "municipio_id": municipio_id,
        "exercicio": exercicio,
        "n_treino": len(treino),
        "n_teste": len(teste),
        "n_ranking": len(ranking),
        "limpezas": [
            "utilidade_fora_do_treino",
            "agrupar_recorrentes",
            "peso_medicamento_pregao",
            "filtro_ruido_pos",
        ],
        "itens": ranking,
        # Universo elegível do exercício (para amostra aleatória), sem score.
        "universo_ids": [str(f["id"]) for f in teste if not marcar_ruido(f)],
    }
    destino = caminho_ranking(municipio_id, exercicio, raiz)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(artefato, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return artefato
