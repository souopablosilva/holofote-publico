"""Vários exercícios no mesmo município.

A lista vem da config (`exercicios`). O `exercicio` continua sendo o ano que
o site abre e que a atualização semanal rebusca. Nada aqui é de uma cidade.
"""
import calendar
import json
import os
from pathlib import Path

from .agregar import CORES, _cor, _dias, _rotulo_periodo
from .numeros import data_obj, digitos
from .regras import BUCKETS
from .saida import pasta_dados

# IDs de portal que não identificam um CPF/CNPJ real. 00000000251003 passa no
# dígito, mas no Paulínia agrupa Banco do Brasil sem ser o cadastro da empresa.
DOCS_SINTETICOS = frozenset({
    "00000000000100",
    "00000000000191",
    "00000000251003",
})

MESES_PRE_PADRAO = (7, 8, 9)


def so_exercicio():
    """A atualização semanal rebusca só o ano corrente. Os outros ficam no cache."""
    return os.environ.get("ONDEFOI_SO_EXERCICIO") == "1"


def anos_configurados(cfg):
    bruto = cfg.get("exercicios")
    if not bruto:
        return [int(cfg["exercicio"])]
    anos = sorted({int(a) for a in bruto})
    return anos or [int(cfg["exercicio"])]


def anos_para_buscar(cfg):
    if so_exercicio():
        return [int(cfg["exercicio"])]
    return anos_configurados(cfg)


def ano_pagamento(p, cfg):
    if p.get("ano"):
        return int(p["ano"])
    data = p.get("data") or 0
    if isinstance(data, int) and data >= 19000101:
        return int(str(data)[:4])
    return int(cfg["exercicio"])


def partir(pagamentos, cfg):
    grupos = {}
    for p in pagamentos:
        grupos.setdefault(ano_pagamento(p, cfg), []).append(p)
    return grupos


def _bloco_esperado(cfg, ano):
    esp = cfg.get("esperado") or {}
    anos = esp.get("anos") or {}
    bloco = anos.get(str(ano))
    if isinstance(bloco, dict):
        return bloco
    if int(ano) == int(cfg["exercicio"]):
        flat = {k: v for k, v in esp.items() if k != "anos" and not isinstance(v, (dict, list))}
        return flat or None
    return None


def fonte_do_ano(cfg, ano):
    bloco = _bloco_esperado(cfg, ano) or {}
    if bloco.get("fonte"):
        return str(bloco["fonte"])
    portal = ((cfg.get("portal") or {}).get("nome")) or "Portal da transparência"
    return f"{portal}, visão Despesas de Pagamentos, exercício {int(ano)}"


def totais_de(pagamentos):
    orc = sum(p["bruto"] for p in pagamentos if p["bucket"] != "extra")
    extra = sum(p["bruto"] for p in pagamentos if p["bucket"] == "extra")
    datas = [p["data"] for p in pagamentos if p["data"]]
    inicio = min(datas) if datas else 0
    fim = max(datas) if datas else 0
    areas = {}
    for p in pagamentos:
        if p["bucket"] == "extra":
            continue
        areas[p["area_slug"]] = areas.get(p["area_slug"], 0) + p["bruto"]
    return {
        "n": len(pagamentos),
        "orc": orc,
        "extra": extra,
        "inicio": inicio,
        "fim": fim,
        "areas": areas,
    }


def _parcial(fim, ano, exercicio):
    """Ano ainda aberto: o exercício corrente que não chegou ao último dia."""
    if not fim or int(ano) != int(exercicio):
        return False
    dia = data_obj(fim)
    ultimo = calendar.monthrange(dia.year, dia.month)[1]
    return dia.month < 12 or dia.day < ultimo


def ano_aberto(cfg, ano):
    """Ano ainda aberto: o `exercicio` da config, que a atualização semanal rebusca.

    Continua aberto mesmo depois de 31/12, até alguém fechar o ano na config
    (mover o bloco para `esperado.anos` e avançar `exercicio`). Os outros anos
    são fechados e conferem exato.
    """
    if cfg.get("exercicio") is None:
        return False
    return int(ano) == int(cfg["exercicio"])


# (campo no esperado, chave em totais_de, nome na frase, regra no ano aberto)
_CAMPOS = (
    ("pagamentos", "n", "pagamentos", ">="),
    ("orcamentario_centavos", "orc", "orçamentário", ">="),
    ("extraorcamentario_centavos", "extra", "extraorçamentário", ">="),
    ("inicio", "inicio", "início", "<="),
    ("fim", "fim", "fim", ">="),
    ("seguranca_centavos", "seguranca", "segurança pública", ">="),
)


