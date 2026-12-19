"""Regras compartilhadas entre o pipeline, o site e a rotulagem."""
import json
from pathlib import Path

_CAMINHO = Path(__file__).resolve().parent / "regras.json"
REGRAS = json.loads(_CAMINHO.read_text(encoding="utf-8"))

SCHEMA_PAG = int(REGRAS["schemaVersionPag"])
BUCKETS = list(REGRAS["buckets"])
FAMILIAS = list(REGRAS["familias"])
PADRAO_IA = dict(REGRAS["ia"])
PADRAO_ROTULAGEM = dict(REGRAS["rotulagem"])
PADRAO_TITULOS_IA = dict(REGRAS["titulosIa"])
ROTULOS_PADRAO = dict(REGRAS["rotulosPadrao"])
TIPO_GASTO = dict(REGRAS["tipoGasto"])


def rotulos_municipio(cfg):
    """Rótulos de bloco. Sem config, cai no texto genérico."""
    cfg = cfg or {}
    bloco = dict(ROTULOS_PADRAO)
    extra = cfg.get("rotulos") or {}
    bloco.update({k: v for k, v in extra.items() if v})
    prev = cfg.get("previdencia") or {}
    if prev.get("rotulo"):
        bloco["previdencia"] = prev["rotulo"]
    if prev.get("rotulo_arvore"):
        bloco["previdenciaArvore"] = prev["rotulo_arvore"]
    elif prev.get("sigla"):
        bloco["previdencia"] = f"Previdência ({prev['sigla']})"
        bloco["previdenciaArvore"] = f"Previdência dos servidores ({prev['sigla']})"
    return bloco
