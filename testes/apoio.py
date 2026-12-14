"""Peças compartilhadas pelos testes. Não é um teste."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def pagamento(**troca):
    base = {
        "id": 1,
        "data": 20260316,
        "bruto": 1000000,
        "descontos": 0,
        "liquido": 1000000,
        "doc": "11222333000181",
        "nome": "OFICINA EXEMPLO LTDA",
        "descricao": "Material de expediente para a secretaria",
        "descricao_busca": "Material de expediente para a secretaria",
        "area": "Administração",
        "area_slug": "administracao",
        "bucket": "fornecedor",
        "tipo": "orcamentaria",
        "familia": "pregao_eletronico",
        "modalidade": "Pregão",
        "processo": "100/2026",
        "natureza": "33903000",
        "sub": "Administração Geral",
        "orgao": "Prefeitura",
        "programa": "",
        "acao": "",
        "fonte": "",
        "empenho": 1,
        "exercicio": 2026,
        "banco": "",
        "ambiguo": False,
    }
    base.update(troca)
    if "descricao" in troca and "descricao_busca" not in troca:
        base["descricao_busca"] = troca["descricao"]
    return base


def copia(p, **troca):
    novo = dict(p)
    novo.update(troca)
    if "descricao" in troca and "descricao_busca" not in troca:
        novo["descricao_busca"] = troca["descricao"]
    return novo


def ids(alertas, regra):
    return [a["regra"] for a in alertas if a["regra"] == regra]


def linguagem(alerta):
    texto = (alerta.get("porque") or "") + (alerta.get("titulo") or "")
    return "fraude" not in texto.lower() and "Merece explicação" in (alerta.get("porque") or "")


def ler(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))
