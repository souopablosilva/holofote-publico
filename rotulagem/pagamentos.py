"""Lê fatos de pagamento em data/ (sem score/holofote)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pipeline.regras import BUCKETS, FAMILIAS, SCHEMA_PAG
from pipeline.schema_site import validar_pag
from rotulagem.config import raiz_repo
MESES = [
    "", "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]
FAMILIA_ROTULO = {
    "pregao_eletronico": "Pregão",
    "pregao_presencial": "Pregão",
    "concorrencia": "Concorrência",
    "dispensa": "Dispensa",
    "inexigibilidade": "Inexigibilidade",
    "nao_se_aplica": "Não se aplica",
    "nao_informada": "Não informada",
}


def fmt_reais(centavos: int) -> str:
    v = centavos / 100
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$\u00a0{s}"


def fmt_data(aaaammdd: int) -> str:
    s = str(aaaammdd)
    y, m, d = int(s[:4]), int(s[4:6]), int(s[6:8])
    return f"{d} de {MESES[m]} de {y}"


def fmt_cnpj(doc: str) -> str:
    d = "".join(c for c in str(doc) if c.isdigit()).zfill(14)
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def caminho_pag(exercicio: int, raiz: Path | None = None) -> Path:
    raiz = raiz or raiz_repo()
    anual = raiz / "data" / "anos" / str(exercicio) / "pag.json"
    if anual.is_file():
        return anual
    return raiz / "data" / "pag.json"


@lru_cache(maxsize=8)
def _pack(caminho: str) -> dict:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def carregar_pack(exercicio: int, raiz: Path | None = None) -> dict:
    caminho = caminho_pag(exercicio, raiz)
    doc = _pack(str(caminho))
    validar_pag(doc, str(caminho))
    if doc.get("schemaVersion") != SCHEMA_PAG:
        raise ValueError(f"{caminho}: schemaVersion inválido")
    return doc


def decodificar_todos(exercicio: int, raiz: Path | None = None) -> list[dict]:
    pag = carregar_pack(exercicio, raiz)
    fields, dicts = pag["fields"], pag["dicts"]
    pos = {n: i for i, n in enumerate(fields)}
    saida = []
    for row in pag["rows"]:
        fam_i = row[pos["fam"]]
        if not isinstance(fam_i, int) or not (0 <= fam_i < len(FAMILIAS)):
            raise ValueError(f"família inválida no pagamento {row[pos['id']]}")
        familia = FAMILIAS[fam_i]
        area_i = row[pos["areaSlug"]]
        bruto = int(row[pos["bruto"]])
        item = {
            "id": str(row[pos["id"]]),
            "data": int(row[pos["data"]]),
            "descricao": dicts["desc"][row[pos["desc"]]],
            "area": dicts["area"][area_i],
            "area_slug": dicts["areaSlug"][area_i],
            "nome": dicts["fav"][row[pos["fav"]]],
            "doc": dicts["docId"][row[pos["docId"]]],
            "bruto": bruto,
            "modalidade": dicts["mod"][row[pos["mod"]]],
            "familia": familia,
            "bucket": BUCKETS[row[pos["bucket"]]],
        }
        saida.append(item)
    return saida


def por_id(exercicio: int, pagamento_id: str | int, raiz: Path | None = None) -> dict | None:
    pid = str(pagamento_id)
    for p in decodificar_todos(exercicio, raiz):
        if p["id"] == pid:
            return enriquecer(p)
    return None


def enriquecer(p: dict) -> dict:
    out = dict(p)
    out["valor_fmt"] = fmt_reais(int(p["bruto"]))
    out["data_fmt"] = fmt_data(int(p["data"]))
    out["cnpj_fmt"] = fmt_cnpj(p["doc"])
    fam = p.get("familia") or ""
    # Prefer short family label over long portal modality string.
    out["como_contratado"] = FAMILIA_ROTULO.get(fam) or (p.get("modalidade") or "").split("Nro")[0].strip() or fam
    titulo = (p.get("descricao") or "").strip()
    if titulo.endswith("."):
        titulo = titulo[:-1]
    # Title-case leve só na primeira letra.
    out["titulo"] = titulo[:1].upper() + titulo[1:] if titulo else "Gasto"
    return out


def titulo_curto(descricao: str, n: int = 72) -> str:
    t = (descricao or "").strip()
    if len(t) <= n:
        return t
    return t[: n - 1].rstrip() + "…"
