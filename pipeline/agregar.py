"""Do contrato normalizado para os JSON que o site estático lê."""
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .numeros import data_obj, digitos
from .regras import BUCKETS, FAMILIAS, SCHEMA_PAG, rotulos_municipio
from .saida import pasta_dados

CORES = {
    "educacao": "#2B4C7E", "saude": "#B86E2A", "administracao": "#565A63", "urbanismo": "#C9A35C",
    "transporte": "#7A3B4E", "encargos-especiais": "#7D6BA8", "seguranca-publica": "#3E6E8E",
    "assistencia-social": "#A35D86", "previdencia-social": "#8A6240", "desporto-e-lazer": "#A8A194",
    "gestao-ambiental": "#3B3F47", "cultura": "#D08C6A", "essencial-a-justica": "#6E7A99",
    "habitacao": "#8C7048", "comercio-e-servicos": "#A8998A", "saneamento": "#45556B",
    "direitos-da-cidadania": "#C48AA3", "trabalho": "#6B5A3E", "ciencia-e-tecnologia": "#4A4E78",
    "comunicacoes": "#9C7F9E", "legislativa": "#5C6B73", "judiciaria": "#6E5A78",
    "defesa-nacional": "#4E5968", "agricultura": "#8C7A55", "energia": "#7A6A52",
    "sem-area": "#8E8A82",
}
PALETA_EXTRA = ["#5C6B7A", "#8D6E63", "#6D5C7D", "#4F6D7A", "#7E6B5A", "#6A6270", "#85715A", "#546170"]
DESCRICOES = {
    "educacao": "Creches, escolas, merenda e transporte escolar.",
    "saude": "Hospital, postos, remédios e exames.",
    "administracao": "O funcionamento da prefeitura: pessoal, tecnologia, contas.",
    "urbanismo": "Obras, ruas, praças, limpeza e iluminação.",
    "transporte": "Ônibus e mobilidade.",
    "encargos-especiais": "Dívidas, precatórios e encargos que não são de uma área só.",
    "seguranca-publica": "Guarda, policiamento municipal e defesa civil.",
    "assistencia-social": "Proteção social e atendimento a quem precisa.",
    "previdencia-social": "Aposentadorias e pensões de servidores.",
    "desporto-e-lazer": "Esporte e lazer.",
    "gestao-ambiental": "Meio ambiente.",
    "cultura": "Cultura, turismo e eventos.",
    "essencial-a-justica": "Procuradoria do município.",
    "habitacao": "Programas de moradia.",
    "comercio-e-servicos": "Comércio e desenvolvimento.",
    "saneamento": "Saneamento básico.",
    "direitos-da-cidadania": "Direitos e cidadania.",
    "trabalho": "Trabalho e emprego.",
    "ciencia-e-tecnologia": "Ciência e tecnologia.",
    "comunicacoes": "Comunicações.",
}
# BUCKETS e FAMILIAS vêm de pipeline/regras.json
BUSCAS_PADRAO = [
    ["Merenda e alimentação", "merenda|alimentacao escolar|generos alimenticios|hortifruti"],
    ["Remédios", "medicament|farmac"],
    ["Asfalto e ruas", "asfalt|pavimenta|recape|tapa-buraco|tapa buraco"],
    ["Lixo e limpeza", "coleta|residuos|lixo|varricao|limpeza urbana"],
    ["Festas e eventos", "show|palco|festa|sonoriza|produtora de eventos|apresentacao artistica"],
    ["Combustível", "combust|gasolina|diesel|etanol|abastecimento"],
    ["Transporte escolar", "transporte escolar"],
    ["Luz e água", "energia eletrica|saneamento|agua e esgoto"],
]


def _cor(slug, usados):
    if slug in CORES:
        return CORES[slug]
    return PALETA_EXTRA[usados % len(PALETA_EXTRA)]


