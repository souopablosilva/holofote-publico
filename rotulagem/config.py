"""Configuração do serviço a partir do município e variáveis de ambiente."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path


def raiz_repo() -> Path:
    env = os.environ.get("ROTULAGEM_RAIZ")
    if env:
        return Path(env).resolve()
    aqui = Path(__file__).resolve()
    for p in aqui.parents:
        if (p / "data").is_dir() and (p / "municipios").is_dir():
            return p
    raise FileNotFoundError("Não achei a raiz (data/ + municipios/).")


def municipio_id() -> str:
    return os.environ.get("MUNICIPIO_ID") or os.environ.get("ROTULAGEM_MUNICIPIO") or "paulinia"


@lru_cache(maxsize=4)
def carregar_municipio(mid: str | None = None) -> dict:
    mid = mid or municipio_id()
    caminho = raiz_repo() / "municipios" / f"{mid}.json"
    if not caminho.is_file():
        raise FileNotFoundError(f"Config do município ausente: {caminho}")
    return json.loads(caminho.read_text(encoding="utf-8"))


def rotulagem_cfg(cfg: dict | None = None) -> dict:
    from pipeline.regras import PADRAO_ROTULAGEM

    cfg = cfg or carregar_municipio()
    bloco = dict(cfg.get("rotulagem") or {})
    bloco.setdefault("habilitada", bool(PADRAO_ROTULAGEM.get("habilitada")))
    bloco.setdefault("fila_tamanho", 200)
    bloco.setdefault("fracao_amostra", 0.35)
    bloco.setdefault("exercicio", cfg.get("exercicio"))
    bloco.setdefault("top_n_metrica", 30)
    bloco.setdefault("min_rotulos_metrica", 20)
    return bloco


def secret_key() -> str:
    s = os.environ.get("ROTULAGEM_SECRET") or os.environ.get("SECRET_KEY")
    if not s:
        # Dev only — produção deve definir ROTULAGEM_SECRET.
        s = "dev-rotulagem-inseguro"
    return s


def db_path() -> Path:
    env = os.environ.get("ROTULAGEM_DB")
    if env:
        return Path(env)
    return Path(os.environ.get("ROTULAGEM_DATA", "/var/lib/rotulagem")) / "rotulagem.sqlite"


def base_url() -> str:
    return (os.environ.get("ROTULAGEM_BASE_URL") or "http://127.0.0.1:8090").rstrip("/")