def conferir(rotulo, nome, atual, esperado, regra="=="):
    """Frase quando o valor não confere, ou None. "==" exato; ">=" não pode cair; "<=" não pode subir."""
    if regra == ">=" and atual is not None and atual >= esperado:
        return None
    if regra == "<=" and atual is not None and 0 < atual <= esperado:
        return None
    if regra == "==" and atual == esperado:
        return None
    palavra = {"==": "esperado", ">=": "mínimo", "<=": "máximo"}[regra]
    return f"{rotulo} {nome}: {atual} ({palavra} {esperado})"


def erros_do_ano(pagamentos, cfg, ano):
    """Frases. Lista vazia: o ano bate com o esperado, ou o ano não tem esperado.

    Ano fechado confere exato. O ano aberto aceita crescer: contagem, valores e
    data final iguais ou maiores que o declarado; data inicial igual ou anterior.
    Rodar de novo com os mesmos dados passa.
    """
    esp = _bloco_esperado(cfg, ano)
    if not esp:
        return []
    tot = totais_de(pagamentos)
    tot["seguranca"] = tot["areas"].get("seguranca-publica")
    aberto = ano_aberto(cfg, ano)
    erros = []
    for campo, chave, nome, regra in _CAMPOS:
        if campo not in esp:
            continue
        erro = conferir(str(ano), nome, tot[chave], esp[campo], regra if aberto else "==")
        if erro:
            erros.append(erro)
    return erros


def validar_todos(por_ano, cfg):
    erros = []
    for ano in sorted(por_ano):
        erros.extend(erros_do_ano(por_ano[ano], cfg, ano))
    return erros


def _meses_orc(pagamentos):
    meses = [0] * 12
    for p in pagamentos:
        if p["bucket"] == "extra" or not p.get("data"):
            continue
        meses[int(str(p["data"])[4:6]) - 1] += p["bruto"]
    return meses


def _areas(pagamentos):
    acc = {}
    for p in pagamentos:
        if p["bucket"] == "extra":
            continue
        a = acc.setdefault(p["area_slug"], {"slug": p["area_slug"], "nome": p["area"], "bruto": 0})
        a["bruto"] += p["bruto"]
        a["nome"] = p["area"] or a["nome"]
    return sorted(acc.values(), key=lambda a: -a["bruto"])


def _fornecedores(pagamentos):
    acc = {}
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0 or not p.get("doc"):
            continue
        a = acc.setdefault(p["doc"], {"doc": p["doc"], "nome": p["nome"], "bruto": 0})
        a["bruto"] += p["bruto"]
        a["nome"] = p["nome"] or a["nome"]
    return sorted(acc.values(), key=lambda a: -a["bruto"])


def resumo_de(pagamentos, cfg, ano):
    tot = totais_de(pagamentos)
    rotulo = _rotulo_periodo(tot["inicio"], tot["fim"]) if tot["inicio"] and tot["fim"] else ""
    dias = _dias(tot["inicio"], tot["fim"]) if tot["inicio"] and tot["fim"] else 0
    return {
        "ano": int(ano),
        "n": tot["n"],
        "orc": tot["orc"],
        "extra": tot["extra"],
        "inicio": tot["inicio"],
        "fim": tot["fim"],
        "parcial": _parcial(tot["fim"], ano, cfg["exercicio"]),
        "rotulo": rotulo,
        "dias": dias,
        "fonte": fonte_do_ano(cfg, ano),
        "areas": _areas(pagamentos),
        "meses_orc": _meses_orc(pagamentos),
        "fornecedores": _fornecedores(pagamentos),
    }


def ler_resumos(raiz, pular=None, cfg=None):
    pasta = pasta_dados(raiz, cfg) / "anos"
    if not pasta.is_dir():
        return []
    saida = []
    for caminho in sorted(pasta.glob("*/resumo.json")):
        doc = json.loads(caminho.read_text(encoding="utf-8"))
        if pular is not None and int(doc.get("ano") or 0) == int(pular):
            continue
        saida.append(doc)
    return saida


