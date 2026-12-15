"""Uma página estática por alerta, com título e descrição para WhatsApp e X.

O crawler não executa JavaScript. Cada arquivo em `alertas/<id>.html` já nasce
com as meta tags. O miolo também está no HTML. O script só copia e compartilha.

Os links são escritos como se a página estivesse na raiz e há `<base href="/">`,
porque `assets/lib.js` busca `data/*.json` com caminho relativo ao documento.
"""
import html
import json
import re
from pathlib import Path

from .alertas import CAMADA_ROTULO
from .lai import PRAZO, data_br, pedido, reais, resumo_og
from .numeros import formatar_doc
from .status_alertas import ROTULOS, caminho_municipio, gravar_site, ler

_ID = re.compile(r"^[A-Za-z0-9_.-]+$")
_FAVICON = (
    '<link rel="icon" href="assets/icone.svg" type="image/svg+xml">'
    '<link rel="icon" href="assets/icone-32.png" type="image/png" sizes="32x32">'
    '<link rel="apple-touch-icon" href="assets/icone-180.png">'
    '<link rel="manifest" href="manifest.webmanifest">'
    '<meta name="theme-color" content="#1D2025">'
    '<meta property="og:image" content="og.png">'
    '<meta property="og:image:width" content="1200">'
    '<meta property="og:image:height" content="630">'
)


def nome_arquivo(alerta_id):
    if not alerta_id or not _ID.match(str(alerta_id)):
        raise ValueError(f"id de alerta inválido para a URL: {alerta_id}")
    return f"{alerta_id}.html"


def catalogo_camadas(resumo):
    vistos = []
    saida = []
    for regra in resumo or []:
        cid = regra.get("camada") or "regra"
        if cid in vistos:
            continue
        vistos.append(cid)
        saida.append({"id": cid, "titulo": CAMADA_ROTULO.get(cid, cid)})
    return saida


def _e(valor):
    return html.escape("" if valor is None else str(valor), quote=True)


_MIUDAS = {"de", "da", "do", "das", "dos", "e", "em", "para"}
_SIGLAS = {"ltda": "LTDA", "s/a": "S/A", "me": "ME", "epp": "EPP", "eireli": "EIRELI"}


def titulo_nome(texto):
    """Nome de exibição. O pedido de LAI continua com a grafia do portal."""
    saida = []
    for i, parte in enumerate((texto or "").split()):
        baixo = parte.lower()
        if i and baixo in _MIUDAS:
            saida.append(baixo)
        elif baixo in _SIGLAS:
            saida.append(_SIGLAS[baixo])
        elif baixo:
            saida.append(baixo[:1].upper() + baixo[1:])
    return " ".join(saida)


def indice_pagamentos(pag):
    if not pag:
        return {}
    fields = pag.get("fields") or []
    dicts = pag.get("dicts") or {}
    pos = {nome: i for i, nome in enumerate(fields)}
    texto = {"desc", "sub", "fav", "docId", "org", "mod", "proc", "prog", "acao", "nat", "fonte"}
    saida = {}
    for row in pag.get("rows") or []:
        item = {}
        for nome, i in pos.items():
            valor = row[i]
            if nome in texto and nome in dicts:
                item[nome] = dicts[nome][valor] if valor != "" else ""
            elif nome == "areaSlug" and "areaSlug" in dicts:
                item["areaSlug"] = dicts["areaSlug"][valor]
                if "area" in dicts:
                    item["area"] = dicts["area"][valor]
            else:
                item[nome] = valor
        saida[item.get("id")] = item
    return saida


def _rotulo_camada(cid, catalogo):
    for item in catalogo or []:
        if item.get("id") == cid and item.get("titulo"):
            return item["titulo"]
    return CAMADA_ROTULO.get(cid, cid)


def _irmaos(alerta, itens):
    ids = {alerta.get("pagamento_id")}
    ids.update(alerta.get("pagamentos") or [])
    ids.discard(None)
    vistos = set()
    saida = []
    for outro in itens:
        if outro.get("id") == alerta.get("id") or outro.get("id") in vistos:
            continue
        pagamentos = set(outro.get("pagamentos") or [])
        pagamentos.add(outro.get("pagamento_id"))
        if ids & pagamentos:
            vistos.add(outro.get("id"))
            saida.append(outro)
    saida.sort(key=lambda a: (-a.get("severidade", 0), a.get("id") or ""))
    return saida