def _grupo_fonte(s):
    c = (s or "")[:2]
    return {
        "01": "Caixa da prefeitura (Tesouro)",
        "02": "Repasses do Estado",
        "05": "Repasses da União",
        "03": "Fundos municipais",
        "04": "Fundos municipais",
        "07": "Empréstimos",
        "08": "Outras fontes",
    }.get(c, "Outros recursos" if s else "Não informada")


def _rotulo_periodo(inicio, fim):
    def pedaco(n):
        s = str(n)
        return f"{int(s[6:8])}/{int(s[4:6])}" + (f"/{s[0:4]}" if False else "")
    a = str(inicio)
    b = str(fim)
    return f"{int(a[6:8])}/{int(a[4:6])} a {int(b[6:8])}/{int(b[4:6])}/{b[0:4]}"


def _dias(inicio, fim):
    return (data_obj(fim) - data_obj(inicio)).days + 1


def fatias_do_grafico(areas, cfg):
    g = cfg.get("grafico_areas") or {}
    max_n = int(g.get("max_nomeadas", 6))
    incluir = set(g.get("incluir") or [])
    vivas = sorted((a for a in areas if a["bruto"] > 0), key=lambda a: -a["bruto"])
    pins = [a for a in vivas if a["slug"] in incluir]
    pool = [a for a in vivas if a["slug"] not in incluir]
    if len(pins) >= max_n:
        escolhidos = {a["slug"] for a in pins}
    else:
        escolhidos = {a["slug"] for a in pins + pool[: max_n - len(pins)]}
    nomeadas = [a for a in vivas if a["slug"] in escolhidos]
    outras = [a for a in vivas if a["slug"] not in escolhidos]
    return nomeadas, outras


class _Col:
    def __init__(self):
        self.valores = []
        self.indice = {}

    def por(self, valor):
        valor = valor if valor is not None else ""
        if valor not in self.indice:
            self.indice[valor] = len(self.valores)
            self.valores.append(valor)
        return self.indice[valor]


def _empacotar(pagamentos):
    campos_texto = ["desc", "areaSlug", "sub", "fav", "docId", "org", "mod", "proc", "prog", "acao", "nat", "fonte"]
    cols = {k: _Col() for k in campos_texto}
    areas = _Col()
    nomes = []
    linhas = []
    for p in pagamentos:
        if p["area_slug"] not in areas.indice:
            areas.por(p["area_slug"])
            nomes.append(p["area"])
        i_area = areas.indice[p["area_slug"]]
        linhas.append([
            p["id"], p["data"],
            cols["desc"].por(p["descricao"]),
            i_area,
            cols["sub"].por(p["sub"]),
            cols["fav"].por(p["nome"]),
            cols["docId"].por(p["doc"]),
            cols["org"].por(p["orgao"]),
            p["bruto"], p["descontos"], p["liquido"],
            cols["mod"].por(p["modalidade"]),
            FAMILIAS.index(p["familia"]) if p["familia"] in FAMILIAS else FAMILIAS.index("nao_informada"),
            cols["proc"].por(p["processo"]),
            BUCKETS.index(p["bucket"]),
            cols["prog"].por(p["programa"]),
            cols["acao"].por(p["acao"]),
            cols["nat"].por(p["natureza"]),
            cols["fonte"].por(p["fonte"]),
            int(p.get("empenho") or 0),
        ])
    campos = ["id", "data", "desc", "areaSlug", "sub", "fav", "docId", "org", "bruto", "descontos", "liquido", "mod", "fam", "proc", "bucket", "prog", "acao", "nat", "fonte", "empenho"]
    dicionarios = {k: c.valores for k, c in cols.items()}
    dicionarios["areaSlug"] = areas.valores
    dicionarios["area"] = nomes
    return {
        "schemaVersion": SCHEMA_PAG,
        "fields": campos,
        "dicts": dicionarios,
        "rows": linhas,
    }


