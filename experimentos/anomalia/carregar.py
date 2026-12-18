"""Carrega pagamentos publicados em data/anos/<ano>/pag.json (nível de pagamento)."""
from __future__ import annotations

import json
from pathlib import Path

BUCKETS = ["fornecedor", "folha", "iprev", "extra"]
FAMILIAS = [
    "pregao_eletronico",
    "pregao_presencial",
    "concorrencia",
    "dispensa",
    "inexigibilidade",
    "nao_se_aplica",
    "nao_informada",
]

# Famílias de licitação (disputa) vs contratação direta.
FAMILIA_GRUPO = {
    "pregao_eletronico": "licitacao",
    "pregao_presencial": "licitacao",
    "concorrencia": "licitacao",
    "dispensa": "dispensa",
    "inexigibilidade": "inexigibilidade",
    "nao_se_aplica": "outro",
    "nao_informada": "outro",
}


def raiz_repo(partida: Path | None = None) -> Path:
    aqui = (partida or Path(__file__)).resolve()
    for p in [aqui, *aqui.parents]:
        if (p / "data" / "anos").is_dir() and (p / "pipeline").is_dir():
            return p
    raise FileNotFoundError("Não achei a raiz do repositório (data/anos + pipeline).")


def _decodificar(pag: dict) -> list[dict]:
    fields = pag["fields"]
    dicts = pag["dicts"]
    pos = {nome: i for i, nome in enumerate(fields)}
    saida = []
    for row in pag["rows"]:
        bucket = BUCKETS[row[pos["bucket"]]]
        fam_i = row[pos["fam"]]
        familia = FAMILIAS[fam_i] if 0 <= fam_i < len(FAMILIAS) else "nao_informada"
        area_i = row[pos["areaSlug"]]
        item = {
            "id": int(row[pos["id"]]),
            "data": int(row[pos["data"]]),
            "bruto": int(row[pos["bruto"]]),
            "descontos": int(row[pos["descontos"]]),
            "liquido": int(row[pos["liquido"]]),
            "descricao": dicts["desc"][row[pos["desc"]]],
            "area_slug": dicts["areaSlug"][area_i],
            "area": dicts["area"][area_i],
            "sub": dicts["sub"][row[pos["sub"]]],
            "nome": dicts["fav"][row[pos["fav"]]],
            "doc": dicts["docId"][row[pos["docId"]]],
            "orgao": dicts["org"][row[pos["org"]]],
            "modalidade": dicts["mod"][row[pos["mod"]]],
            "familia": familia,
            "familia_grupo": FAMILIA_GRUPO.get(familia, "outro"),
            "processo": dicts["proc"][row[pos["proc"]]],
            "bucket": bucket,
            "programa": dicts["prog"][row[pos["prog"]]],
            "acao": dicts["acao"][row[pos["acao"]]],
            "natureza": dicts["nat"][row[pos["nat"]]],
            "fonte": dicts["fonte"][row[pos["fonte"]]],
            "empenho": int(row[pos["empenho"]]),
        }
        # Elemento ≈ código na natureza orçamentária (ex.: 3.3.90.39.00 — ...).
        nat = item["natureza"] or ""
        item["elemento"] = nat.split("—", 1)[0].strip() if "—" in nat else nat
        saida.append(item)
    return saida


def carregar_ano(ano: int, raiz: Path | None = None) -> list[dict]:
    raiz = raiz or raiz_repo()
    caminho = raiz / "data" / "anos" / str(ano) / "pag.json"
    pag = json.loads(caminho.read_text(encoding="utf-8"))
    return _decodificar(pag)


def carregar_anos(anos: list[int], raiz: Path | None = None) -> list[dict]:
    raiz = raiz or raiz_repo()
    todos = []
    for ano in anos:
        for p in carregar_ano(ano, raiz):
            p["ano"] = ano
            todos.append(p)
    return todos


def so_fornecedor(pagamentos: list[dict], bruto_positivo: bool = True) -> list[dict]:
    """Exclui folha, previdência (iprev) e extraorçamentário."""
    saida = []
    for p in pagamentos:
        if p.get("bucket") != "fornecedor":
            continue
        if bruto_positivo and p.get("bruto", 0) <= 0:
            continue
        saida.append(p)
    return saida


def resumo_anos(anos: list[int], raiz: Path | None = None) -> list[dict]:
    """Contagens por ano (todos os buckets e só fornecedor com bruto > 0)."""
    raiz = raiz or raiz_repo()
    linhas = []
    for ano in anos:
        pags = carregar_ano(ano, raiz)
        datas = [p["data"] for p in pags]
        por_bucket: dict[str, int] = {}
        for p in pags:
            por_bucket[p["bucket"]] = por_bucket.get(p["bucket"], 0) + 1
        forn = so_fornecedor(pags)
        linhas.append({
            "ano": ano,
            "total": len(pags),
            "por_bucket": por_bucket,
            "fornecedor_bruto_positivo": len(forn),
            "data_min": min(datas) if datas else None,
            "data_max": max(datas) if datas else None,
            "folha_ausente": por_bucket.get("folha", 0) == 0,
            "calendario_completo": False,
        })
        if datas:
            dmin, dmax = min(datas), max(datas)
            # Completo = começa em janeiro (até dia 5) e termina em ≥ 28/dez.
            linhas[-1]["calendario_completo"] = (dmin % 10000 <= 105) and (dmax % 10000 >= 1228)
    return linhas


def carregar_cnpj_cache(raiz: Path | None = None) -> dict[str, dict]:
    """Lê cache/cnpj/*.json se existir. Sem rede."""
    raiz = raiz or raiz_repo()
    pasta = raiz / "cache" / "cnpj"
    if not pasta.is_dir():
        return {}
    mapa = {}
    for arq in pasta.glob("*.json"):
        try:
            info = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(info, dict) and not info.get("erro"):
            mapa[arq.stem] = info
    return mapa


def ids_alertas(raiz: Path | None = None) -> set[int]:
    """Pagamentos já listados em data/alertas.json (via pagamento_id)."""
    raiz = raiz or raiz_repo()
    caminho = raiz / "data" / "alertas.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    ids = set()
    for item in dados.get("itens") or []:
        pid = item.get("pagamento_id")
        if pid is not None:
            ids.add(int(pid))
    return ids
