"""Compara a prefeitura com as vizinhas listadas na config, usando o TCE-SP.

O SMARAPD continua sendo a fonte dos pagamentos do município. O TCE só entra
aqui. Nada de nome de cidade neste arquivo: a lista vem de cfg['comparacao'].
"""
import re
import statistics
from collections import defaultdict

from pipeline.adaptadores.registro import descobrir
from pipeline.adaptadores.tce_sp import resumo_mensal
from pipeline.alertas import _alerta, _excluir_nome, reais
from pipeline.funcoes import dobrar
from pipeline.unidade import faixa_unidade, ler_rotulos, medida, preco_efetivo

PADRAO = {
    "acima_da_regiao": {
        "multiplicador": 2.5,
        "min_cidades": 3,
        "min_pagamentos": 3,
        "min_centavos": 2000000,
        "similaridade_minima": 0.25,
        "max_pagamentos_vizinhos": 80,
        "severidade_base": 58,
    },
    "preco_unitario_regiao": {
        "multiplicador": 2.5,
        "min_cidades": 3,
        "confianca_minima": "media",
        "severidade_base": 62,
    },
    "fornecedor_exclusivo": {
        "min_centavos": 50000000,
        "severidade_base": 74,
        "severidade_consorcio": 44,
        "consorcio_nomes": ["consorcio"],
        "consorcio_naturezas": ["consorcio", "2143"],
    },
}

AVISO_COMPARACAO = (
    "A comparação é pelo valor do pagamento, não pelo preço de cada unidade. "
    "Contratos parecidos podem ter tamanhos diferentes."
)
# Começo de texto que não é compra do objeto (devolução, reconhecimento de dívida).
BLOQUEIO_INICIO = (
    "restituicao",
    "devolucao",
    "reserva originaria",
    "reconhecimento de divida",
)
# Palavra antes do padrão: o objeto é outro (filtro de combustível, uniforme da vigilância).
BLOQUEIO_ANTES = (
    "filtro",
    "trator",
    "inseticida",
    "uniforme",
    "aluguel de imovel",
    "locacao de imovel",
    "manutencao",
    "bloco",
    "bicombust",
)
PARADA = set(
    "de do da dos das em no na nos nas por para com sem ao a o os as um uma e ou "
    "que se ate durante referente conforme outras outro outros item pago pagamento "
    "despesa despesas contratacao empresa especializada prestacao servico servicos "
    "fornecimento aquisicao municipio exercicio tipo".split()
)


def _regras(cfg):
    base = {k: dict(v) for k, v in PADRAO.items()}
    custom = ((cfg.get("comparacao") or {}).get("regras") or {})
    for chave, valor in custom.items():
        if chave in base and isinstance(valor, dict):
            base[chave].update(valor)
    return base


def _mediana(valores):
    return int(statistics.median(valores))


def _bate(texto, padroes):
    """O padrão precisa abrir o objeto, no começo do texto. Devolve (padrão, índice)."""
    t = dobrar(texto or "")[:180]
    if not t or any(t.startswith(b) for b in BLOQUEIO_INICIO):
        return None
    melhor = None
    for bruto in padroes:
        p = dobrar(bruto)
        if len(p) < 4:
            continue
        inicio = 0
        while inicio < 120:
            i = t.find(p, inicio)
            if i < 0 or i > 110:
                break
            antes = t[i - 1] if i else " "
            if antes.isalnum():
                inicio = i + 1
                continue
            if any(d in t[:i] for d in BLOQUEIO_ANTES):
                inicio = i + 1
                continue
            if melhor is None or len(p) > len(melhor[0]):
                melhor = (p, i)
            break
    return melhor


def _nucleo(texto, indice, tamanho):
    t = dobrar(texto or "")[:180]
    fatia = t[max(0, indice - 36): indice + tamanho + 48]
    palavras = set()
    for w in re.findall(r"[a-z0-9]+", fatia):
        if len(w) <= 2 or w in PARADA:
            continue
        if w.endswith("s") and len(w) > 4:
            w = w[:-1]
        palavras.add(w)
    return palavras