def _empresas(pagamentos, cfg):
    docs = cfg.get("documentos") or {}
    folha = set(digitos(x) for x in docs.get("folha") or [])
    prev = set(digitos(x) for x in docs.get("previdencia") or [])
    acc = {}
    for p in pagamentos:
        a = acc.setdefault(p["doc"], {
            "id": p["doc"], "nome": p["nome"], "doc": p["doc_fmt"],
            "bruto": 0, "liquido": 0, "n": 0, "de": p["data"], "ate": p["data"],
            "meses": [0] * 12, "mods": Counter(), "areas": Counter(), "orgaos": Counter(),
            "blocos": {k: 0 for k in BUCKETS},
        })
        a["nome"] = p["nome"] or a["nome"]
        a["bruto"] += p["bruto"]
        a["liquido"] += p["liquido"]
        a["n"] += 1
        a["de"] = min(a["de"], p["data"])
        a["ate"] = max(a["ate"], p["data"])
        if p["data"]:
            a["meses"][int(str(p["data"])[4:6]) - 1] += p["bruto"]
        a["mods"][p["familia"]] += p["bruto"]
        a["mods"][(p["familia"], "n")] += 1
        if p["bucket"] != "extra":
            a["areas"][(p["area_slug"], p["area"])] += p["bruto"]
            a["orgaos"][p["orgao"]] += p["bruto"]
        a["blocos"][p["bucket"]] += p["bruto"]
    lista = []
    for doc, a in acc.items():
        if len(doc) == 11:
            pessoa = "pf"
        else:
            pessoa = "pj"
        if doc in folha:
            papel = "municipio"
        elif doc in prev:
            papel = "iprev"
        else:
            papel = "normal"
        mods = []
        for fam in FAMILIAS:
            if a["mods"][fam]:
                mods.append({"cod": fam, "bruto": a["mods"][fam], "n": a["mods"][(fam, "n")]})
        mods.sort(key=lambda m: -m["bruto"])
        areas = [{"slug": s, "nome": n, "bruto": v, "n": 0} for (s, n), v in a["areas"].most_common(6)]
        orgaos = [{"nome": n, "bruto": v} for n, v in a["orgaos"].most_common(5)]
        lista.append({
            "id": doc, "nome": a["nome"], "doc": a["doc"], "pessoa": pessoa, "papel": papel,
            "bruto": a["bruto"], "liquido": a["liquido"], "n": a["n"], "meses": a["meses"],
            "mods": mods, "areas": areas, "orgaos": orgaos, "de": a["de"], "ate": a["ate"],
            "blocos": a["blocos"],
        })
    lista.sort(key=lambda e: -e["blocos"]["fornecedor"])
    # tempo da série inteira entra depois, em historico.gravar_tempo:
    # cada emp.json de ano só vê os pagamentos daquele exercício.
    return lista


def _pncp(caminho):
    if not caminho or not Path(caminho).is_file():
        vazio_cob = {"n": 0, "bruto": 0}
        return {
            "base": {"cobertura": {"diretaSemMaterial": vazio_cob, "comTexto": vazio_cob, "ligados": vazio_cob}, "porAmparo": [], "fornecedoresDispensa": [], "limites": []},
            "proc": {"proc": {}, "porPag": {}},
        }
    pr = json.loads(Path(caminho).read_text(encoding="utf-8"))

    def limpa(t):
        t = re.sub(r"\s+", " ", t or "").strip()
        return t[:700]

    ps = {}
    for q in pr.get("processos") or []:
        ps[q["id"]] = {
            "mod": q.get("modalidadeNome"), "fam": q.get("familia"), "num": q.get("numeroCompra"),
            "ano": q.get("ano"), "proc": q.get("processo"), "objeto": q.get("objeto"),
            "amparo": q.get("amparoSimples") or q.get("amparoNome"), "amparoLei": q.get("amparoNome"),
            "amparoDesc": q.get("amparoDescricao"), "homologado": q.get("valorHomologado"),
            "url": q.get("url"),
            "docs": [{"t": d.get("titulo") or d.get("tipo"), "u": d.get("url")} for d in (q.get("documentos") or [])[:4]],
            "just": limpa(q.get("justificativa")), "pag": q.get("pagamentos"),
        }
    por_pag = {k: [v["processoId"], v["confianca"], v["criterio"]] for k, v in (pr.get("porPagamento") or {}).items()}
    return {
        "base": {
            "cobertura": pr.get("cobertura") or {},
            "porAmparo": pr.get("porAmparo") or [],
            "fornecedoresDispensa": pr.get("fornecedoresDispensa") or [],
            "limites": pr.get("limites") or [],
        },
        "proc": {"proc": ps, "porPag": por_pag},
    }