def gravar_resumo(raiz, resumo, cfg=None):
    pasta = pasta_dados(raiz, cfg) / "anos" / str(resumo["ano"])
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / "resumo.json"
    caminho.write_text(json.dumps(resumo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return caminho


def emp_anos_de(resumos):
    """doc → anos com pagamento a fornecedor, mais recente primeiro."""
    acc = {}
    for res in resumos or []:
        ano = int(res.get("ano") or 0)
        if not ano:
            continue
        for f in res.get("fornecedores") or []:
            doc = str(f.get("doc") or "").strip()
            bruto = int(f.get("bruto") or 0)
            if not doc or bruto <= 0:
                continue
            acc.setdefault(doc, []).append({"ano": ano, "bruto": bruto})
    saida = {}
    for doc, itens in acc.items():
        por_ano = {}
        for it in itens:
            por_ano[it["ano"]] = it
        saida[doc] = sorted(por_ano.values(), key=lambda x: -x["ano"])
    return saida


def gravar_emp_anos(raiz, resumos=None, cfg=None):
    """Índice leve para o filtro de ano na página do fornecedor."""
    raiz = Path(raiz)
    if resumos is None:
        resumos = ler_resumos(raiz, cfg=cfg)
    doc = emp_anos_de(resumos)
    caminho = pasta_dados(raiz, cfg) / "emp_anos.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return caminho


def _cor_area(slug, i, cfg):
    return (cfg.get("cores_area") or {}).get(slug) or _cor(slug, i)


def _areas_do_grafico(resumos, cfg):
    if not resumos:
        return []
    ultimo = max(resumos, key=lambda r: r["ano"])
    g = cfg.get("grafico_areas") or {}
    max_n = int(g.get("max_nomeadas", 6))
    incluir = set(g.get("incluir") or [])
    nomes = {}
    for res in resumos:
        for area in res.get("areas") or []:
            nomes[area["slug"]] = area["nome"]
    vivas = [a for a in (ultimo.get("areas") or []) if a["bruto"] > 0]
    pins = [a["slug"] for a in vivas if a["slug"] in incluir]
    resto = [a["slug"] for a in vivas if a["slug"] not in incluir]
    if len(pins) >= max_n:
        escolhidos = pins
    else:
        escolhidos = pins + resto[: max_n - len(pins)]
    return escolhidos, nomes


def comparar_eleicao(resumo, eleicao):
    meses_pre = [int(m) for m in (eleicao.get("meses_pre") or MESES_PRE_PADRAO)]
    meses_pre = [m for m in meses_pre if 1 <= m <= 12]
    valores = list(resumo.get("meses_orc") or [0] * 12)
    if len(valores) < 12:
        valores = valores + [0] * (12 - len(valores))
    fim = int(resumo.get("fim") or 0)
    inicio = int(resumo.get("inicio") or 0)
    if inicio and fim:
        cobertos = set(range(int(str(inicio)[4:6]), int(str(fim)[4:6]) + 1))
    else:
        cobertos = {i + 1 for i, v in enumerate(valores) if v}
    pre_idx = [m - 1 for m in meses_pre if m in cobertos]
    resto_idx = [i for i in range(12) if (i + 1) in cobertos and (i + 1) not in meses_pre]
    pre = sum(valores[i] for i in pre_idx)
    resto = sum(valores[i] for i in resto_idx)
    n_pre = len(pre_idx)
    n_resto = len(resto_idx)
    media_pre = pre // n_pre if n_pre else 0
    media_resto = resto // n_resto if n_resto else 0
    vezes = (media_pre / media_resto) if media_resto else None
    return {
        "ano": int(eleicao["ano"]),
        "tipo": eleicao.get("tipo") or "",
        "rotulo": eleicao.get("rotulo") or f"Eleição {eleicao['ano']}",
        "meses_pre": meses_pre,
        "pre": {"bruto": pre, "meses": n_pre, "media": media_pre},
        "resto": {"bruto": resto, "meses": n_resto, "media": media_resto},
        "vezes": round(vezes, 2) if vezes is not None else None,
    }


def fornecedores_que_cresceram(resumos, cfg, limite=8):
    """Quem mais aumentou do ano anterior para o mais recente que temos."""
    if len(resumos) < 2:
        return []
    ordenados = sorted(resumos, key=lambda r: r["ano"])
    atual = ordenados[-1]
    anterior = next((r for r in ordenados if r["ano"] == atual["ano"] - 1), None)
    if anterior is None:
        return []
    antes = {f["doc"]: f for f in anterior.get("fornecedores") or []}
    linhas = []
    for f in atual.get("fornecedores") or []:
        prev = antes.get(f["doc"])
        if not prev or prev["bruto"] <= 0:
            continue
        delta = f["bruto"] - prev["bruto"]
        if delta <= 0:
            continue
        linhas.append({
            "doc": f["doc"],
            "nome": f["nome"],
            "ano": atual["ano"],
            "anterior": anterior["ano"],
            "bruto": f["bruto"],
            "antes": prev["bruto"],
            "delta": delta,
            "vezes": round(f["bruto"] / prev["bruto"], 2),
        })
    linhas.sort(key=lambda x: -x["delta"])
    return linhas[:limite]


def montar_serie(resumos, cfg):
    resumos = sorted(resumos, key=lambda r: int(r["ano"]))
    anos = [int(r["ano"]) for r in resumos]
    slugs, nomes = _areas_do_grafico(resumos, cfg)
    por_ano = {int(r["ano"]): {a["slug"]: a["bruto"] for a in r.get("areas") or []} for r in resumos}
    areas = []
    for i, slug in enumerate(slugs):
        areas.append({
            "slug": slug,
            "nome": nomes.get(slug) or slug,
            "cor": _cor_area(slug, i, cfg) if slug not in CORES else CORES[slug],
            "valores": [por_ano[ano].get(slug, 0) for ano in anos],
        })
    eleicoes = []
    marcados = {int(e["ano"]): e for e in (cfg.get("eleicoes") or [])}
    for res in resumos:
        ele = marcados.get(int(res["ano"]))
        if ele:
            eleicoes.append(comparar_eleicao(res, ele))
    totais = []
    for res in resumos:
        totais.append({
            "ano": int(res["ano"]),
            "n": res["n"],
            "orc": res["orc"],
            "extra": res["extra"],
            "inicio": res["inicio"],
            "fim": res["fim"],
            "parcial": bool(res.get("parcial")),
            "rotulo": res.get("rotulo") or "",
            "dias": res.get("dias") or 0,
            "fonte": res.get("fonte") or fonte_do_ano(cfg, res["ano"]),
        })
    return {
        "exercicio": int(cfg["exercicio"]),
        "anos": anos,
        "totais": totais,
        "areas": areas,
        "crescimento": fornecedores_que_cresceram(resumos, cfg),
        "eleicoes": eleicoes,
    }


def gravar_serie(raiz, serie, cfg=None):
    caminho = pasta_dados(raiz, cfg) / "serie.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(serie, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return caminho


def anotar_municipio(raiz, serie, cfg=None):
    path = pasta_dados(raiz, cfg) / "municipio.json"
    if not path.is_file():
        return
    mun = json.loads(path.read_text(encoding="utf-8"))
    mun["anos"] = [
        {
            "ano": t["ano"],
            "parcial": t["parcial"],
            "fonte": t["fonte"],
            "periodo": {
                "inicio": t["inicio"],
                "fim": t["fim"],
                "rotulo": t["rotulo"],
                "dias": t["dias"],
            },
        }
        for t in serie.get("totais") or []
    ]
    path.write_text(json.dumps(mun, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def publicar_serie(raiz, resumos, cfg):
    from .receitas import anexar

    serie = montar_serie(resumos, cfg)
    anexar(serie, cfg, raiz)
    gravar_serie(raiz, serie, cfg)
    anotar_municipio(raiz, serie, cfg)
    return serie


def _cpf_valido(d):
    if len(d) != 11 or d == d[0] * 11:
        return False

    def dv(base, peso):
        soma = sum(int(a) * b for a, b in zip(base, range(peso, 1, -1)))
        resto = (soma * 10) % 11
        return "0" if resto == 10 else str(resto)

    return d[9] == dv(d[:9], 10) and d[10] == dv(d[:10], 11)


def _cnpj_valido(d):
    if len(d) != 14 or d == d[0] * 14:
        return False

    def dv(base, pesos):
        soma = sum(int(a) * b for a, b in zip(base, pesos))
        resto = soma % 11
        return "0" if resto < 2 else str(11 - resto)

    p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    p2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return d[12] == dv(d[:12], p1) and d[13] == dv(d[:13], p2)


def documento_real(doc):
    """CPF/CNPJ com dígito certo. IDs sintéticos do portal ficam de fora."""
    d = digitos(doc)
    if not d or d in DOCS_SINTETICOS or d.startswith("000000000"):
        return False
    if len(d) == 11:
        return _cpf_valido(d)
    if len(d) == 14:
        return _cnpj_valido(d)
    return False


def _bucket_nome(p):
    b = p.get("bucket")
    if isinstance(b, int):
        if 0 <= b < len(BUCKETS):
            return BUCKETS[b]
        return ""
    return b or ""


def _data_iso(n):
    s = str(int(n))
    if len(s) != 8:
        return ""
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}"


def pagamento_conta_tempo(p):
    """Mesma porta de emp_anos: orçamentário, valor positivo, com documento."""
    if _bucket_nome(p) == "extra":
        return False
    if int(p.get("bruto") or 0) <= 0:
        return False
    if not p.get("data"):
        return False
    return bool(digitos(p.get("doc")))


def tempo_por_documento(pagamentos, serie_de, serie_ate):
    """doc → objeto tempo. Documento sintético ou inválido não entra."""
    acc = {}
    for p in pagamentos or []:
        if not pagamento_conta_tempo(p):
            continue
        doc = digitos(p.get("doc"))
        if not documento_real(doc):
            continue
        data = int(p["data"])
        item = acc.setdefault(doc, {"datas": [], "meses": set(), "anos": set()})
        item["datas"].append(data)
        item["meses"].add(str(data)[:6])
        item["anos"].add(int(str(data)[:4]))
    serie_de = int(serie_de)
    serie_ate = int(serie_ate)
    saida = {}
    for doc, item in acc.items():
        primeiro = min(item["datas"])
        ultimo = max(item["datas"])
        saida[doc] = {
            "primeiroPag": _data_iso(primeiro),
            "ultimoPag": _data_iso(ultimo),
            "mesesAtivos": len(item["meses"]),
            "anosAtivos": len(item["anos"]),
            "inicioSerie": int(str(primeiro)[:4]) == serie_de,
            "serieDe": serie_de,
            "serieAte": serie_ate,
        }
    return saida


def _pagamentos_do_pack(pack):
    fields = pack.get("fields") or []
    dicts = pack.get("dicts") or {}
    pos = {n: i for i, n in enumerate(fields)}
    docs = dicts.get("docId") or []
    saida = []
    for row in pack.get("rows") or []:
        doc_i = row[pos["docId"]]
        saida.append({
            "data": int(row[pos["data"]] or 0),
            "doc": docs[doc_i] if isinstance(doc_i, int) and 0 <= doc_i < len(docs) else "",
            "bruto": int(row[pos["bruto"]] or 0),
            "bucket": row[pos["bucket"]],
        })
    return saida


def anos_pag_publicados(raiz, cfg=None):
    pasta = pasta_dados(raiz, cfg) / "anos"
    if not pasta.is_dir():
        return []
    anos = []
    for caminho in pasta.glob("*/pag.json"):
        try:
            anos.append(int(caminho.parent.name))
        except ValueError:
            continue
    return sorted(anos)


def ler_pagamentos_serie(raiz, cfg=None):
    """Pagamentos de data/anos/*/pag.json. Sem pasta anual, cai no pag.json da raiz."""
    dados = pasta_dados(raiz, cfg)
    anos = anos_pag_publicados(raiz, cfg)
    caminhos = [dados / "anos" / str(ano) / "pag.json" for ano in anos]
    if not caminhos:
        raiz_pag = dados / "pag.json"
        if raiz_pag.is_file():
            caminhos = [raiz_pag]
    pagamentos = []
    for caminho in caminhos:
        pack = json.loads(caminho.read_text(encoding="utf-8"))
        pagamentos.extend(_pagamentos_do_pack(pack))
    return pagamentos, anos


def aplicar_tempo(empresas, mapa):
    """Grava tempo no item. Sem histórico válido, tira o campo."""
    for emp in empresas or []:
        doc = digitos(emp.get("id") or emp.get("doc"))
        tempo = mapa.get(doc)
        if tempo:
            emp["tempo"] = dict(tempo)
        else:
            emp.pop("tempo", None)
    return empresas


def _arquivos_emp(raiz, cfg=None):
    dados = pasta_dados(raiz, cfg)
    caminhos = []
    atual = dados / "emp.json"
    if atual.is_file():
        caminhos.append(atual)
    pasta = dados / "anos"
    if pasta.is_dir():
        caminhos.extend(sorted(pasta.glob("*/emp.json")))
    return caminhos


def gravar_tempo(raiz, cfg=None):
    """Anota tempo em data/emp.json e em cada data/anos/<ano>/emp.json."""
    raiz = Path(raiz)
    pagamentos, anos = ler_pagamentos_serie(raiz, cfg)
    if anos:
        serie_de, serie_ate = anos[0], anos[-1]
    elif pagamentos:
        datas = [int(p["data"]) for p in pagamentos if p.get("data")]
        serie_de = int(str(min(datas))[:4]) if datas else 0
        serie_ate = int(str(max(datas))[:4]) if datas else 0
    else:
        serie_de = serie_ate = 0
    mapa = tempo_por_documento(pagamentos, serie_de, serie_ate) if serie_de else {}
    gravados = []
    for caminho in _arquivos_emp(raiz, cfg):
        empresas = json.loads(caminho.read_text(encoding="utf-8"))
        aplicar_tempo(empresas, mapa)
        caminho.write_text(json.dumps(empresas, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        gravados.append(caminho)
    return mapa, gravados
