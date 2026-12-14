"""Descobre adaptadores pelo arquivo. Não há lista no meio do pipeline.

Um módulo em pipeline/adaptadores/ vira fonte quando define TIPO (str) e
pagamentos(cfg, raiz). Arquivos cujo nome começa com _ são modelo, não fonte.
"""
import importlib
from pathlib import Path


def descobrir():
    pasta = Path(__file__).resolve().parent
    achados = {}
    for arq in sorted(pasta.glob("*.py")):
        if arq.name.startswith("_") or arq.name == "__init__.py":
            continue
        mod = importlib.import_module(f"pipeline.adaptadores.{arq.stem}")
        tipo = getattr(mod, "TIPO", None)
        fn = getattr(mod, "pagamentos", None)
        if isinstance(tipo, str) and tipo and callable(fn):
            achados[tipo] = fn
    return achados
