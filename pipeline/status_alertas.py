"""Status editorial de cada alerta. O padrão, sem linha no arquivo, é em aberto.

O município versiona `municipios/<id>/status-alertas.json`. O site lê a cópia
gerada em `data/status-alertas.json`, com a legenda que a tela usa no filtro.
"""
import json
import re
from pathlib import Path

STATUS = (
    ("em_aberto", "Pedido em aberto"),
    ("prefeitura_explicou", "Prefeitura explicou"),
    ("confirmado", "Explicação insuficiente"),
    ("descartado", "Fora da lista"),
)
STATUS_IDS = {item[0] for item in STATUS}
ROTULOS = dict(STATUS)
_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NOTA_MAX = 280


def legenda():
    return [{"id": chave, "rotulo": rotulo} for chave, rotulo in STATUS]


def caminho_municipio(raiz, cfg):
    return Path(raiz) / "municipios" / cfg["id"] / "status-alertas.json"


def ler(caminho):
    """Devolve {id: {status, data, nota, fonte}}. Arquivo ausente é tudo em aberto."""
    path = Path(caminho)
    if not path.is_file():
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError(f"{path.name}: o arquivo precisa ser um objeto JSON")
    if doc.get("versao") != 1:
        raise ValueError(f"{path.name}: versao deve ser 1")
    bruto = doc.get("itens") or []
    if isinstance(bruto, dict):
        bruto = [{"id": chave, **valor} for chave, valor in bruto.items()]
    if not isinstance(bruto, list):
        raise ValueError(f"{path.name}: itens precisa ser uma lista")
    saida = {}
    for item in bruto:
        if not isinstance(item, dict):
            raise ValueError(f"{path.name}: cada item precisa ser um objeto")
        aid = str(item.get("id") or "").strip()
        if not aid:
            raise ValueError(f"{path.name}: item sem id")
        if aid in saida:
            raise ValueError(f"{path.name}: id repetido {aid}")
        status = item.get("status") or "em_aberto"
        if status not in STATUS_IDS:
            raise ValueError(f"{path.name}: status desconhecido em {aid}: {status}")
        data = str(item.get("data") or "").strip()
        nota = re.sub(r"\s+", " ", str(item.get("nota") or "")).strip()
        fonte = str(item.get("fonte") or "").strip()
        if data and not _DATA.match(data):
            raise ValueError(f"{path.name}: data de {aid} deve ser AAAA-MM-DD")
        if len(nota) > _NOTA_MAX:
            raise ValueError(f"{path.name}: nota de {aid} passa de {_NOTA_MAX} caracteres")
        if fonte and not fonte.startswith(("https://", "http://")):
            raise ValueError(f"{path.name}: fonte de {aid} precisa ser uma URL http(s)")
        if status != "em_aberto":
            if not data or not nota:
                raise ValueError(f"{path.name}: {aid} com status {status} precisa de data e nota")
        if status == "prefeitura_explicou" and not fonte:
            raise ValueError(f"{path.name}: {aid} precisa do link da fonte da explicação")
        saida[aid] = {"status": status, "data": data, "nota": nota, "fonte": fonte}
    return saida


def documento_site(ids, overrides):
    """JSON que a lista e o selo leem. Ids fora da lista publicada ficam só no arquivo-fonte."""
    itens = {}
    for aid in ids:
        info = overrides.get(aid) or {"status": "em_aberto", "data": "", "nota": "", "fonte": ""}
        curto = {"status": info["status"]}
        if info.get("data"):
            curto["data"] = info["data"]
        if info.get("nota"):
            curto["nota"] = info["nota"]
        if info.get("fonte"):
            curto["fonte"] = info["fonte"]
        itens[aid] = curto
    return {"versao": 1, "legenda": legenda(), "itens": itens}


def gravar_site(raiz, ids, overrides, cfg=None):
    from .saida import pasta_dados

    destino = pasta_dados(raiz, cfg) / "status-alertas.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc = documento_site(ids, overrides)
    destino.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return doc