def _blocos_camada(alerta, irmaos, regras, camadas):
    por_regra = {r.get("id"): r for r in regras or []}
    ordem = []
    for cid in (alerta.get("camadas") or [alerta.get("camada")]):
        if cid and cid not in ordem:
            ordem.append(cid)
    for outro in irmaos:
        for cid in outro.get("camadas") or [outro.get("camada")]:
            if cid and cid not in ordem:
                ordem.append(cid)
    blocos = []
    for cid in ordem:
        rotulo = _rotulo_camada(cid, camadas)
        if cid == (alerta.get("camada") or "regra"):
            reg = por_regra.get(alerta.get("regra")) or {}
            blocos.append({
                "id": cid,
                "rotulo": rotulo,
                "titulo": reg.get("titulo") or alerta.get("regra") or cid,
                "texto": reg.get("explicacao") or "",
                "href": "",
            })
            continue
        irmao = next((i for i in irmaos if cid in (i.get("camadas") or [i.get("camada")])), None)
        if irmao:
            reg = por_regra.get(irmao.get("regra")) or {}
            blocos.append({
                "id": cid,
                "rotulo": rotulo,
                "titulo": reg.get("titulo") or irmao.get("regra") or cid,
                "texto": irmao.get("porque") or reg.get("explicacao") or "",
                "href": "alertas/" + nome_arquivo(irmao["id"]),
            })
            continue
        reg = next((r for r in regras or [] if r.get("camada") == cid), None) or {}
        blocos.append({
            "id": cid,
            "rotulo": rotulo,
            "titulo": reg.get("titulo") or cid,
            "texto": reg.get("explicacao") or "",
            "href": "",
        })
    return blocos


def _fatos(alerta, pag):
    pag = pag or {}
    linhas = [
        ("Favorecido", alerta.get("nome") or pag.get("fav")),
        ("CNPJ/CPF", formatar_doc(alerta.get("doc") or pag.get("docId") or "")),
        ("Data", data_br(alerta.get("data") or pag.get("data"))),
        ("Valor bruto", reais(alerta.get("valor") if alerta.get("valor") is not None else pag.get("bruto"))),
        ("Número do pagamento", alerta.get("pagamento_id") or pag.get("id")),
        ("Empenho", pag.get("empenho") or alerta.get("empenho") or ""),
        ("Processo", pag.get("proc") or ""),
        ("Contratação", pag.get("mod") or ""),
        ("Órgão", pag.get("org") or ""),
        ("Área", pag.get("area") or ""),
        ("Descrição", pag.get("desc") or alerta.get("descricao") or ""),
    ]
    saida = []
    for rotulo, valor in linhas:
        if valor in (None, "", 0, "0"):
            continue
        saida.append((rotulo, str(valor)))
    return saida


MARCA = "Holofote Público"


def titulo_marca(cfg):
    nome = (cfg or {}).get("nome") or ""
    return f"{MARCA} · {nome}".strip(" ·")


def titulo_pagina(alerta, regras, cfg):
    por_regra = {r.get("id"): r for r in regras or []}
    reg = por_regra.get(alerta.get("regra")) or {}
    nome = reg.get("titulo") or alerta.get("regra") or "Alerta"
    return f"{nome}: {reais(alerta.get('valor'))} — {titulo_marca(cfg)}"


