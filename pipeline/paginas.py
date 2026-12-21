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
from .descricao import (
    AVISO_TRUNCADO,
    ROTULO_OBJETO_PNCP,
    fechar_com_reticencias,
    item_truncado,
    itens_da_descricao,
    objeto_legivel,
)
from .lai import PRAZO, data_br, pedido, reais, resumo_og
from .numeros import formatar_doc
from .status_alertas import ROTULOS, caminho_municipio, gravar_site, ler
from .tipogasto import tipo_gasto
from .titulos import (
    fonte_cadastro,
    n_itens_da_desc,
    olho_com_itens,
    paragrafos_porque,
    titulo_do_gasto,
)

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

_MESES = (
    "", "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


def nome_arquivo(alerta_id):
    if not alerta_id or not _ID.match(str(alerta_id)):
        raise ValueError(f"id de alerta inválido para a URL: {alerta_id}")
    return f"{alerta_id}.html"


def caminho_gasto(pagamento_id):
    """URL pública neutra. Sem nome de regra."""
    pid = str(pagamento_id or "").strip()
    if not pid or not re.match(r"^[0-9]+$", pid):
        raise ValueError(f"pagamento_id inválido para a URL: {pagamento_id}")
    return f"gastos/{pid}.html"


def html_redirect(destino):
    """Página curta que manda o endereço antigo para a URL neutra."""
    dest = _e(destino)
    return (
        "<!doctype html>\n"
        f'<html lang="pt-BR"><head><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0; url=/{dest}">'
        f'<link rel="canonical" href="/{dest}">'
        f"<title>Redirecionando</title></head><body>"
        f'<p><a href="/{dest}">Abrir este gasto</a></p>'
        f"</body></html>\n"
    )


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


_LIMITE_DESC_CURTA = 220


def _rotulo_contratacao(texto):
    """O portal corta 'ELETRÔNICO' em 'ELETRÔNI' (31 caracteres). Completa na tela."""
    bruto = re.sub(r"\s+", " ", (texto or "")).strip()
    if not bruto:
        return bruto

    def _troca(m):
        palavra = "ELETRÔNICO" if m.group(0).isupper() else "eletrônico"
        return f"{m.group(1)} {palavra}"

    return re.sub(r"(?i)\b(preg[aã]o)\s+eletr[oô]ni\b(?!\w)", _troca, bruto)


def _indice_pncp(raiz, cfg):
    """Mapa pagamento_id -> objeto do PNCP, quando o município tem o arquivo."""
    mid = (cfg or {}).get("id") or ""
    path = Path(raiz) / "municipios" / mid / "pncp.json"
    if not mid or not path.is_file():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    processos = {p.get("id"): p for p in (doc.get("processos") or []) if p.get("id")}
    saida = {}
    for pid, lig in (doc.get("porPagamento") or {}).items():
        proc = processos.get((lig or {}).get("processoId") or "")
        objeto = (proc or {}).get("objeto") or ""
        if objeto:
            saida[str(pid)] = re.sub(r"\s+", " ", objeto).strip()
    return saida


def descricao_portal(pag, alerta, pncp=None):
    """Descrição do portal; completa com o objeto do PNCP se o texto veio cortado."""
    base = ((pag or {}).get("desc") or (alerta or {}).get("descricao") or "").strip()
    base = re.sub(r"\s+", " ", base).strip()
    pid = str((alerta or {}).get("pagamento_id") or (pag or {}).get("id") or "")
    completa = (pncp or {}).get(pid) or ""
    if not completa:
        return base
    if not base:
        return completa
    base_limp = base.rstrip(".…")
    if completa.startswith(base_limp) or base_limp.startswith(completa[: max(40, len(completa) // 3)]):
        if len(completa) > len(base_limp):
            return completa
    # Portal cortou no meio da palavra: o PNCP continua a mesma frase.
    if len(base_limp) >= 40 and completa.upper().startswith(base_limp[:40].upper()):
        return completa
    return base if len(base) >= len(completa) else completa


def html_descricao_portal(desc, do_pncp=False):
    """Descrição do portal: lista limpa quando reúne itens, 'Ver descrição completa' só em texto longo.

    Item cortado na fonte fecha com '…' e ganha um aviso; do_pncp diz que o texto já é o do PNCP.
    """
    if not desc:
        return '<p class="small muted">Descrição no portal: sem descrição.</p>'
    cabeca = '<div class="desc-portal"><p class="small muted">Descrição no portal</p>'
    aviso = f'<p class="small muted desc-aviso">{_e(AVISO_TRUNCADO)}</p>'
    if n_itens_da_desc(desc) > 1:
        itens, extra = itens_da_descricao(desc)
        cortou = False
        lis = []
        for item in itens:
            corte = not do_pncp and item_truncado(item)
            cortou = cortou or corte
            lis.append(f"<li>{_e(fechar_com_reticencias(item) if corte else item)}</li>")
        mais = (
            f'<p class="small muted desc-mais">e mais {extra} itens</p>' if extra else ""
        )
        return (
            f'{cabeca}<ul class="small desc-itens">{"".join(lis)}</ul>{mais}'
            f'{aviso if cortou else ""}</div>'
        )
    cortou = not do_pncp and item_truncado(desc)
    texto = fechar_com_reticencias(desc) if cortou else desc
    botao = (
        '<button type="button" class="desc-toggle" aria-expanded="false">'
        "Ver descrição completa"
        "</button>"
        if len(texto) > _LIMITE_DESC_CURTA
        else ""
    )
    return (
        f'{cabeca}<p class="small desc-texto">{_e(texto)}</p>'
        f'{aviso if cortou else ""}{botao}</div>'
    )


def objeto_pncp_do_pagamento(pag, alerta, pncp):
    """Objeto do processo ligado no PNCP para este pagamento, ou vazio."""
    pid = str((alerta or {}).get("pagamento_id") or (pag or {}).get("id") or "")
    return (pncp or {}).get(pid) or ""


def html_objeto_pncp(objeto, desc_mostrada):
    """Bloco 'Objeto completo no contrato (PNCP)'; vazio se não há objeto ou já é o texto da descrição."""
    objeto = re.sub(r"\s+", " ", objeto or "").strip()
    if not objeto or objeto == re.sub(r"\s+", " ", desc_mostrada or "").strip():
        return ""
    return (
        '<div class="objeto-pncp">'
        f'<p class="small muted">{_e(ROTULO_OBJETO_PNCP)}</p>'
        f'<p class="objeto-texto">{_e(objeto_legivel(objeto))}</p>'
        "</div>"
    )


_MIUDAS = {
    "de", "da", "do", "das", "dos", "e", "em", "na", "no", "nas", "nos",
    "para", "com", "a", "o", "ao", "aos", "por",
}
_SIGLAS = {
    "ltda": "LTDA",
    "ltda.": "LTDA",
    "s/a": "S/A",
    "s.a": "S.A.",
    "s.a.": "S.A.",
    "sa": "S.A.",
    "me": "ME",
    "epp": "EPP",
    "eireli": "EIRELI",
    "mei": "MEI",
    "cnpj": "CNPJ",
    "cpf": "CPF",
    "sp": "SP",
    "rj": "RJ",
    "mg": "MG",
    "spe": "SPE",
    "ong": "ONG",
    "onu": "ONU",
    "ue": "UE",
    "eu": "EU",
    "puc": "PUC",
    "usp": "USP",
    "unicamp": "UNICAMP",
    "unesp": "UNESP",
    "ufrj": "UFRJ",
    "ufmg": "UFMG",
    "ibge": "IBGE",
    "inss": "INSS",
    "fgts": "FGTS",
    "pis": "PIS",
    "cofins": "COFINS",
    "icms": "ICMS",
    "iss": "ISS",
    "tce": "TCE",
    "tcu": "TCU",
    "stf": "STF",
    "stj": "STJ",
    "trf": "TRF",
    "mpf": "MPF",
    "mpe": "MPE",
    "sus": "SUS",
    "samu": "SAMU",
    "cras": "CRAS",
    "creas": "CREAS",
    "iprev": "IPREV",
}
_ACENTOS = {
    "consorcio": "Consórcio",
    "consorcios": "Consórcios",
    "saude": "Saúde",
    "servicos": "Serviços",
    "servico": "Serviço",
    "construcao": "Construção",
    "construcoes": "Construções",
    "iluminacao": "Iluminação",
    "producoes": "Produções",
    "producao": "Produção",
    "telecomunicacoes": "Telecomunicações",
    "informatica": "Informática",
    "comercio": "Comércio",
    "farmaceuticos": "Farmacêuticos",
    "farmaceutico": "Farmacêutico",
    "quimicos": "Químicos",
    "quimico": "Químico",
    "reabilitacao": "Reabilitação",
    "administracao": "Administração",
    "proprios": "Próprios",
    "proprio": "Próprio",
    "solucoes": "Soluções",
    "solucao": "Solução",
    "comunicacoes": "Comunicações",
    "nutricao": "Nutrição",
    "clinica": "Clínica",
    "cinematograficas": "Cinematográficas",
    "temporarias": "Temporárias",
    "representacoes": "Representações",
    "lapis": "Lápis",
    "estudios": "Estúdios",
    "estudio": "Estúdio",
}


def _sem_acento(texto):
    import unicodedata

    return "".join(
        c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn"
    ).lower()


def _palavra_titulo(parte, i, cidade):
    bruto = parte or ""
    if not bruto:
        return ""
    baixo = bruto.lower()
    chave = "".join(c for c in _sem_acento(bruto) if c.isalnum() or c in "./")
    if cidade:
        ck = _sem_acento(cidade)
        bk = _sem_acento(bruto)
        if bk == ck:
            return cidade
        if bk == ck + "s":
            return cidade + "s"
    if i and baixo in _MIUDAS:
        return baixo
    if baixo in _SIGLAS or chave in _SIGLAS:
        return _SIGLAS.get(baixo) or _SIGLAS[chave]
    if chave in _ACENTOS:
        return _ACENTOS[chave]
    # Int., Reg. etc. em title case — só a whitelist fica em caixa alta
    return baixo[:1].upper() + baixo[1:]


def titulo_nome(texto, cidade=None):
    """Nome de exibição. O pedido de LAI e os dados brutos guardam a grafia do portal."""
    saida = []
    for i, parte in enumerate((texto or "").split()):
        if "&" in parte or "/" in parte:
            pedacos = []
            buf = ""
            for ch in parte:
                if ch in "&/":
                    pedacos.append(_palavra_titulo(buf, i, cidade))
                    pedacos.append(ch)
                    buf = ""
                else:
                    buf += ch
            if buf:
                pedacos.append(_palavra_titulo(buf, i, cidade))
            saida.append("".join(pedacos))
        else:
            saida.append(_palavra_titulo(parte, i, cidade))
    return " ".join(p for p in saida if p)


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


def _mesmo_pagamento(alerta, itens):
    pid = alerta.get("pagamento_id")
    grupo = [a for a in (itens or []) if a.get("pagamento_id") == pid]
    grupo.sort(key=lambda a: (-int(a.get("severidade") or 0), str(a.get("id") or "")))
    return grupo or [alerta]


_LIMITE_LIGADOS = 6
_SETA_SVG = (
    '<svg class="seta" width="16" height="16" viewBox="0 0 16 16" '
    'aria-hidden="true" focusable="false">'
    '<path d="M3 8h9M8.5 4.5 12 8l-3.5 3.5" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def _meta_card(empresa, data):
    """Empresa numa linha, data (nowrap) na seguinte — sem ponto solto na quebra."""
    emp = str(empresa or "").strip()
    dt = str(data or "").strip()
    if not emp and not dt:
        return ""
    if not dt:
        return f'<span class="meta-emp">{_e(emp)}</span>'
    if not emp:
        return f'<span class="meta-data">{_e(dt)}</span>'
    return (
        f'<span class="meta-emp">{_e(emp)}</span>'
        f'<span class="meta-data">{_e(dt)}</span>'
    )


_ITENS_NO_OLHO = re.compile(r"\s·\s(\d+ itens)\s*$")


def _cartao_html(*, href, olho, titulo, valor, meta, ir):
    """Mesma anatomia de `cartao()` em assets/lib.js (article.ficha + a.go)."""
    rotulo = str(ir or "Ver").replace(" →", "").replace("→", "").strip() or "Ver"
    nome = str(titulo or "").strip()
    aria = _e(f"{rotulo}: {nome}")
    achado = _ITENS_NO_OLHO.search(str(olho or ""))
    itens_compacto = f'<p class="itens-compacto">{_e(achado.group(1))}</p>' if achado else ""
    return (
        f'<article class="ficha">'
        f'<div class="ficha-corpo">'
        f'<p class="olho">{_e(olho)}</p>'
        f"{itens_compacto}"
        f'<p class="nome">{_e(nome)}</p>'
        f'<p class="preco">{_e(valor)}</p>'
        f'<p class="meta">{meta}</p>'
        f"</div>"
        f'<a class="go" href="{_e(href)}" aria-label="{aria}">'
        f"{_e(rotulo)} {_SETA_SVG}</a></article>"
    )


def _doc_igual(a, b):
    return (str(a or "").strip()) == (str(b or "").strip()) and bool(str(a or "").strip())


def pagamentos_relacionados(pag, por_id):
    """Outros pagamentos com vínculo real ao atual.

    1. Mesmo empenho ou mesmo processo, na mesma empresa (parcelas do contrato).
    2. Se não houver, outros pagamentos da mesma empresa com o mesmo objeto.

    Devolve None quando não há vínculo, ou um dict com modo, outros, total_n e total_bruto.
    """
    if not pag or not por_id:
        return None
    pid = pag.get("id")
    doc = str(pag.get("docId") or "").strip()
    if not doc or pid is None:
        return None
    emp = int(pag.get("empenho") or 0)
    proc = str(pag.get("proc") or "").strip()
    desc = str(pag.get("desc") or "").strip()

    def _candidatos(pred):
        saida = []
        for outro in por_id.values():
            if outro.get("id") == pid:
                continue
            if not _doc_igual(doc, outro.get("docId")):
                continue
            if pred(outro):
                saida.append(outro)
        return saida

    outros = []
    modo = None
    if emp or proc:
        outros = _candidatos(
            lambda o: (emp and int(o.get("empenho") or 0) == emp)
            or (proc and str(o.get("proc") or "").strip() == proc)
        )
        if outros:
            modo = "contrato"
    if not modo and desc:
        outros = _candidatos(lambda o: str(o.get("desc") or "").strip() == desc)
        if outros:
            modo = "empresa"
    if not modo:
        return None

    outros.sort(key=lambda o: (-int(o.get("data") or 0), -int(o.get("bruto") or 0), str(o.get("id"))))
    total_bruto = int(pag.get("bruto") or 0) + sum(int(o.get("bruto") or 0) for o in outros)
    return {
        "modo": modo,
        "outros": outros,
        "total_n": 1 + len(outros),
        "total_bruto": total_bruto,
    }


def _nivel(sev, faixas):
    alta = int((faixas or {}).get("alta", 70))
    media = int((faixas or {}).get("media", 45))
    sev = int(sev or 0)
    if sev >= alta:
        return "Atenção alta", "terra"
    if sev >= media:
        return "Atenção média", "ocre"
    return "Atenção baixa", "slate"


def _data_extenso(data):
    s = str(data or "")
    if len(s) < 8:
        return data_br(data)
    dia = int(s[6:8])
    mes = _MESES[int(s[4:6])]
    ano = s[0:4]
    return f"{dia} de {mes} de {ano}"


def _status_visivel(status):
    """Só quando há pedido ou resposta registrada — não o padrão vazio."""
    st = (status or {}).get("status") or "em_aberto"
    nota = (status or {}).get("nota") or ""
    if st != "em_aberto" or nota:
        return True
    return False


MARCA = "Holofote Público"


def titulo_marca(cfg):
    nome = (cfg or {}).get("nome") or ""
    return f"{MARCA} · {nome}".strip(" ·")


def titulo_pagina(titulo_gasto, cfg):
    return f"{titulo_gasto} — No holofote"


def render_alerta(alerta, ctx):
    """HTML completo. Oito blocos. Sem método, sem 'caso', sem 'fraude'."""
    cfg = ctx["cfg"]
    pag = ctx.get("pag") or {}
    status = ctx.get("status") or {"status": "em_aberto"}
    grupo = ctx.get("grupo") or [alerta]
    faixas = ctx.get("faixas") or {"alta": 70, "media": 45}
    cidade = cfg.get("nome") or ""
    titulo = ctx.get("titulo_gasto") or titulo_nome(alerta.get("nome"), cidade) or "Pagamento"
    descricao = resumo_og(alerta, cfg, titulo=titulo, pag=pag)
    pid = alerta.get("pagamento_id") or pag.get("id") or ""
    caminho = caminho_gasto(pid)
    site = ((cfg.get("site") or {}).get("url") or "").rstrip("/")
    og_url = f"{site}/{caminho}" if site else ""
    lai = cfg.get("lai") or {}
    canal = lai.get("canal") or "e-SIC da prefeitura"
    url_canal = (lai.get("url") or "").strip()
    portal = cfg.get("portal") or {}
    selo = ROTULOS.get(status.get("status"), status.get("status") or "Pedido em aberto")
    nota = status.get("nota") or ""
    fonte = status.get("fonte") or ""
    quando_status = status.get("data") or ""
    if quando_status and len(quando_status) == 10:
        quando_status = f"{quando_status[8:10]}/{quando_status[5:7]}/{quando_status[0:4]}"
    doc = alerta.get("doc") or pag.get("docId") or ""
    ano_alerta = int(str(alerta.get("data") or "0")[:4] or 0)
    sufixo_ano = ""
    if ano_alerta and ano_alerta != int((ctx.get("cfg") or {}).get("exercicio") or 0):
        sufixo_ano = f"&ano={ano_alerta}"
    pagamento_href = f"pagamento.html?id={pid}&de=holofote{sufixo_ano}" if pid != "" else ""
    empresa_href = f"empresa.html?id={doc}&de=holofote{sufixo_ano}" if doc else ""
    if url_canal:
        botao_canal = (
            f'<a class="btn ghost" href="{_e(url_canal)}" target="_blank" rel="noopener">{_e(canal)}</a>'
        )
        aviso_canal = ""
    else:
        botao_canal = ""
        aviso_canal = (
            '<p class="small muted">O canal oficial de e-SIC não está na configuração '
            "deste município. O texto abaixo já pode ser copiado.</p>"
        )
    link_fonte = f' <a href="{_e(fonte)}" rel="noopener">Fonte da explicação</a>' if fonte else ""
    quando_st = f"{_e(quando_status)}. " if quando_status else ""
    mostra_status = _status_visivel(status)
    nivel, ponto = _nivel(alerta.get("severidade"), faixas)
    meta_partes = [f'<span class="ponto {ponto}" aria-hidden="true"></span>{_e(nivel)}']
    if mostra_status:
        meta_partes.append(
            f'<span class="ponto slate" aria-hidden="true"></span>{_e(selo)}'
        )
    meta_html = " · ".join(meta_partes)
    nota_html = ""
    if mostra_status and (nota or fonte or quando_status):
        nota_html = f'<p class="small" id="nota-status">{quando_st}{_e(nota)}{link_fonte}</p>'

    url_portal = (portal.get("url") or "").strip()
    nome_portal = portal.get("nome") or "portal da transparência"
    cadastro = None
    for item in grupo:
        cadastro = fonte_cadastro(item)
        if cadastro:
            break
    if cadastro:
        origem_txt = _e(cadastro)
        if url_portal:
            origem_txt += (
                f' O pagamento está no <a href="{_e(url_portal)}" rel="noopener">'
                f"{_e(nome_portal)}</a>."
            )
        else:
            origem_txt += f" O pagamento está no {_e(nome_portal)}."
    elif url_portal:
        origem_txt = (
            "Apontado pela análise da IA do Holofote. O pagamento está no "
            f'<a href="{_e(url_portal)}" rel="noopener">{_e(nome_portal)}</a>.'
        )
    else:
        origem_txt = (
            "Apontado pela análise da IA do Holofote. "
            f"O pagamento está no {_e(nome_portal)}."
        )

    fatos_origem = []
    if pag.get("mod"):
        fatos_origem.append(("Contratação publicada", _rotulo_contratacao(pag.get("mod"))))
    if pag.get("proc"):
        fatos_origem.append(("Processo", pag.get("proc")))
    if pag.get("empenho") or alerta.get("empenho"):
        fatos_origem.append(("Empenho", pag.get("empenho") or alerta.get("empenho")))
    fatos_dl = "".join(
        f"<dt>{_e(k)}</dt><dd>{_e(v)}</dd>" for k, v in fatos_origem if v not in (None, "", 0, "0")
    )

    desc_original = ctx.get("desc_portal") or descricao_portal(
        pag, alerta, ctx.get("pncp")
    )
    tipo = tipo_gasto(pag.get("nat"), desc_original or "", pag.get("area"))
    bruto = alerta.get("valor") if alerta.get("valor") is not None else pag.get("bruto")
    descontos = pag.get("descontos")
    liquido = pag.get("liquido")
    quanto_extra = ""
    if descontos not in (None, "", 0) and liquido not in (None,):
        quanto_extra = (
            f'<p class="small muted">Valor do pagamento. Descontos de {_e(reais(descontos))}. '
            f"Chegou na conta {_e(reais(liquido))}.</p>"
        )
    quando_txt = _data_extenso(alerta.get("data") or pag.get("data"))
    quando_detalhe = f"Pagamento do exercício de {ano_alerta}." if ano_alerta else ""
    if pag.get("empenho") or alerta.get("empenho"):
        quando_detalhe += f" Empenho {_e(pag.get('empenho') or alerta.get('empenho'))}."
    if pag.get("proc"):
        quando_detalhe += f" Processo {_e(pag.get('proc'))}."

    porques = paragrafos_porque(alerta, pag, titulo, grupo)
    porque_html = "".join(f"<p>{_e(p)}</p>" for p in porques)
    objeto_pncp = objeto_pncp_do_pagamento(pag, alerta, ctx.get("pncp"))
    desc_html = html_descricao_portal(
        desc_original, do_pncp=bool(objeto_pncp) and objeto_pncp == desc_original
    ) + html_objeto_pncp(objeto_pncp, desc_original)

    status_bloco = ""
    if mostra_status:
        status_bloco = (
            f'<p class="meta" id="meta-status"><span class="ponto slate" aria-hidden="true"></span>'
            f"{_e(selo)}"
            f"{('. ' + _e(nota)) if nota else '. Ainda não há resposta registrada aqui.' if (status or {}).get('status') == 'em_aberto' else ''}"
            f"</p>"
        )
    else:
        status_bloco = (
            '<p class="meta muted">Ainda não há pedido ou resposta registrada aqui.</p>'
        )

    # Pagamentos ligados: empenho/processo da mesma empresa, ou mesmo objeto.
    por_id = ctx.get("por_pagamento") or {}
    relacionados = pagamentos_relacionados(pag, por_id)
    bloco_ligados = ""
    if relacionados:
        modo = relacionados["modo"]
        if modo == "contrato":
            olho_bloco = "Outros pagamentos deste contrato"
            explicacao = (
                f"Mesmo contrato: {relacionados['total_n']} pagamentos, "
                f"{reais(relacionados['total_bruto'])} no total."
            )
        else:
            olho_bloco = "Outros pagamentos desta empresa"
            explicacao = (
                f"Mesma empresa e objeto: {relacionados['total_n']} pagamentos, "
                f"{reais(relacionados['total_bruto'])} no total."
            )
        cards_pag = []
        for outro in relacionados["outros"][:_LIMITE_LIGADOS]:
            outro_id = outro.get("id")
            nome_card = titulo_do_gasto(
                cfg,
                outro_id,
                outro.get("desc") or "",
                doc=ctx.get("titulos_doc"),
                raiz=ctx.get("raiz"),
            )
            quem_card = titulo_nome(outro.get("fav") or "", cidade)
            quando_card = data_br(outro.get("data"))
            ano_o = int(str(outro.get("data") or "0")[:4] or 0)
            suf = ""
            if ano_o and ano_o != int((cfg or {}).get("exercicio") or 0):
                suf = f"&ano={ano_o}"
            href = f"pagamento.html?id={outro_id}&de=holofote{suf}"
            olho_card = olho_com_itens(
                tipo_gasto(
                    outro.get("nat") or "",
                    outro.get("desc") or "",
                    outro.get("area") or "",
                ),
                outro.get("desc") or "",
            )
            cards_pag.append(
                _cartao_html(
                    href=href,
                    olho=olho_card,
                    titulo=nome_card,
                    valor=reais(outro.get("bruto")),
                    meta=_meta_card(quem_card, quando_card),
                    ir="Ver pagamento",
                )
            )
        bloco_ligados = f"""
<section class="bloco" id="pagamentos-ligados">
  <p class="olho">{_e(olho_bloco)}</p>
  <p class="muted">{_e(explicacao)}</p>
  <div class="lista-cards">{"".join(cards_pag)}</div>
</section>"""

    doc_fmt = formatar_doc(doc) if doc else ""
    metas = [
        f'<meta name="description" content="{_e(descricao)}">',
        '<meta property="og:type" content="article">',
        f'<meta property="og:title" content="{_e(titulo_pagina(titulo, cfg))}">',
        f'<meta property="og:description" content="{_e(descricao)}">',
        '<meta property="og:locale" content="pt_BR">',
        '<meta name="twitter:card" content="summary">',
        f'<meta name="twitter:title" content="{_e(titulo_pagina(titulo, cfg))}">',
        f'<meta name="twitter:description" content="{_e(descricao)}">',
    ]
    if og_url:
        metas.append(f'<meta property="og:url" content="{_e(og_url)}">')
        metas.append(f'<link rel="canonical" href="{_e(og_url)}">')

    pagina = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">{_FAVICON}
<base href="/"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(titulo_pagina(titulo, cfg))}</title>
{chr(10).join(metas)}
<link rel="stylesheet" href="assets/app.css"></head><body>
<main id="main" class="wrap gasto" data-pagamento="{_e(pid)}" data-ano="{_e(ano_alerta) if ano_alerta else ""}">
<nav class="crumbs" aria-label="Caminho"><a href="index.html">Início</a><span class="sep">›</span><a href="atencao.html">No holofote</a><span class="sep">›</span><b>Este gasto</b></nav>

<section class="bloco" id="o-que">
  <p class="olho">{_e(olho_com_itens(tipo, desc_original or ""))}</p>
  <h1 class="display">{_e(titulo)}</h1>
  <p class="meta">{meta_html}</p>
  {nota_html}
  <div style="margin-top:var(--s-2)">{desc_html}</div>
</section>

<section class="bloco" id="quanto">
  <p class="olho">Quanto</p>
  <p class="big num ap-valor">{_e(reais(bruto))}</p>
  {quanto_extra}
</section>

<section class="bloco" id="quem">
  <p class="olho">Quem</p>
  <h2>{_e(titulo_nome(alerta.get("nome") or pag.get("fav") or "—", cidade))}</h2>
  <p class="small muted">{_e(doc_fmt)}</p>
  <p class="acoes">{f'<a class="btn ghost" href="{_e(empresa_href)}">Ver quem recebeu</a>' if empresa_href else ""}{f'<a class="btn ghost" href="{_e(pagamento_href)}">Ver o pagamento</a>' if pagamento_href else ""}</p>
</section>

<section class="bloco" id="quando">
  <p class="olho">Quando</p>
  <h2>{_e(quando_txt)}</h2>
  <p class="small muted">{quando_detalhe}</p>
</section>

<section class="bloco" id="porque">
  <p class="olho">Por que merece explicação</p>
  {porque_html}
</section>

<section class="bloco" id="origem">
  <p class="olho">De onde vem o dado</p>
  <p>{origem_txt}</p>
  {f'<dl class="fatos">{fatos_dl}</dl>' if fatos_dl else ""}
</section>

<section class="bloco" id="pedido-lai">
  <p class="olho">O que fazer</p>
  {status_bloco}
  <h2 style="margin-top:var(--s-3)">Pedir explicação</h2>
  <p>Texto da Lei 12.527/2011, pronto para colar no e-SIC. O site não pede nem guarda nome, e-mail ou CPF.</p>
  {aviso_canal}
  <textarea id="pedido" class="pedido" aria-label="Texto do pedido de acesso à informação">{_e(ctx.get("pedido") or "")}</textarea>
  <div class="acoes"><button class="btn" type="button" id="copiar">Copiar pedido</button>{botao_canal}<button class="btn ghost" type="button" id="compartilhar">Compartilhar</button></div>
  <p class="small" id="aviso-copia" role="status" hidden></p>
  <p class="small" id="prazo">{_e(PRAZO)}</p>
  <label class="small muted" for="link">Link desta página</label>
  <input class="campo" id="link" type="text" readonly value="">
  <p class="small" id="aviso-link" role="status" hidden></p>
</section>

{bloco_ligados}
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
    from .saida import pasta_dados

    dados = pasta_dados(raiz, cfg)
    atual = str(cfg.get("exercicio") or "")
    pares = []
    if (dados / "alertas.json").is_file():
        pares.append((dados / "alertas.json", dados / "pag.json"))
    anos = dados / "anos"
    if anos.is_dir():
        for pasta in sorted(p for p in anos.iterdir() if p.is_dir()):
            if pasta.name == atual:
                continue
            alerta = pasta / "alertas.json"
            if alerta.is_file():
                pares.append((alerta, pasta / "pag.json"))
    return pares


def gerar(raiz, cfg):
    """Grava gastos/<pagamento>.html e redirects em alertas/<id>.html.

    A URL pública é neutra. O endereço antigo só redireciona. Não consulta a rede.
    """
    from .titulos import carregar as carregar_titulos

    from .saida import pasta_dados, raiz_publicacao

    raiz = Path(raiz)
    pub = raiz_publicacao(raiz, cfg)
    overrides = ler(caminho_municipio(raiz, cfg))
    pasta_alertas = pub / "alertas"
    pasta_gastos = pub / "gastos"
    pasta_alertas.mkdir(parents=True, exist_ok=True)
    pasta_gastos.mkdir(parents=True, exist_ok=True)
    esperados_alertas = set()
    esperados_gastos = set()
    titulos_rel = (cfg.get("ia") or {}).get("titulos") or "data/titulos_ia.json"
    titulos_path = Path(titulos_rel)
    if not titulos_path.is_absolute():
        candidato = pasta_dados(raiz, cfg) / Path(titulos_rel).name if str(titulos_rel).startswith("data/") else raiz / titulos_rel
        titulos_path = candidato if candidato.is_file() else (raiz / titulos_rel)
    titulos_doc = carregar_titulos(titulos_path)
    pncp = _indice_pncp(raiz, cfg)
    for caminho_alerta, caminho_pag in _pares_alertas(raiz, cfg):
        doc = _carregar_json(caminho_alerta)
        pag = _carregar_json(caminho_pag) if caminho_pag.is_file() else {"fields": [], "dicts": {}, "rows": []}
        itens = doc.get("itens") or []
        regras = doc.get("regras") or []
        faixas = doc.get("faixas") or {"alta": 70, "media": 45}
        por_id = indice_pagamentos(pag)
        feitos = set()
        for alerta in itens:
            nome = nome_arquivo(alerta["id"])
            esperados_alertas.add(nome)
            pid = alerta.get("pagamento_id")
            destino = caminho_gasto(pid)
            (pasta_alertas / nome).write_text(html_redirect(destino), encoding="utf-8")
            if pid in feitos:
                continue
            feitos.add(pid)
            gasto_nome = f"{pid}.html"
            esperados_gastos.add(gasto_nome)
            grupo = _mesmo_pagamento(alerta, itens)
            principal = grupo[0]
            pag_item = dict(por_id.get(principal.get("pagamento_id")) or {})
            desc_completa = descricao_portal(pag_item, principal, pncp)
            if desc_completa:
                pag_item["desc"] = desc_completa
            irmaos = _irmaos(principal, itens)
            status = overrides.get(principal["id"]) or {
                "status": "em_aberto", "data": "", "nota": "", "fonte": "",
            }
            desc = desc_completa or principal.get("descricao") or ""
            titulo = titulo_do_gasto(
                cfg, principal.get("pagamento_id"), desc, doc=titulos_doc, raiz=raiz
            )
            ctx = {
                "cfg": cfg,
                "regras": regras,
                "pag": pag_item,
                "irmaos": irmaos,
                "grupo": grupo,
                "status": status,
                "pedido": pedido(principal, pag_item, cfg, titulo=titulo),
                "faixas": faixas,
                "titulo_gasto": titulo,
                "titulos_doc": titulos_doc,
                "por_pagamento": por_id,
                "raiz": raiz,
                "pncp": pncp,
                "desc_portal": desc_completa,
            }
            (pasta_gastos / gasto_nome).write_text(
                render_alerta(principal, ctx), encoding="utf-8"
            )
    doc_atual = _carregar_json(pasta_dados(raiz, cfg) / "alertas.json")
    gravar_site(raiz, [a["id"] for a in (doc_atual.get("itens") or [])], overrides, cfg)
    for antigo in pasta_alertas.glob("*.html"):
        if antigo.name not in esperados_alertas:
            antigo.unlink()
    for antigo in pasta_gastos.glob("*.html"):
        if antigo.name not in esperados_gastos:
            antigo.unlink()
    return len(esperados_gastos)


def main(argv=None):
    import sys

    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        raise SystemExit("Uso: python3 -m pipeline.paginas municipios/<cidade>.json")
    from .run import RAIZ, carregar_config

    cfg = carregar_config(argv[0])
    n = gerar(RAIZ, cfg)
    print(f"{n} páginas em gastos/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