def montar(pagamentos, cfg, alertas_pub, resumo_regras, raiz, pasta=None, completo=True):
    pop = int(cfg.get("populacao") or 0)
    orc_rows = [p for p in pagamentos if p["bucket"] != "extra"]
    extra_rows = [p for p in pagamentos if p["bucket"] == "extra"]
    orc = sum(p["bruto"] for p in orc_rows)
    extra = sum(p["bruto"] for p in extra_rows)
    datas = [p["data"] for p in pagamentos if p["data"]]
    inicio, fim = min(datas), max(datas)
    blocos = {k: sum(p["bruto"] for p in pagamentos if p["bucket"] == k) for k in BUCKETS}

    area_acc = {}
    area_mes = defaultdict(lambda: [0] * 12)
    tree = defaultdict(lambda: defaultdict(Counter))
    fonte_area = Counter()
    area_bucket = Counter()
    org_area = defaultdict(Counter)
    for p in orc_rows:
        a = area_acc.setdefault(p["area_slug"], {"slug": p["area_slug"], "nome": p["area"], "bruto": 0, "n": 0, "blocos": {k: 0 for k in BUCKETS}})
        a["bruto"] += p["bruto"]
        a["n"] += 1
        a["blocos"][p["bucket"]] += p["bruto"]
        mes = int(str(p["data"])[4:6]) - 1
        area_mes[p["area_slug"]][mes] += p["bruto"]
        if p["bucket"] == "folha":
            quem = ("folha", "Salários dos servidores")
        elif p["bucket"] == "iprev":
            quem = ("iprev", rotulos_municipio(cfg)["previdenciaArvore"])
        else:
            quem = (p["doc"], p["nome"])
        tree[p["area_slug"]][p["sub"]][quem] += p["bruto"]
        fonte_area[(_grupo_fonte(p["fonte"]), p["area_slug"])] += p["bruto"]
        area_bucket[(p["area_slug"], p["bucket"])] += p["bruto"]
        org_area[p["area_slug"]][p["orgao"]] += p["bruto"]

    areas = []
    usados_cor = 0
    for slug, a in sorted(area_acc.items(), key=lambda kv: -kv[1]["bruto"]):
        if slug == "sem-area":
            continue
        subs = []
        for sub, cnt in sorted(tree[slug].items(), key=lambda kv: -sum(kv[1].values())):
            tot = sum(cnt.values())
            top = cnt.most_common(12)
            rest = tot - sum(v for _, v in top)
            quem = [{"id": k[0], "nome": k[1], "bruto": v} for k, v in top]
            if rest > 0:
                quem.append({"id": "", "nome": "Outros", "bruto": rest})
            subs.append({"nome": sub, "bruto": tot, "quem": quem})
        orgaos = [{"nome": n, "bruto": v} for n, v in org_area[slug].most_common(40)]
        areas.append({
            "slug": slug, "nome": a["nome"], "bruto": a["bruto"], "n": a["n"],
            "porMorador": round(a["bruto"] / pop) if pop else None,
            "por100": round(a["bruto"] / orc * 10000) if orc else 0,
            "blocos": {k: a["blocos"][k] for k in ("fornecedor", "folha", "iprev", "extra")},
            "meses": area_mes[slug], "subs": subs, "orgaos": orgaos,
        })

    meses = []
    for m in range(1, 13):
        do_mes = [p for p in pagamentos if p["data"] and int(str(p["data"])[4:6]) == m]
        parcial = False
        if do_mes and int(str(fim)[4:6]) == m:
            ultimo = data_obj(fim)
            import calendar
            parcial = ultimo.day < calendar.monthrange(ultimo.year, ultimo.month)[1]
        def soma(bucket, rows=do_mes):
            return sum(p["bruto"] for p in rows if p["bucket"] == bucket)
        meses.append({
            "mes": f"{str(inicio)[:4]}-{m:02d}",
            "orc": soma("fornecedor") + soma("folha") + soma("iprev"),
            "fornecedor": soma("fornecedor"), "folha": soma("folha"), "iprev": soma("iprev"),
            "extra": soma("extra"), "parcial": parcial,
        })

    forn = [p for p in pagamentos if p["bucket"] == "fornecedor" and p["bruto"] > 0]
    por_doc = defaultdict(lambda: {"bruto": 0, "n": 0, "nome": "", "doc": "", "total": 0})
    for p in pagamentos:
        if not p["doc"]:
            continue
        por_doc[p["doc"]]["total"] += p["bruto"]
        por_doc[p["doc"]]["nome"] = p["nome"]
        por_doc[p["doc"]]["doc"] = p["doc_fmt"]
        if p["bucket"] == "fornecedor" and p["bruto"] > 0:
            por_doc[p["doc"]]["bruto"] += p["bruto"]
            por_doc[p["doc"]]["n"] += 1
    ranking = sorted((v | {"id": k} for k, v in por_doc.items() if v["bruto"] > 0), key=lambda x: -x["bruto"])
    bruto_forn = sum(x["bruto"] for x in ranking)
    def topo(n):
        pedaco = ranking[:n]
        return {"n": len(pedaco), "bruto": sum(x["bruto"] for x in pedaco)}
    acum = 0
    metade_n = 0
    metade_b = 0
    for x in ranking:
        acum += x["bruto"]
        metade_n += 1
        metade_b = acum
        if bruto_forn and acum * 2 >= bruto_forn:
            break
    top_empresas = [{
        "id": x["id"], "nome": x["nome"], "doc": x["doc"], "bruto": x["bruto"],
        "brutoTotal": x["total"], "n": x["n"],
    } for x in ranking[:10]]

    sem = [p for p in forn if p["familia"] in ("dispensa", "inexigibilidade")]
    com = [p for p in forn if p["familia"] in ("pregao_eletronico", "pregao_presencial", "concorrencia")]
    outro = [p for p in forn if p["familia"] in ("nao_se_aplica", "nao_informada")]
    sem_doc = defaultdict(lambda: {"bruto": 0, "total": 0, "nome": "", "doc": "", "area": Counter(), "fam": Counter(), "n": 0})
    for p in forn:
        s = sem_doc[p["doc"]]
        s["total"] += p["bruto"]
        s["nome"] = p["nome"]
        s["doc"] = p["doc_fmt"]
        s["n"] += 1
        if p["familia"] in ("dispensa", "inexigibilidade"):
            s["bruto"] += p["bruto"]
            s["area"][p["area"]] += p["bruto"]
            s["fam"][p["familia"]] += p["bruto"]
    rank_sem = []
    for doc, s in sorted(sem_doc.items(), key=lambda kv: -kv[1]["bruto"]):
        if s["bruto"] <= 0:
            continue
        rank_sem.append({
            "id": doc, "nome": s["nome"], "doc": s["doc"],
            "brutoSemDisputa": s["bruto"], "brutoTotal": s["total"], "n": s["n"],
            "exclusivo": s["bruto"] == s["total"],
            "area": s["area"].most_common(1)[0][0] if s["area"] else "",
            "familias": [{"cod": c, "bruto": v} for c, v in s["fam"].most_common()],
        })
        if len(rank_sem) == 12:
            break

    nomeadas, outras_areas = fatias_do_grafico(areas, cfg)
    cores = {}
    descricoes = dict(DESCRICOES)
    descricoes.update(cfg.get("descricoes_area") or {})
    for i, a in enumerate(areas):
        cores[a["slug"]] = (cfg.get("cores_area") or {}).get(a["slug"]) or _cor(a["slug"], i)
    grafico = {
        "fatias": [{"slug": a["slug"], "nome": a["nome"], "bruto": a["bruto"], "cor": cores[a["slug"]]} for a in nomeadas],
        "outras": {
            "nome": f"Outras {len(outras_areas)} áreas",
            "bruto": sum(a["bruto"] for a in outras_areas),
            "cor": "#8E8A82",
            "n": len(outras_areas),
        },
    }
    destaques = []
    vistos = set()
    for a in alertas_pub:
        if a["pagamento_id"] in vistos:
            continue
        vistos.add(a["pagamento_id"])
        destaques.append({
            "id": a["id"], "regra": a["regra"], "severidade": a["severidade"],
            "pagamentoId": a["pagamento_id"], "valor": a["valor"], "data": a["data"],
            "nome": a["nome"], "porque": a["porque"], "descricao": a["descricao"],
        })
        if len(destaques) == 3:
            break

    docs_cfg = cfg.get("documentos") or {}
    excluir = [digitos(x) for x in (docs_cfg.get("folha") or []) + (docs_cfg.get("previdencia") or [])]
    ano_partida = int(cfg.get("_ano_partida") or cfg["exercicio"])
    eh_atual = ano_partida == int(cfg["exercicio"])
    receita = cfg.get("receita") if eh_atual else None
    sinc = cfg.get("sincronizado_em") or datetime.now().strftime("%d/%m/%Y")
    portal = cfg.get("portal") or {}
    textos_cfg = cfg.get("textos") or {}
    nome = cfg["nome"]
    ano = cfg["exercicio"]
    rotulo = _rotulo_periodo(inicio, fim)
    municipio = {
        "id": cfg["id"], "nome": nome, "uf": cfg.get("uf") or "", "exercicio": ano,
        "ibge": str(cfg.get("ibge") or ""), "cnpj": digitos(docs_cfg.get("prefeitura")),
        "populacao": pop,
        "periodo": {"inicio": inicio, "fim": fim, "rotulo": rotulo, "dias": _dias(inicio, fim)},
        "portal": {"nome": portal.get("nome") or "Portal da Transparência", "url": portal.get("url") or ""},
        "sinc": sinc,
        "textos": {
            "titulo": f"Holofote Público · {nome}",
            "marca": "Holofote Público",
            "marcaSufixo": textos_cfg.get("marca_sufixo") or f"{nome} {ano}",
            "disclaimer": textos_cfg.get("disclaimer") or "Projeto independente, não oficial",
            "rodape": (textos_cfg.get("rodape") or "Dados do portal oficial ({portal}), sincronizado em {sinc}. Pagamentos de {periodo}. Projeto cidadão independente, sem vínculo com a prefeitura de {nome}.").format(
                portal=portal.get("nome") or "portal oficial", sinc=sinc, periodo=rotulo, nome=nome,
            ),
        },
        "cores": cores,
        "descricoes": {a["slug"]: descricoes.get(a["slug"], "") for a in areas},
        "listaAreas": int(cfg.get("lista_areas") or 8),
        "buscas": cfg.get("buscas") or BUSCAS_PADRAO,
        "excluirRanking": excluir,
        "receita": receita,
        "rotulos": rotulos_municipio(cfg),
    }
    ia_cfg = cfg.get("ia") or {}
    from .regras import PADRAO_TITULOS_IA
    municipio["ia"] = {
        "habilitada": bool(ia_cfg.get("habilitada", PADRAO_TITULOS_IA.get("habilitada"))),
        "titulos": ia_cfg.get("titulos") or "data/titulos_ia.json",
    }
    pncp = _pncp((cfg.get("fonte") or {}).get("pncp") if eh_atual else None)
    base = {
        "cidade": nome, "uf": cfg.get("uf") or "", "pop": pop, "sinc": sinc,
        "periodo": municipio["periodo"], "fonteUrl": portal.get("url") or "",
        "orc": {
            "bruto": orc,
            "descontos": sum(p["descontos"] for p in orc_rows),
            "liquido": sum(p["liquido"] for p in orc_rows),
            "n": len(orc_rows),
            "porMorador": round(orc / pop) if pop else None,
        },
        "totais": {
            "n": len(pagamentos), "bruto": orc + extra,
            "descontos": sum(p["descontos"] for p in pagamentos),
            "liquido": sum(p["liquido"] for p in pagamentos),
        },
        "blocos": blocos,
        "meses": meses,
        "receita": receita,
        "areas": areas,
        "grafico": grafico,
        "fonteArea": [{"fonte": k[0], "area": k[1], "bruto": v} for k, v in fonte_area.items()],
        "areaBucket": [{"area": k[0], "bucket": k[1], "bruto": v} for k, v in area_bucket.items()],
        "concentracao": {
            "nFornecedores": len(ranking), "brutoFornecedores": bruto_forn,
            "top10": topo(10), "top20": topo(20), "top50": topo(50),
            "metade": {"n": metade_n, "bruto": metade_b},
            "topEmpresas": top_empresas,
        },
        "semDisputa": {
            "bruto": sum(p["bruto"] for p in sem),
            "comDisputa": sum(p["bruto"] for p in com),
            "outro": sum(p["bruto"] for p in outro),
            "ranking": rank_sem,
        },
        "pncp": pncp["base"],
        "alertas": {
            "n": len(alertas_pub),
            "valor": sum(a["valor"] for a in alertas_pub),
            "destaques": destaques,
            "regras": resumo_regras,
        },
        "qualidade": {"empenhosAmbiguos": sum(1 for p in pagamentos if p.get("ambiguo"))},
    }
    saida = Path(pasta) if pasta else pasta_dados(raiz, cfg)
    saida.mkdir(parents=True, exist_ok=True)

    def gravar(nome_arq, obj):
        caminho = saida / nome_arq
        caminho.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"  {nome_arq} {caminho.stat().st_size}", flush=True)

    from .alertas import faixas
    from .paginas import catalogo_camadas
    doc_alertas = {
        "faixas": faixas(cfg),
        "regras": resumo_regras,
        "camadas": catalogo_camadas(resumo_regras),
        "itens": alertas_pub,
    }
    if completo:
        gravar("municipio.json", municipio)
    gravar("base.json", base)
    gravar("pag.json", _empacotar(pagamentos))
    empresas = _empresas(pagamentos, cfg)
    gravar("emp.json", empresas)
    if completo:
        gravar("proc.json", pncp["proc"])
    from .novos import diferenca, gravar as gravar_novos, ids_de
    from .paginas import gerar as gerar_paginas
    anteriores = ids_de(pasta_dados(raiz, cfg) / "alertas.json") if completo else None
    gravar("alertas.json", doc_alertas)
    if completo:
        novos_ids = diferenca(anteriores, [a["id"] for a in alertas_pub])
        gravar_novos(raiz, novos_ids, sinc, cfg)
        print(f"  novos desta semana {len(novos_ids)}", flush=True)
        n_paginas = gerar_paginas(raiz, cfg)
        print(f"  páginas de alerta {n_paginas}", flush=True)
    return {"orc": orc, "extra": extra, "n": len(pagamentos), "inicio": inicio, "fim": fim, "areas": areas}