def render_alerta(alerta, ctx):
    """HTML completo. ctx traz cfg, regras, camadas, pag, irmaos, status e o pedido."""
    cfg = ctx["cfg"]
    regras = ctx["regras"]
    pag = ctx.get("pag") or {}
    status = ctx.get("status") or {"status": "em_aberto"}
    blocos = _blocos_camada(alerta, ctx.get("irmaos") or [], regras, ctx.get("camadas"))
    titulo = titulo_pagina(alerta, regras, cfg)
    descricao = resumo_og(alerta, cfg)
    aid = alerta["id"]
    caminho = "alertas/" + nome_arquivo(aid)
    site = ((cfg.get("site") or {}).get("url") or "").rstrip("/")
    og_url = f"{site}/{caminho}" if site else ""
    lai = cfg.get("lai") or {}
    canal = lai.get("canal") or "e-SIC ou ouvidoria"
    url_canal = (lai.get("url") or "").strip()
    portal = cfg.get("portal") or {}
    por_regra = {r.get("id"): r for r in regras or []}
    reg = por_regra.get(alerta.get("regra")) or {}
    selo = ROTULOS.get(status.get("status"), status.get("status") or "Em aberto")
    nota = status.get("nota") or ""
    fonte = status.get("fonte") or ""
    quando_status = status.get("data") or ""
    if quando_status and len(quando_status) == 10:
        quando_status = f"{quando_status[8:10]}/{quando_status[5:7]}/{quando_status[0:4]}"
    chips = "".join(f'<span class="pill">{_e(b["rotulo"])}</span>' for b in blocos)
    camadas_html = []
    for bloco in blocos:
        link = f' <a href="{_e(bloco["href"])}">ver esta camada</a>' if bloco["href"] else ""
        camadas_html.append(
            '<div class="bloco-camada">'
            f'<div class="linha-selo"><span class="pill">{_e(bloco["rotulo"])}</span>'
            f'<b>{_e(bloco["titulo"])}</b>{link}</div>'
            f'<p>{_e(bloco["texto"])}</p></div>'
        )
    fatos = "".join(f"<dt>{_e(k)}</dt><dd>{_e(v)}</dd>" for k, v in _fatos(alerta, pag))
    pid = alerta.get("pagamento_id") or pag.get("id") or ""
    doc = alerta.get("doc") or pag.get("docId") or ""
    ano_alerta = int(str(alerta.get("data") or "0")[:4] or 0)
    sufixo_ano = ""
    if ano_alerta and ano_alerta != int((ctx.get("cfg") or {}).get("exercicio") or 0):
        sufixo_ano = f"&ano={ano_alerta}"
    pagamento_href = f"pagamento.html?id={pid}{sufixo_ano}" if pid != "" else ""
    empresa_href = f"empresa.html?id={doc}{sufixo_ano}" if doc else ""
    if url_canal:
        botao_canal = (
            f'<a class="btn" href="{_e(url_canal)}" target="_blank" rel="noopener">{_e(canal)}</a>'
        )
        aviso_canal = ""
    else:
        botao_canal = ""
        aviso_canal = '<p class="small muted">O canal oficial de e-SIC não está na configuração deste município. O texto abaixo já pode ser copiado.</p>'
    link_fonte = f' <a href="{_e(fonte)}" rel="noopener">Fonte da explicação</a>' if fonte else ""
    quando = f"{_e(quando_status)}. " if quando_status else ""
    nota_html = f'<p class="small" id="nota-status">{quando}{_e(nota)}{link_fonte}</p>'
    url_portal = (portal.get("url") or "").strip()
    nome_portal = portal.get("nome") or "portal da transparência"
    if url_portal:
        origem = f'Os números saem do <a href="{_e(url_portal)}" rel="noopener">{_e(nome_portal)}</a>.'
    else:
        origem = f"Os números saem do {_e(nome_portal)}."
    doc_fmt = formatar_doc(doc) if doc else ""
    metas = [
        f'<meta name="description" content="{_e(descricao)}">',
        '<meta property="og:type" content="article">',
        f'<meta property="og:title" content="{_e(titulo)}">',
        f'<meta property="og:description" content="{_e(descricao)}">',
        '<meta property="og:locale" content="pt_BR">',
        '<meta name="twitter:card" content="summary">',
        f'<meta name="twitter:title" content="{_e(titulo)}">',
        f'<meta name="twitter:description" content="{_e(descricao)}">',
    ]
    if og_url:
        metas.append(f'<meta property="og:url" content="{_e(og_url)}">')
        metas.append(f'<link rel="canonical" href="{_e(og_url)}">')
    explicacao = reg.get("explicacao") or ""
    pagina = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">{_FAVICON}
<base href="/"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(titulo)}</title>
{chr(10).join(metas)}
<link rel="stylesheet" href="assets/app.css"></head><body>
<main id="main" class="wrap" data-alerta="{_e(aid)}">
<nav class="crumbs" aria-label="Caminho"><a href="index.html">Início</a><span class="sep">›</span><a href="atencao.html">Atenção</a><span class="sep">›</span><b>Este alerta</b></nav>
<div class="ap-hero">
  <div class="linha-selo"><span class="eyebrow">{_e(reg.get("titulo") or alerta.get("regra") or "Alerta")}</span><span class="pill" data-status="{_e(status.get("status") or "em_aberto")}">{_e(selo)}</span></div>
  <h1 class="display">{_e(titulo_nome(alerta.get("nome")) or "Pagamento")}</h1>
  <div class="big num ap-valor">{_e(reais(alerta.get("valor")))}</div>
  <p class="small muted">{_e(data_br(alerta.get("data")))} · severidade {_e(alerta.get("severidade"))}</p>
  <div class="chips" style="margin-top:8px">{chips}</div>
  {nota_html}
