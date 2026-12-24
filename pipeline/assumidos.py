"""Gastos assumidos (Fase 1): classifica os pagamentos já publicados em faixas.

Lê só o que o pipeline já grava em data/ (pag.json e base.json), do exercício e
de cada ano em data/anos/. As regras das faixas ficam em pipeline/regras.json
(bloco "assumidos"); padrões que dependem do município ficam em
municipios/<id>.json (bloco "assumidos"). Nada aqui depende de cache da fonte.

Uso avulso, a partir dos dados publicados:
  python3 -m pipeline.assumidos [municipios/<id>.json]
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

from .regras import BUCKETS, REGRAS

RAIZ = Path(__file__).resolve().parents[1]
EXTRA = BUCKETS.index("extra")
_CODIGO = re.compile(r"^(\d(?:\.\d{1,2}){1,4}|\d{6,8})\b")


class AssumidosErro(Exception):
    pass


def regras_assumidos(cfg=None):
    base = json.loads(json.dumps(REGRAS.get("assumidos") or {}))
    if not base:
        raise AssumidosErro('pipeline/regras.json não tem o bloco "assumidos"')
    local = (cfg or {}).get("assumidos") or {}
    duo = dict(base.get("duodecimo") or {})
    if (local.get("duodecimo") or {}).get("padroesDescricao"):
        duo["padroesDescricao"] = list(local["duodecimo"]["padroesDescricao"])
    base["duodecimo"] = duo
    if local.get("carimbadas"):
        base["carimbadas"] = list(local["carimbadas"])
    return base


def _sem_acento(texto):
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def codigo_natureza(texto):
    """Código da natureza com pontos (3.3.90.39). Aceita '339030' do CSV. Vazio se não houver."""
    t = str(texto or "").strip()
    m = _CODIGO.match(t)
    if not m:
        return ""
    bruto = m.group(1)
    if "." in bruto:
        partes = bruto.split(".")
    else:
        d = bruto.ljust(8, "0")
        partes = [d[0], d[1], d[2:4], d[4:6], d[6:8]]
    partes = partes + ["00"] * (5 - len(partes))
    return ".".join(p.zfill(2) if i >= 2 else p for i, p in enumerate(partes[:5]))


def nome_natureza(texto):
    t = str(texto or "").strip()
    if " — " in t:
        return t.split(" — ", 1)[1].strip()
    return t


def _bate(codigo, regra):
    if not codigo:
        return False
    curto = codigo[: len(codigo)]
    for c in regra.get("codigos") or []:
        alvo = codigo_natureza(c)
        n = len(c.split("."))
        if ".".join(curto.split(".")[:n]) == ".".join(alvo.split(".")[:n]) and alvo:
            return True
    for p in regra.get("prefixos") or []:
        alvo = p.split(".")
        if codigo.split(".")[: len(alvo)] == alvo:
            return True
    return False


def classificar(codigo, regras):
    """Devolve (faixa, grupo, opcional). Erro se o código não cabe em nenhuma faixa."""
    for faixa in regras["faixas"]:
        for grupo in faixa.get("grupos") or []:
            if _bate(codigo, grupo):
                return faixa["id"], grupo["id"], bool(grupo.get("opcional"))
    if not codigo:
        faixa = regras.get("semNatureza")
        if faixa:
            return faixa, "sem_natureza", False
        raise AssumidosErro("pagamento sem natureza da despesa e sem regra semNatureza")
    for faixa in regras["faixas"]:
        if faixa.get("resto") and codigo.split(".")[0] == faixa["resto"].split(".")[0]:
            return faixa["id"], "demais", False
    for faixa in regras["faixas"]:
        if _bate(codigo, faixa):
            return faixa["id"], "demais", False
    raise AssumidosErro(f"natureza {codigo} não cabe em nenhuma faixa de regras.assumidos")


def _colunas(pag):
    campos = pag["fields"]
    return {nome: campos.index(nome) for nome in campos}


def montar_assumidos(pag, base, ano, cfg=None):
    regras = regras_assumidos(cfg)
    ix = _colunas(pag)
    d = pag["dicts"]
    naturezas = {}
    extra_total = 0
    extra_n = 0
    duo_total = 0
    duo_n = 0
    estornos_n = 0
    estornos_valor = 0
    padroes = [_sem_acento(p) for p in (regras.get("duodecimo") or {}).get("padroesDescricao") or []]
    demais = {}
    carimbadas = {c["id"]: {"bruto": 0, "n": 0} for c in regras.get("carimbadas") or []}
    for linha in pag["rows"]:
        bruto = int(linha[ix["bruto"]])
        if linha[ix["bucket"]] == EXTRA:
            extra_total += bruto
            extra_n += 1
            desc = _sem_acento(d["desc"][linha[ix["desc"]]])
            if padroes and any(p in desc for p in padroes):
                duo_total += bruto
                duo_n += 1
            else:
                fav = d["fav"][linha[ix["fav"]]]
                item = demais.setdefault(fav, {"nome": fav, "bruto": 0, "n": 0})
                item["bruto"] += bruto
                item["n"] += 1
            continue
        if bruto < 0:
            estornos_n += 1
            estornos_valor += bruto
        nat = d["nat"][linha[ix["nat"]]]
        codigo = codigo_natureza(nat)
        faixa, grupo, opcional = classificar(codigo, regras)
        chave = codigo or "sem-natureza"
        item = naturezas.setdefault(chave, {
            "codigo": codigo,
            "nome": nome_natureza(nat) if codigo else "Sem natureza informada",
            "faixa": faixa,
            "grupo": grupo,
            "opcional": opcional,
            "bruto": 0,
            "n": 0,
        })
        item["bruto"] += bruto
        item["n"] += 1
        area = d["areaSlug"][linha[ix["areaSlug"]]] if "areaSlug" in ix else ""
        fonte = _sem_acento(d["fonte"][linha[ix["fonte"]]]) if "fonte" in ix else ""
        fonte_nome = fonte.split(" — ", 1)[1].strip() if " — " in fonte else fonte
        for c in regras.get("carimbadas") or []:
            ok = False
            if c.get("tipo") == "area":
                ok = area == c.get("slug")
            elif c.get("tipo") == "fonte":
                ok = any(_sem_acento(x) in fonte_nome for x in c.get("contem") or []) or any(
                    fonte_nome.startswith(_sem_acento(x)) for x in c.get("comecaCom") or []
                )
            if ok:
                carimbadas[c["id"]]["bruto"] += bruto
                carimbadas[c["id"]]["n"] += 1

    orc = int(base["orc"]["bruto"])
    lista = sorted(naturezas.values(), key=lambda x: (-x["bruto"], x["codigo"]))
    soma = sum(x["bruto"] for x in lista)
    if soma != orc:
        raise AssumidosErro(f"{ano}: naturezas somam {soma} e o orçamento publicado é {orc}")

    faixas = []
    for faixa in regras["faixas"]:
        itens = [x for x in lista if x["faixa"] == faixa["id"]]
        grupos = []
        for grupo in faixa.get("grupos") or []:
            g = [x for x in itens if x["grupo"] == grupo["id"]]
            grupos.append({
                "id": grupo["id"],
                "rotulo": grupo["rotulo"],
                "opcional": bool(grupo.get("opcional")),
                "bruto": sum(x["bruto"] for x in g),
                "n": sum(x["n"] for x in g),
            })
        resto = [x for x in itens if x["grupo"] in ("demais", "sem_natureza")]
        if resto:
            grupos.append({
                "id": "demais",
                "rotulo": "Demais " + faixa["rotulo"].lower(),
                "opcional": False,
                "bruto": sum(x["bruto"] for x in resto),
                "n": sum(x["n"] for x in resto),
            })
        faixas.append({
            "id": faixa["id"],
            "rotulo": faixa["rotulo"],
            "bruto": sum(x["bruto"] for x in itens),
            "n": sum(x["n"] for x in itens),
            "grupos": grupos,
        })
    if sum(f["bruto"] for f in faixas) != orc:
        raise AssumidosErro(f"{ano}: faixas não fecham com o orçamento")

    ordenados = sorted(demais.values(), key=lambda x: (-x["bruto"], x["nome"]))
    topo = ordenados[:6]
    resto_itens = ordenados[6:]
    if resto_itens:
        topo = topo + [{
            "nome": "",
            "outros": len(resto_itens),
            "bruto": sum(x["bruto"] for x in resto_itens),
            "n": sum(x["n"] for x in resto_itens),
        }]
    periodo = base.get("periodo") or {}
    return {
        "schemaVersion": int(regras.get("schemaVersion") or 1),
        "ano": int(ano),
        "periodo": {"inicio": periodo.get("inicio"), "fim": periodo.get("fim"), "rotulo": periodo.get("rotulo")},
        "orc": {"bruto": orc, "n": int(base["orc"].get("n") or 0)},
        "faixas": faixas,
        "naturezas": lista,
        "estornos": {"n": estornos_n, "bruto": estornos_valor},
        "foraDoOrcamento": {
            "bruto": extra_total,
            "n": extra_n,
            "duodecimo": {"bruto": duo_total, "n": duo_n},
            "demais": topo,
        },
        "carimbadas": [
            {"id": c["id"], "rotulo": c["rotulo"], "tipo": c.get("tipo"), **carimbadas[c["id"]]}
            for c in regras.get("carimbadas") or []
            if carimbadas[c["id"]]["n"] > 0
        ],
    }


def _ler(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def _gravar(caminho, doc):
    Path(caminho).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def gerar_assumidos(dados, cfg=None):
    """Gera assumidos.json do exercício e de cada ano publicado em dados/anos/."""
    dados = Path(dados)
    cfg = cfg or {}
    exercicio = int(cfg.get("exercicio") or _ler(dados / "municipio.json")["exercicio"])
    saidas = []
    doc = montar_assumidos(_ler(dados / "pag.json"), _ler(dados / "base.json"), exercicio, cfg)
    _gravar(dados / "assumidos.json", doc)
    saidas.append(dados / "assumidos.json")
    anos = dados / "anos"
    if anos.is_dir():
        for pasta in sorted(p for p in anos.iterdir() if p.is_dir() and p.name.isdigit()):
            if not (pasta / "pag.json").is_file() or not (pasta / "base.json").is_file():
                continue
            doc_ano = montar_assumidos(_ler(pasta / "pag.json"), _ler(pasta / "base.json"), int(pasta.name), cfg)
            _gravar(pasta / "assumidos.json", doc_ano)
            saidas.append(pasta / "assumidos.json")
    return saidas


def validar_assumidos(doc, arquivo="assumidos.json", orc_bruto=None):
    if not isinstance(doc, dict):
        raise AssumidosErro(f"{arquivo}: precisa ser um objeto")
    versao = int((REGRAS.get("assumidos") or {}).get("schemaVersion") or 1)
    if doc.get("schemaVersion") != versao:
        raise AssumidosErro(f"{arquivo}: schemaVersion {doc.get('schemaVersion')!r} não é {versao}")
    for chave in ("ano", "orc", "faixas", "naturezas", "foraDoOrcamento", "carimbadas", "estornos"):
        if chave not in doc:
            raise AssumidosErro(f'{arquivo}: falta o campo obrigatório "{chave}"')
    orc = int(doc["orc"]["bruto"])
    if orc_bruto is not None and orc != int(orc_bruto):
        raise AssumidosErro(f"{arquivo}: orc.bruto {orc} não bate com base.json ({orc_bruto})")
    soma_faixas = sum(int(f["bruto"]) for f in doc["faixas"])
    soma_nat = sum(int(n["bruto"]) for n in doc["naturezas"])
    if soma_faixas != orc or soma_nat != orc:
        raise AssumidosErro(f"{arquivo}: faixas ({soma_faixas}) e naturezas ({soma_nat}) precisam somar o orçamento ({orc})")
    for f in doc["faixas"]:
        if sum(int(g["bruto"]) for g in f.get("grupos") or []) != int(f["bruto"]):
            raise AssumidosErro(f"{arquivo}: grupos da faixa {f['id']} não somam a faixa")
    fora = doc["foraDoOrcamento"]
    if int(fora["duodecimo"]["bruto"]) + sum(int(x["bruto"]) for x in fora["demais"]) != int(fora["bruto"]):
        raise AssumidosErro(f"{arquivo}: duodécimo e demais não somam o fora do orçamento")
    return True


def main(argv=None):
    from .saida import pasta_dados

    argv = list(sys.argv[1:] if argv is None else argv)
    cfg = None
    if argv:
        caminho = Path(argv[0])
        cfg = json.loads((caminho if caminho.is_absolute() else RAIZ / caminho).read_text(encoding="utf-8"))
    dados = pasta_dados(RAIZ, cfg)
    try:
        saidas = gerar_assumidos(dados, cfg)
    except AssumidosErro as exc:
        raise SystemExit(f"Gastos assumidos: {exc}")
    for s in saidas:
        print(f"  {s.relative_to(RAIZ)} {s.stat().st_size}")


if __name__ == "__main__":
    main()