def _sim(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def eh_consorcio(nome, natureza, rc):
    """Consórcio pelo nome ou pela natureza jurídica. As listas vêm da config."""
    nomes = [dobrar(p) for p in (rc.get("consorcio_nomes") or []) if dobrar(p)]
    naturezas = [dobrar(p) for p in (rc.get("consorcio_naturezas") or []) if dobrar(p)]
    texto_nome = dobrar(nome)
    texto_nat = dobrar(natureza)
    if any(p in texto_nome for p in nomes):
        return True
    return bool(texto_nat) and any(p in texto_nat for p in naturezas)


def alerta_exclusivo(nome, centavos, rotulo, consorcio, rc):
    """Severidade e frase. Consórcio cai: a exclusividade dele é esperada."""
    if consorcio:
        sev = int(rc.get("severidade_consorcio", 44))
        porque = (
            f"{nome} recebeu {reais(centavos)} desta prefeitura e não aparece nas outras da {rotulo}. "
            f"É um consórcio, em geral criado para um contrato específico, então a exclusividade é esperada. "
            f"Fica registrado como informação, não como o alerta de uma empresa que só recebe daqui."
        )
    else:
        sev = int(rc.get("severidade_base", 74))
        porque = (
            f"Merece explicação: {nome} recebeu {reais(centavos)} "
            f"desta prefeitura no período em que o TCE já publicou as vizinhas, "
            f"e não aparece em nenhuma outra prefeitura da {rotulo}. "
            f"Não é um consórcio. Pode ser um contrato local legítimo; o ponto é não haver comparação."
        )
    return sev, porque


def _cfg_comparacao(cfg, raiz):
    comp = cfg.get("comparacao") or {}
    if not comp.get("fonte"):
        return None
    adaptadores = descobrir()
    fn = adaptadores.get(comp["fonte"])
    if fn is None:
        raise SystemExit(f"Fonte de comparação \"{comp['fonte']}\" não está na pasta de adaptadores.")
    fonte = {
        "tipo": comp["fonte"],
        "base_url": comp.get("base_url"),
        "exercicios": comp.get("exercicios") or [cfg.get("exercicio")],
        "municipios": comp.get("municipios") or [],
        "orgao_contem": comp.get("orgao_contem") or "",
    }
    vista = dict(cfg)
    vista["fonte"] = fonte
    return fn, vista, raiz


def comparar(cfg, raiz, pagamentos_locais, mapa_cnpj=None):
    preparado = _cfg_comparacao(cfg, raiz)
    if preparado is None:
        return None, []
    fn, vista, raiz = preparado
    comp = cfg["comparacao"]
    regras = _regras(cfg)
    print("Comparação regional…", flush=True)
    vizinhos = fn(vista, raiz)
    slug_ref = comp.get("municipio") or cfg.get("id")
    nome_ref = cfg.get("nome")
    locais_tce = [p for p in vizinhos if p.get("municipio_slug") == slug_ref]
    outros = [p for p in vizinhos if p.get("municipio_slug") != slug_ref]
    meses_tce = resumo_mensal(vista, raiz, slug_ref, vista["fonte"].get("orgao_contem") or "")
    ate_mes = max((p["mes"] for p in locais_tce if p["mes"]), default=0)
    ate_ano = max((p["exercicio"] for p in locais_tce), default=int(cfg["exercicio"]))

    def no_recorte(p):
        if not p.get("data"):
            return False
        ano = int(str(p["data"])[:4])
        mes = int(str(p["data"])[4:6])
        if ano < ate_ano:
            return True
        return ano == ate_ano and mes <= ate_mes

    sm_orc = defaultdict(int)
    sm_tot = defaultdict(int)
    for p in pagamentos_locais:
        if not p.get("data"):
            continue
        mes = int(str(p["data"])[4:6])
        sm_tot[mes] += p["bruto"]
        if p["bucket"] != "extra":
            sm_orc[mes] += p["bruto"]

    meses = []
    for mes in range(1, 13):
        tce = meses_tce.get(mes) or {}
        meses.append({
            "mes": mes,
            "tcePago": tce.get("pago", 0),
            "tceEmpenhado": tce.get("empenhado", 0),
            "tceLiquidado": tce.get("liquidado", 0),
            "smarapdOrcamentario": sm_orc[mes],
            "smarapdTotal": sm_tot[mes],
        })

    # Frase igual entre cidades praticamente não existe. O match é um tipo
    # declarado na config, e só se a frase abre o objeto (não um item no fim
    # da nota, nem restituição). A comparação é o maior pagamento de cada
    # cidade. A semelhança é a sobreposição das palavras em volta do tipo.
    rc = regras["acima_da_regiao"]
    tipos = comp.get("tipos") or []
    por_pagamento = {}
    alertas = []
    n_comparaveis = 0
    resumo_tipos = []
    piso_sim = float(rc["similaridade_minima"])

    for tipo in tipos:
        padroes = tipo.get("padroes") or []
        if not padroes:
            continue
        por_cidade = defaultdict(list)
        for p in outros:
            if p["bruto"] <= 0:
                continue
            if _bate(p.get("descricao") or "", padroes):
                por_cidade[p["municipio"]].append(p)
        if len(por_cidade) < rc["min_cidades"]:
            continue
        maximos = {cidade: max(ps, key=lambda x: x["bruto"]) for cidade, ps in por_cidade.items()}
        nucleos = {}
        for cidade, item in maximos.items():
            bateu = _bate(item.get("descricao") or "", padroes)
            nucleos[cidade] = _nucleo(item.get("descricao") or "", bateu[1], len(bateu[0])) if bateu else set()
        mediana = _mediana([item["bruto"] for item in maximos.values()])
        teto = max(item["bruto"] for item in maximos.values())
        piso = min(item["bruto"] for item in maximos.values())
        if mediana <= 0:
            continue
        locais = []
        for p in pagamentos_locais:
            if p["bucket"] != "fornecedor" or p["bruto"] <= 0 or not no_recorte(p):
                continue
            bateu = _bate(p.get("descricao_busca") or p.get("descricao") or "", padroes)
            if not bateu:
                continue
            nucleo = _nucleo(p.get("descricao_busca") or p.get("descricao") or "", bateu[1], len(bateu[0]))
            sims = [_sim(nucleo, nucleos[c]) for c in nucleos]
            sim = statistics.median(sims) if sims else 0.0
            if sim < piso_sim:
                continue
            locais.append((p, sim))
        if not locais:
            continue
        n_comparaveis += 1
        principal, sim_principal = max(locais, key=lambda par: par[0]["bruto"])
        vezes = principal["bruto"] / mediana
        acima_principal = (
            principal["bruto"] >= rc["min_centavos"]
            and vezes >= rc["multiplicador"]
            and principal["bruto"] > teto
        )
        rotulo = tipo.get("rotulo") or tipo.get("id")
        for p, sim in locais:
            vezes_p = p["bruto"] / mediana
            acima = (
                p["bruto"] >= rc["min_centavos"]
                and vezes_p >= rc["multiplicador"]
                and p["bruto"] > teto
            )
            por_pagamento[str(p["id"])] = {
                "tipo": tipo.get("id"),
                "rotulo": rotulo,
                "similaridade": round(sim, 2),
                "mediana": mediana,
                "min": piso,
                "max": teto,
                "cidades": len(por_cidade),
                "vezes": round(vezes_p, 1),
                "acima": acima,
            }
        resumo_tipos.append({
            "id": tipo.get("id"),
            "rotulo": rotulo,
            "cidades": len(por_cidade),
            "similaridade": round(sim_principal, 2),
            "mediana": mediana,
            "min": piso,
            "max": teto,
            "local": principal["bruto"],
            "vezes": round(vezes, 1),
            "acima": acima_principal,
            "pagamentoId": principal["id"],
            "fornecedor": principal["nome"],
            "data": principal["data"],
            "descricao": (principal.get("descricao") or "")[:180],
        })
        if not acima_principal:
            continue
        sev = min(96, rc["severidade_base"] + int(min(vezes, 12)) * 3)
        porque = (
            f"Merece explicação: o maior pagamento de {rotulo} foi {reais(principal['bruto'])}. "
            f"Nas prefeituras vizinhas, o maior pagamento desse tipo fica entre {reais(piso)} e {reais(teto)}, "
            f"mediana {reais(mediana)}, em {len(por_cidade)} cidades. "
            f"Semelhança do texto em volta do objeto: {round(sim_principal * 100)}%."
        )
        alertas.append(_alerta("acima_da_regiao", sev, principal, porque))

    rc_un = regras["preco_unitario_regiao"]
    bloco_un = comp.get("unidades") or {}
    caminho_rotulos = bloco_un.get("rotulos") if isinstance(bloco_un, dict) else bloco_un
    rotulos_un = ler_rotulos(caminho_rotulos)
    resumo_unidades = []

    def _itens_unidade(pagamentos, local):
        achados = []
        for p in pagamentos:
            if p.get("bruto", 0) <= 0:
                continue
            if local and (p.get("bucket") != "fornecedor" or not no_recorte(p)):
                continue
            desc = p.get("descricao_busca") or p.get("descricao") or ""
            for tipo in tipos:
                padroes = tipo.get("padroes") or []
                if not padroes or not _bate(desc, padroes):
                    continue
                info = medida(desc, rotulos_un)
                preco = preco_efetivo(info, p["bruto"])
                if not info or not preco:
                    continue
                achados.append({
                    "local": local,
                    "cidade": nome_ref if local else p.get("municipio"),
                    "preco": preco,
                    "confianca": info.get("confianca"),
                    "unidade": info.get("unidade"),
                    "rotuloUnidade": info.get("rotulo") or info.get("unidade"),
                    "quantidade": info.get("quantidade"),
                    "origem": info.get("origem"),
                    "tipo": tipo.get("id"),
                    "rotulo": tipo.get("rotulo") or tipo.get("id"),
                    "pagamento": p,
                })
                break
        return achados

    itens_un = _itens_unidade(outros, False) + _itens_unidade(pagamentos_locais, True)
    chaves = {(i["tipo"], i["unidade"]) for i in itens_un}
    for tipo_id, unidade in sorted(chaves):
        grupo = [i for i in itens_un if i["tipo"] == tipo_id and i["unidade"] == unidade]
        faixa = faixa_unidade(grupo, rc_un)
        rotulo = grupo[0]["rotulo"]
        rotulo_un = grupo[0]["rotuloUnidade"]
        resumo_unidades.append({
            "tipo": tipo_id,
            "rotulo": rotulo,
            "unidade": unidade,
            "rotuloUnidade": rotulo_un,
            "cidades": faixa["cidades"],
            "mediana": faixa["mediana"],
            "min": faixa["min"],
            "max": faixa["max"],
            "local": faixa["local"],
            "n": len(grupo),
            "acima": faixa["acima"],
        })
        locais_grupo = [i for i in grupo if i["local"]]
        for item in locais_grupo:
            pid = str(item["pagamento"]["id"])
            entrada = por_pagamento.get(pid)
            if entrada is None:
                entrada = {"tipo": tipo_id, "rotulo": rotulo}
                por_pagamento[pid] = entrada
            acima_item = bool(
                faixa["acima"]
                and faixa["max"] is not None
                and item["preco"] > faixa["max"]
                and faixa["mediana"]
                and item["preco"] >= float(rc_un["multiplicador"]) * faixa["mediana"]
            )
            entrada.update({
                "precoUnitario": item["preco"],
                "unidade": unidade,
                "unidadeRotulo": rotulo_un,
                "unidadeCidades": faixa["cidades"],
                "unidadeMediana": faixa["mediana"],
                "unidadeMin": faixa["min"],
                "unidadeMax": faixa["max"],
                "unidadeAcima": acima_item,
            })
        if not faixa["acima"] or not locais_grupo:
            continue
        escolhido = max(locais_grupo, key=lambda i: i["preco"])
        vezes = (escolhido["preco"] / faixa["mediana"]) if faixa["mediana"] else 1
        sev = min(96, int(rc_un["severidade_base"]) + int(min(vezes, 12)) * 3)
        porque = (
            f"Merece explicação: o preço por {rotulo_un} de {rotulo} foi {reais(escolhido['preco'])}. "
            f"Nas prefeituras vizinhas com o mesmo objeto e a mesma unidade, o preço fica entre "
            f"{reais(faixa['min'])} e {reais(faixa['max'])}, mediana {reais(faixa['mediana'])}, "
            f"em {faixa['cidades']} cidades. "
            f"A comparação só entra quando a unidade e o objeto são os mesmos."
        )
        alertas.append(_alerta(
            "preco_unitario_regiao", sev, escolhido["pagamento"], porque, valor=escolhido["preco"],
        ))

    # fornecedores
    por_mun = defaultdict(lambda: defaultdict(int))
    nomes = {}
    for p in vizinhos:
        if not p["doc"] or p["bruto"] <= 0:
            continue
        por_mun[p["municipio_slug"]][p["doc"]] += p["bruto"]
        nomes[p["doc"]] = p["nome"]
    por_fornecedor = {}
    rc_ex = regras["fornecedor_exclusivo"]
    for p in pagamentos_locais:
        if p["bucket"] != "fornecedor" or not p["doc"] or not no_recorte(p) or p["bruto"] <= 0:
            continue
        atual = por_fornecedor.setdefault(p["doc"], {"nome": p["nome"], "paulinia": 0, "outros": [], "exclusivo": False})
        atual["paulinia"] += p["bruto"]
        if p["nome"]:
            atual["nome"] = p["nome"]
    for doc, atual in por_fornecedor.items():
        outros = []
        for cidade in comp.get("municipios") or []:
            slug = cidade["slug"] if isinstance(cidade, dict) else cidade
            if slug == slug_ref:
                continue
            valor = por_mun[slug].get(doc, 0)
            if valor > 0:
                nome = cidade.get("nome") if isinstance(cidade, dict) else slug
                outros.append({"municipio": nome, "bruto": valor})
        outros.sort(key=lambda x: -x["bruto"])
        atual["outros"] = outros[:8]
        atual["nCidades"] = len(outros)
        atual["exclusivo"] = (
            atual["paulinia"] >= rc_ex["min_centavos"]
            and not outros
            and not _excluir_nome(atual["nome"])
        )
    exclusivos = [d for d, a in por_fornecedor.items() if a["exclusivo"]]
    exclusivos.sort(key=lambda d: -por_fornecedor[d]["paulinia"])
    mapa_cnpj = mapa_cnpj or {}
    rotulo_regiao = comp.get("rotulo") or "região"
    for doc in exclusivos[:40]:
        atual = por_fornecedor[doc]
        ficha = mapa_cnpj.get(doc) or {}
        natureza = ficha.get("natureza") or ""
        consorcio = eh_consorcio(atual["nome"], natureza, rc_ex)
        atual["consorcio"] = consorcio
        amostra = next(p for p in pagamentos_locais if p["doc"] == doc and p["bucket"] == "fornecedor" and p["bruto"] > 0)
        sev, porque = alerta_exclusivo(atual["nome"], atual["paulinia"], rotulo_regiao, consorcio, rc_ex)
        alerta = _alerta("fornecedor_exclusivo", sev, amostra, porque, valor=atual["paulinia"])
        alerta["consorcio"] = consorcio
        alertas.append(alerta)

    por_area = defaultdict(lambda: {"n": 0, "acima": 0})
    for pid, info in por_pagamento.items():
        pag = next((p for p in pagamentos_locais if str(p["id"]) == pid), None)
        if not pag:
            continue
        bloco = por_area[pag["area_slug"]]
        bloco["n"] += 1
        if info.get("acima"):
            bloco["acima"] += 1
        if info.get("unidadeAcima"):
            bloco["acimaUnidade"] = bloco.get("acimaUnidade", 0) + 1

    ate = f"{ate_mes:02d}/{ate_ano}" if ate_mes else ""
    doc = {
        "habilitada": True,
        "rotulo": comp.get("rotulo") or "Região",
        "fonte": "TCE-SP, Portal da Transparência Municipal",
        "fonteUrl": (comp.get("base_url") or "https://transparencia.tce.sp.gov.br").rstrip("/"),
        "municipio": nome_ref,
        "ate": ate,
        "nComparaveis": n_comparaveis,
        "tipos": resumo_tipos,
        "nCidades": len(comp.get("municipios") or []),
        "avisoComparacao": AVISO_COMPARACAO,
        "precosUnitarios": resumo_unidades,
        "nota": (
            f"O TCE publica o que o município envia ao Audesp, em eventos de empenho, liquidação e pagamento. "
            f"O arquivo de {nome_ref} usado aqui vai até {ate} e foi o 'Despesa Detalhada' do portal. "
            f"O portal da prefeitura (SMARAPD) é outra base e chega a uma data mais recente. "
            f"Por isso os meses não fecham no centavo: muda o que entra (só a prefeitura, ou também câmara e previdência) "
            f"e muda o mês em que o evento aparece. A comparação de preço usa o valor do pagamento, "
            f"não uma conta por morador: são contratos parecidos, e a população só mudaria o sentido se a conta fosse o gasto total da área."
        ),
        "meses": meses,
        "porPagamento": por_pagamento,
        "porArea": por_area,
        "porFornecedor": por_fornecedor,
    }
    print(
        f"  comparáveis {n_comparaveis} · acima da região {sum(1 for a in alertas if a['regra']=='acima_da_regiao')} · "
        f"preço unitário {sum(1 for a in alertas if a['regra']=='preco_unitario_regiao')} · "
        f"exclusivos {len(exclusivos)}",
        flush=True,
    )
    return doc, alertas