</div>
<section class="ap"><div class="card"><div class="eyebrow">Por que merece explicação</div><p>{_e(alerta.get("porque") or "")}</p><p class="small muted">{_e(explicacao)}</p></div></section>
<section class="ap"><div class="card"><div class="eyebrow">Camadas que dispararam</div>{''.join(camadas_html) or '<p class="muted">Nenhuma camada registrada.</p>'}</div></section>
<section class="ap"><div class="card"><div class="eyebrow">O pagamento</div><dl class="fatos">{fatos}</dl><p class="acoes">{f'<a class="btn ghost" href="{_e(pagamento_href)}">Ver o pagamento</a>' if pagamento_href else ''}</p></div></section>
<section class="ap"><div class="card"><div class="eyebrow">A empresa</div><p><b>{_e(alerta.get("nome") or pag.get("fav") or "")}</b></p><p class="small muted">{_e(doc_fmt)}</p><p class="acoes">{f'<a class="btn ghost" href="{_e(empresa_href)}">Ver a empresa</a>' if empresa_href else ''}</p></div></section>
<section class="ap"><div class="card"><div class="eyebrow">Dados de origem</div><p>{origem} Este site é independente e não fala pela prefeitura.</p><p class="small muted">Página estável: {_e(caminho)}</p></div></section>
<section class="ap" id="pedido-lai"><div class="card"><div class="eyebrow">Pedir explicação</div><h2>Pedido de acesso à informação</h2><p>Texto pronto para a Lei nº 12.527/2011. O site não pede nem guarda nome, e-mail ou CPF.</p>{aviso_canal}<textarea id="pedido" class="pedido" aria-label="Texto do pedido de acesso à informação">{_e(ctx.get("pedido") or "")}</textarea><div class="acoes"><button class="btn" type="button" id="copiar">Copiar pedido</button>{botao_canal}<button class="btn ghost" type="button" id="compartilhar">Compartilhar</button></div><p class="small" id="aviso-copia" role="status" hidden></p><p class="small" id="prazo">{_e(PRAZO)}</p><label class="small muted" for="link">Link desta página</label><input class="campo" id="link" type="text" readonly value=""></div><p class="small" id="aviso-link" role="status" hidden></p></section>
</main>
<script type="module" src="assets/alerta.js"></script>
</body></html>
"""
    return pagina


def _carregar_json(caminho):
    path = Path(caminho)
    if not path.is_file():
        raise ValueError(f"Arquivo ausente: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _pares_alertas(raiz, cfg):
    """O ano corrente sai de data/alertas.json. Os outros anos ficam em data/anos/."""
    raiz = Path(raiz)
    atual = str(cfg.get("exercicio") or "")
    pares = []
    if (raiz / "data" / "alertas.json").is_file():
        pares.append((raiz / "data" / "alertas.json", raiz / "data" / "pag.json"))
    anos = raiz / "data" / "anos"
    if anos.is_dir():
        for pasta in sorted(p for p in anos.iterdir() if p.is_dir()):
            if pasta.name == atual:
                continue
            alerta = pasta / "alertas.json"
            if alerta.is_file():
                pares.append((alerta, pasta / "pag.json"))
    return pares


def gerar(raiz, cfg):
    """Grava data/status-alertas.json e alertas/<id>.html. Não consulta a rede.

    Páginas de anos anteriores continuam no disco quando a semana só rebusca
    o exercício corrente.
    """
    raiz = Path(raiz)
    overrides = ler(caminho_municipio(raiz, cfg))
    pasta = raiz / "alertas"
    pasta.mkdir(parents=True, exist_ok=True)
    esperados = set()
    for caminho_alerta, caminho_pag in _pares_alertas(raiz, cfg):
        doc = _carregar_json(caminho_alerta)
        pag = _carregar_json(caminho_pag) if caminho_pag.is_file() else {"fields": [], "dicts": {}, "rows": []}
        itens = doc.get("itens") or []
        regras = doc.get("regras") or []
        camadas = doc.get("camadas") or catalogo_camadas(regras)
        por_id = indice_pagamentos(pag)
        for alerta in itens:
            nome = nome_arquivo(alerta["id"])
            esperados.add(nome)
            pag_item = por_id.get(alerta.get("pagamento_id"))
            irmaos = _irmaos(alerta, itens)
            status = overrides.get(alerta["id"]) or {"status": "em_aberto", "data": "", "nota": "", "fonte": ""}
            ctx = {
                "cfg": cfg,
                "regras": regras,
                "camadas": camadas,
                "pag": pag_item,
                "irmaos": irmaos,
                "status": status,
                "pedido": pedido(alerta, pag_item, cfg),
            }
            (pasta / nome).write_text(render_alerta(alerta, ctx), encoding="utf-8")
    # O status publicado segue o ano que o site abre. Anos anteriores não
    # entram na lista da home.
    doc_atual = _carregar_json(raiz / "data" / "alertas.json")
    gravar_site(raiz, [a["id"] for a in (doc_atual.get("itens") or [])], overrides)
    for antigo in pasta.glob("*.html"):
        if antigo.name not in esperados:
            antigo.unlink()
    return len(esperados)


def main(argv=None):
    import sys

    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        raise SystemExit("Uso: python3 -m pipeline.paginas municipios/<cidade>.json")
    from .run import RAIZ, carregar_config

    cfg = carregar_config(argv[0])
    n = gerar(RAIZ, cfg)
    print(f"{n} páginas em alertas/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
