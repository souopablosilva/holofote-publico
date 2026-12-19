"""Pasta de publicação do município. O padrão continua a raiz do repositório."""
from pathlib import Path


def raiz_publicacao(raiz, cfg=None):
    raiz = Path(raiz)
    rel = str((cfg or {}).get("saida") or ".").strip() or "."
    caminho = Path(rel)
    return caminho if caminho.is_absolute() else (raiz / caminho)


def pasta_dados(raiz, cfg=None):
    return raiz_publicacao(raiz, cfg) / "data"
