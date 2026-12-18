"""Isolation Forest + baseline (z-score robusto). Requer scikit-learn/numpy."""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import RobustScaler


def _mad(x: np.ndarray, axis: int = 0) -> np.ndarray:
    med = np.median(x, axis=axis)
    return np.median(np.abs(x - med), axis=axis)


def treinar_e_pontuar(
    X_treino: np.ndarray,
    X_teste: np.ndarray,
    nomes: list[str],
    random_state: int = 42,
    lof_max_treino: int = 25000,
) -> dict[str, Any]:
    """Treina no passado e pontua o ano-alvo.

    Scores maiores = mais anômalo.
    - iforest_score: -decision_function (sklearn: negativo = outlier)
    - z_robusto: média dos |z| robustos por feature (MAD)
    - lof_score: -score_samples do LOF (novelty), treino eventualmente subamostrado
    """
    scaler = RobustScaler()
    Xtr = scaler.fit_transform(X_treino)
    Xte = scaler.transform(X_teste)

    iforest = IsolationForest(
        n_estimators=200,
        contamination="auto",
        random_state=random_state,
        n_jobs=-1,
    )
    iforest.fit(Xtr)
    if_score = -iforest.decision_function(Xte)

    # Z-score robusto por feature no espaço escalado do treino.
    med = np.median(Xtr, axis=0)
    mad = _mad(Xtr, axis=0)
    mad = np.where(mad < 1e-9, 1.0, mad)
    z = (Xte - med) / (1.4826 * mad)
    z_abs = np.abs(z)
    z_score = z_abs.mean(axis=1)

    # LOF com novelty: subamostra o treino se for grande demais.
    n_tr = Xtr.shape[0]
    if n_tr > lof_max_treino:
        rng = np.random.default_rng(random_state)
        idx = rng.choice(n_tr, size=lof_max_treino, replace=False)
        Xtr_lof = Xtr[idx]
    else:
        Xtr_lof = Xtr
    lof = LocalOutlierFactor(
        n_neighbors=min(35, max(5, Xtr_lof.shape[0] // 50)),
        novelty=True,
        n_jobs=-1,
    )
    lof.fit(Xtr_lof)
    lof_score = -lof.score_samples(Xte)

    # Importância global aproximada do IF (média da redução de impureza nas árvores).
    # IsolationForest no sklearn recente expõe feature_importances_ em algumas versões;
    # fallback: variância do |z| no teste.
    if hasattr(iforest, "feature_importances_"):
        imp_global = {n: float(v) for n, v in zip(nomes, iforest.feature_importances_)}
    else:
        imp_global = {n: float(v) for n, v in zip(nomes, z_abs.mean(axis=0))}

    return {
        "iforest_score": if_score,
        "z_robusto": z_score,
        "lof_score": lof_score,
        "z_por_feature": z,
        "nomes": nomes,
        "importancia_global": imp_global,
        "scaler": scaler,
        "iforest": iforest,
        "lof_n_treino": int(Xtr_lof.shape[0]),
    }


def top_features_linha(
    z_linha: np.ndarray,
    nomes: list[str],
    k: int = 5,
) -> list[tuple[str, float]]:
    """Features com maior |z| robusto nesta linha."""
    ordem = np.argsort(-np.abs(z_linha))
    saida = []
    for i in ordem[:k]:
        saida.append((nomes[i], float(z_linha[i])))
    return saida


def frase_neutra(feat: dict[str, Any], top_feats: list[tuple[str, float]]) -> str:
    """Uma frase em pt-BR: 'merece explicação', nunca 'fraude'."""
    valor = feat.get("valor_reais") or 0.0
    nome = (feat.get("nome") or "Este fornecedor").strip()
    if len(nome) > 48:
        nome = nome[:45] + "…"
    grupo = feat.get("familia_grupo") or "outro"
    rotulo_mod = {
        "dispensa": "por dispensa",
        "inexigibilidade": "por inexigibilidade",
        "licitacao": "em licitação",
        "outro": "sem modalidade clara de disputa",
    }.get(grupo, "")

    destaques = []
    for chave, z in top_feats[:3]:
        if abs(z) < 1.5:
            continue
        if chave == "log_valor":
            destaques.append("valor fora do padrão histórico")
        elif chave in ("razao_valor_mediana_forn", "log_razao_valor_mediana_forn"):
            destaques.append("valor alto frente à mediana do mesmo fornecedor")
        elif chave in ("razao_valor_mediana_elem_area", "log_razao_valor_mediana_elem_area"):
            destaques.append("valor alto frente à mediana do mesmo elemento e área")
        elif chave == "forn_n_anteriores":
            destaques.append("histórico longo ou atípico do fornecedor nesta base")
        elif chave == "forn_idade_dias":
            destaques.append("idade do fornecedor na base fora do padrão")
        elif chave.startswith("fam_"):
            destaques.append(f"perfil de modalidade ({grupo})")
        elif chave.startswith("freq_"):
            destaques.append("combinação pouco frequente de classificação")
        elif chave == "dia_semana":
            destaques.append("dia da semana atípico para o padrão treinado")
        elif chave == "mes":
            destaques.append("mês atípico frente ao histórico")

    if not destaques:
        destaques.append("combinação de valor, classificação e histórico do fornecedor")

    trecho = "; ".join(destaques[:2])
    inteiro = int(round(valor * 100))
    reais, cents = divmod(abs(inteiro), 100)
    s_reais = f"{reais:,}".replace(",", ".")
    s_valor = f"{s_reais},{cents:02d}"
    return (
        f"Merece explicação: pagamento de R$ {s_valor} a {nome} {rotulo_mod} "
        f"({trecho})."
    ).strip()
