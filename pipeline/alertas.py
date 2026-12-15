"""Regras explicáveis. Cada alerta diz por que o pagamento merece uma explicação.

A linguagem é de pergunta, nunca de acusação. Limiares vêm da config do município;
o que faltar usa o padrão daqui.
"""
import math
import re
import statistics
from collections import defaultdict
from datetime import timedelta

from .feriados import nome_feriado
from .funcoes import dobrar
from .numeros import data_obj, digitos

PADRAO = {
    "faixas": {"alta": 70, "media": 45},
    "publicar_acima_de": 40,
    "max_por_regra": 40,
    "objeto_chamativo": {
        "habilitada": True,
        "severidade_base": 58,
        "grupos": [
            {"id": "natal", "rotulo": "decoração de Natal", "min_centavos": 800000,
             "padroes": ["natalin", "árvore de natal", "arvore de natal", "papai noel"],
             "excluir": ["natalidade", "pré-natal", "pre-natal", "neonatal", "prenatal"]},
            {"id": "show", "rotulo": "show ou apresentação artística", "min_centavos": 1500000,
             "padroes": ["show artístico", "show artistico", "\\bshows?\\b", "apresenta\\w{0,3}\\s+artístic", "apresenta\\w{0,3}\\s+artistic"],
             "excluir": ["showroom"]},
            {"id": "festa", "rotulo": "festa, buffet ou brinde", "min_centavos": 800000,
             "padroes": ["\\bbuffet\\b", "coffee break", "coquetel", "\\bbrindes?\\b", "lembrancinha", "festa junina", "\\bcarnaval\\b", "réveillon", "reveillon"],
             "excluir": ["pavilhão de eventos", "pavilhao de eventos"]},
            {"id": "estrutura", "rotulo": "palco, tenda, som ou painel para evento", "min_centavos": 8000000,
             "padroes": ["sobrepalco", "painel de led", "sonoriza", "locação de tenda", "locacao de tenda", "locação de palco", "locacao de palco", "tenda piramidal", "chapéu de bruxa", "chapeu de bruxa"],
             "excluir": []},
            {"id": "hospedagem", "rotulo": "hospedagem ou passagem", "min_centavos": 2000000,
             "padroes": ["hospedag", "\\bhotel\\b", "passagem aérea", "passagem aerea"],
             "excluir": []},
        ],
    },
    "acima_da_mediana": {
        "habilitada": True,
        "min_pares": 6,
        "multiplicador": 8,
        "min_centavos": 2000000,
        "mediana_maxima_centavos": 3000000,
        "severidade_base": 50,
        "excluir_se_objeto": True,
    },
    "fracionamento": {
        "habilitada": True,
        "limites_centavos": [6549211, 13098420],
        "margem": 0.2,
        "min_pagamentos": 3,
        "janela_dias": 120,
        "severidade_base": 64,
    },
    "dispensa_concentrada": {
        "habilitada": True,
        "valor_minimo_centavos": 500000000,
        "participacao_minima": 0.75,
        "min_pagamentos": 3,
        "severidade_base": 56,
        "excluir_nome": [
            "COMPANHIA PAULISTA", "FORCA E LUZ", "SANEAMENTO", "CORREIOS", "BANCO ",
            "CAIXA ECONOMICA", "TRIBUNAL", "MINISTERIO", "MINISTÉRIO", "SEGURO SOCIAL",
            "MUNICIPIO DE", "PREFEITURA", "UNIÃO", "UNIAO", "ESTADO DE SAO", "ESTADO DE SÃO",
            "FUNDO MUNICIPAL", "FUNDO ESTADUAL", "CAMARA MUNICIPAL", "CÂMARA MUNICIPAL",
            "PRODESP", "PROC.DADOS", "PROCESSAMENTO DE DADOS", "SERPRO",
            "TELEFONICA", "TELEFÔNICA", "VIVO S", "CLARO S", "TIM S",
        ],
    },
    "concentracao": {
        "habilitada": True,
        "participacao_minima": 0.05,
        "sem_disputa_minima": 0.7,
        "valor_minimo_centavos": 300000000,
        "severidade_base": 52,
    },
    "sem_processo": {
        "habilitada": True,
        "min_centavos": 4000000,
        "severidade_base": 46,
        "familias": ["dispensa", "inexigibilidade", "nao_informada"],
    },
    "fim_de_semana": {
        "habilitada": True,
        "min_centavos": 1000000,
        "severidade_base": 44,
    },
    "pico_dezembro": {
        "habilitada": True,
        "min_centavos": 15000000,
        "fator_diaria": 4,
        "severidade_base": 48,
        "ano_eleitoral_extra": 8,
    },
    "valor_repetido": {
        "habilitada": True,
        "min_centavos": 1500000,
        "min_pagamentos": 4,
        "janela_dias": 45,
        "severidade_base": 50,
    },
    "fornecedor_repentino": {
        "habilitada": True,
        "dias": 45,
        "min_centavos": 8000000,
        "severidade_base": 54,
    },
    "empresa_recente": {
        "habilitada": True,
        "meses": 18,
        "min_centavos": 10000000,
        "severidade_base": 60,
    },
    "mei_valor_alto": {
        "habilitada": True,
        "min_centavos": 8100000,
        "severidade_base": 66,
    },
    "cnae_incompativel": {
        "habilitada": True,
        "min_centavos": 5000000,
        "severidade_base": 58,
        "pares": [
            {"objeto": ["medicament", "farmac", "hospitalar"], "cnae_nao": ["5611", "5620", "9001", "9329", "8230"]},
            {"objeto": ["show artístico", "show artistico", "decoração natalina", "decoracao natalina"], "cnae_nao": ["4711", "4731", "8621", "8622"]},
        ],
    },
    "socios_em_comum": {
        "habilitada": True,
        "min_centavos_cada": 8000000,
        "max_empresas_por_socio": 4,
        "severidade_base": 57,
        "max_alertas": 12,
    },
    "mesmo_endereco": {
        "habilitada": True,
        "min_centavos_cada": 8000000,
        "min_empresas": 2,
        "max_empresas": 4,
        "severidade_base": 55,
        "max_alertas": 12,
    },
    "crescimento_repentino": {
        "habilitada": True,
        "multiplicador": 3,
        "min_centavos": 50000000,
        "min_anterior_centavos": 10000000,
        "severidade_base": 56,
    },
    "pico_pre_eleitoral": {
        "habilitada": True,
        "fator": 2.5,
        "min_centavos": 20000000,
        "min_outros_meses": 2,
        "severidade_base": 52,
    },
}

REGRAS_TEXTO = {
    "objeto_chamativo": ("Objeto que chama atenção", "A descrição fala de festa, show, decoração, brinde, hospedagem ou estrutura de evento, com valor acima do mínimo da regra."),
    "acima_da_mediana": ("Valor muito acima do usual", "O pagamento é várias vezes maior que a mediana de pagamentos com o mesmo tipo de descrição."),
    "fracionamento": ("Valores logo abaixo do limite de dispensa", "Vários pagamentos ao mesmo fornecedor, no mesmo tipo de despesa, ficam logo abaixo do limite em que a lei dispensa licitação."),
    "dispensa_concentrada": ("Quase tudo sem disputa", "A maior parte do que o fornecedor recebeu foi por dispensa ou inexigibilidade."),
    "concentracao": ("Fatia grande e sem disputa", "O fornecedor ficou com uma fatia relevante do que foi pago a empresas, e a maior parte disso foi sem disputa."),
    "sem_processo": ("Sem número de processo", "Pagamento de contratação direta sem o número do processo no portal."),
    "fim_de_semana": ("Data em fim de semana ou feriado", "A data publicada do pagamento cai em sábado, domingo ou feriado nacional."),
    "pico_dezembro": ("Pico no fim do ano", "Em dezembro este fornecedor recebeu bem mais, por dia, do que nos outros meses."),
    "valor_repetido": ("O mesmo valor, várias vezes seguidas", "O mesmo valor foi pago ao mesmo fornecedor várias vezes numa janela curta, por dispensa."),
    "fornecedor_repentino": ("Fornecedor que aparece no fim do período", "Não há pagamento anterior no ano e, perto do fim do período, o valor já é alto."),
    "empresa_recente": ("CNPJ aberto há pouco tempo", "A data de abertura do CNPJ na Receita é recente para o valor recebido."),
    "mei_valor_alto": ("MEI com valor alto", "O porte informado na Receita é MEI e o total recebido passa do limite de faturamento do MEI."),
    "cnae_incompativel": ("Atividade do CNPJ distante do objeto", "O CNAE principal do fornecedor não combina com o que foi pago."),
    "socios_em_comum": ("Sócio em comum", "Dois fornecedores que receberam valores altos têm o mesmo sócio na Receita."),
    "mesmo_endereco": ("Mesmo endereço", "Fornecedores diferentes, com valores altos, estão no mesmo endereço na Receita."),
    "ia_objeto": ("Leitura da descrição", "Uma leitura da descrição, feita por modelo de linguagem, achou o objeto pouco essencial para uma prefeitura ou o valor destoante do que o texto descreve."),
    "acima_da_regiao": ("Acima da faixa da região", "O pagamento fica acima da mediana e do maior valor de um objeto parecido nas prefeituras vizinhas, no recorte do TCE-SP."),
    "preco_unitario_regiao": ("Preço unitário acima da região", "O preço por unidade (o mesmo objeto e a mesma unidade) fica acima da mediana e do maior preço das prefeituras vizinhas."),
    "fornecedor_exclusivo": ("Fornecedor só desta prefeitura", "O fornecedor recebe um valor alto aqui e não aparece nas outras prefeituras da região. Consórcio criado para um contrato entra com severidade menor: a exclusividade é esperada."),
    "doou_para_campanha": ("Doou para campanha", "Quem doou para uma campanha no município também recebeu da prefeitura, ou é sócio de quem recebeu. O texto diz a confiança do cruzamento."),
    "servidor_socio": ("Servidor é sócio de fornecedor", "O nome completo de um servidor da folha é o mesmo de um sócio de fornecedor, e a empresa fica neste município."),
    "empresa_punida": ("Empresa punida recebeu", "O fornecedor consta no CEIS ou no CNEP com sanção vigente na data do pagamento."),
    "crescimento_repentino": ("Fornecedor que cresceu de repente", "O total recebido neste ano é várias vezes o do ano anterior, acima do mínimo da config."),
    "pico_pre_eleitoral": ("Pico nos meses antes da eleição", "Nos meses anteriores à eleição, o fornecedor recebeu bem mais por mês do que no resto do ano."),
}

# Cada regra pertence a uma camada. A estatística compara o pagamento com outros parecidos.
# Rótulos da tela. Camada nova sem rótulo aparece com o próprio id.
CAMADA_ROTULO = {
    "regra": "Regra",
    "estatistica": "Estatística",
    "regiao": "Região",
    "ia": "IA",
}
CAMADA = {
    "objeto_chamativo": "regra",
    "fracionamento": "regra",
    "dispensa_concentrada": "regra",
    "sem_processo": "regra",
    "fim_de_semana": "regra",
    "empresa_recente": "regra",
    "mei_valor_alto": "regra",
    "cnae_incompativel": "regra",
    "socios_em_comum": "regra",
    "mesmo_endereco": "regra",
    "acima_da_mediana": "estatistica",
    "concentracao": "estatistica",
    "pico_dezembro": "estatistica",
    "valor_repetido": "estatistica",
    "fornecedor_repentino": "estatistica",
    "ia_objeto": "ia",
    "acima_da_regiao": "regiao",
    "preco_unitario_regiao": "regiao",
    "fornecedor_exclusivo": "regiao",
    "doou_para_campanha": "regra",
    "servidor_socio": "regra",
    "empresa_punida": "regra",
    "crescimento_repentino": "estatistica",
    "pico_pre_eleitoral": "estatistica",
}


def _cfg(cfg):
    saida = {}
    for chave, valor in PADRAO.items():
        if isinstance(valor, dict):
            merged = dict(valor)
            merged.update((cfg.get("regras") or {}).get(chave) or {})
            saida[chave] = merged
        else:
            custom = (cfg.get("regras") or {}).get(chave, valor)
            saida[chave] = custom
    return saida


def reais(c):
    neg = c < 0
    n = abs(int(c))
    inteiro, frac = divmod(n, 100)
    texto = f"{inteiro:,}".replace(",", ".") + f",{frac:02d}"
    return ("−" if neg else "") + "R$ " + texto


def _cada_100(parte, todo):
    if not todo:
        return "R$ 0"
    v = parte / todo * 100
    if v >= 10:
        return f"R$ {v:.0f}".replace(".", ",")
    return f"R$ {v:.1f}".replace(".", ",")


def _sev(base, valor, piso):
    if piso <= 0:
        piso = 1
    extra = int(min(24, math.log10(max(valor, piso) / piso) * 12))
    return max(1, min(100, int(base) + max(0, extra)))


def _alerta(regra, sev, pag, porque, valor=None, pagamentos=None):
    ids = pagamentos or [pag["id"]]
    return {
        "id": f"{regra}-{pag['id']}",
        "regra": regra,
        "severidade": int(sev),
        "pagamento_id": pag["id"],
        "pagamentos": ids,
        "valor": int(valor if valor is not None else pag["bruto"]),
        "data": pag["data"],
        "doc": pag["doc"],
        "nome": pag["nome"],
        "descricao": (pag.get("descricao") or "")[:280],
        "porque": porque,
        "camada": CAMADA.get(regra, "regra"),
        "camadas": [CAMADA.get(regra, "regra")],
    }


def _excluir_nome(nome, lista=None):
    lista = lista if lista is not None else PADRAO["dispensa_concentrada"]["excluir_nome"]
    n = (nome or "").upper()
    return any(p.upper() in n for p in lista)


def _fornecedores(pagamentos):
    g = defaultdict(lambda: {"bruto": 0, "sem": 0, "n": 0, "nome": "", "doc": "", "pag": []})
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0:
            continue
        a = g[p["doc"]]
        a["bruto"] += p["bruto"]
        a["n"] += 1
        a["nome"] = p["nome"]
        a["doc"] = p["doc"]
        a["pag"].append(p)
        if p["familia"] in ("dispensa", "inexigibilidade"):
            a["sem"] += p["bruto"]
    return g


def regra_objeto(pagamentos, rc):
    if not rc.get("habilitada", True):
        return []
    compilados = []
    for g in rc["grupos"]:
        compilados.append((g, [re.compile(x, re.I) for x in g["padroes"]], [re.compile(x, re.I) for x in g.get("excluir") or []]))
    saida = []
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0:
            continue
        texto = p.get("descricao_busca") or p.get("descricao") or ""
        for g, positivos, negativos in compilados:
            if p["bruto"] < g["min_centavos"]:
                continue
            if any(n.search(texto) for n in negativos):
                continue
            if not any(rx.search(texto) for rx in positivos):
                continue
            sev = _sev(rc["severidade_base"] + 8, p["bruto"], g["min_centavos"])
            porque = (
                f"Merece explicação: a descrição fala de {g['rotulo']} "
                f"e o pagamento foi de {reais(p['bruto'])}. "
                f"Não é uma irregularidade automática — é um gasto cujo objeto chama atenção pelo que foi comprado e pelo valor."
            )
            saida.append(_alerta("objeto_chamativo", sev, p, porque))
            break
    return saida


def _chave_objeto(p):
    texto = dobrar(p.get("descricao") or "")
    texto = re.sub(r"\d+", " ", texto)
    stop = {"para", "como", "pela", "pelo", "sobre", "entre", "servico", "servicos", "contratacao", "empresa", "pagamento", "especializada", "especializadas", "durante", "exercicio"}
    palavras = [w for w in re.findall(r"[a-z]{4,}", texto) if w not in stop]
    return " ".join(palavras[:12])


def regra_mediana(pagamentos, rc, ja_objeto):
    if not rc.get("habilitada", True):
        return []
    grupos = defaultdict(list)
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0:
            continue
        grupos[(p["doc"], _chave_objeto(p))].append(p)
    saida = []
    for chave, itens in grupos.items():
        if len(str(chave[1]).split()) < 4 or len(itens) < rc["min_pares"]:
            continue
        if _excluir_nome(itens[0]["nome"]):
            continue
        if any(w in chave[1] for w in ("rateio", "bolsa educacao", "folha de pagamento", "energia eletrica", "agua e esgoto", "fornecimento de agua")):
            continue
        valores = sorted(p["bruto"] for p in itens)
        med = statistics.median(valores)
        if med <= 0 or med > rc.get("mediana_maxima_centavos", 3000000):
            continue
        for p in itens:
            if p["bruto"] < rc["min_centavos"]:
                continue
            if p["bruto"] < med * rc["multiplicador"]:
                continue
            repetidos = sum(1 for v in valores if v >= p["bruto"] * 0.4)
            if repetidos >= 3:
                continue
            if rc.get("excluir_se_objeto") and p["id"] in ja_objeto:
                continue
            vezes = p["bruto"] / med
            sev = _sev(rc["severidade_base"], p["bruto"], rc["min_centavos"])
            porque = (
                f"Merece explicação: este pagamento ({reais(p['bruto'])}) é cerca de {vezes:.0f} vezes "
                f"a mediana ({reais(int(med))}) de {len(itens)} pagamentos com descrição parecida. "
                f"Pode ser uma parcela de um contrato grande — vale saber o que o valor cobre."
            )
            saida.append(_alerta("acima_da_mediana", sev, p, porque))
    return saida


def regra_fracionamento(pagamentos, rc):
    if not rc.get("habilitada", True):
        return []
    limites = rc["limites_centavos"]
    margem = rc["margem"]
    candidatos = []
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["familia"] != "dispensa" or p["bruto"] <= 0:
            continue
        for limite in limites:
            baixo = int(limite * (1 - margem))
            if baixo <= p["bruto"] <= limite:
                candidatos.append((p, limite))
                break
    grupos = defaultdict(list)
    for p, limite in candidatos:
        nat = digitos(p.get("natureza"))[:8] or _chave_objeto(p)[:40]
        grupos[(p["doc"], nat, limite)].append(p)
    saida = []
    for (doc, _nat, limite), itens in grupos.items():
        if _excluir_nome(itens[0]["nome"]):
            continue
        itens.sort(key=lambda p: p["data"])
        if len(itens) < rc["min_pagamentos"]:
            continue
        # janela deslizante
        melhor = None
        for i, inicio in enumerate(itens):
            janela = [inicio]
            d0 = data_obj(inicio["data"])
            for outro in itens[i + 1:]:
                if (data_obj(outro["data"]) - d0).days <= rc["janela_dias"]:
                    janela.append(outro)
                else:
                    break
            if len(janela) >= rc["min_pagamentos"]:
                soma = sum(p["bruto"] for p in janela)
                if soma > limite and (melhor is None or soma > melhor[0]):
                    melhor = (soma, janela)
        if not melhor:
            continue
        soma, janela = melhor
        principal = max(janela, key=lambda p: p["bruto"])
        sev = _sev(rc["severidade_base"], soma, limite)
        porque = (
            f"Merece explicação: {len(janela)} pagamentos por dispensa de licitação a {principal['nome']}, "
            f"entre { _data(janela[0]['data']) } e { _data(janela[-1]['data']) }, "
            f"ficam logo abaixo de {reais(limite)} (limite de dispensa por valor) e somam {reais(soma)}. "
            f"A lei olha a soma do ano para o mesmo tipo de objeto, não cada nota isolada."
        )
        saida.append(_alerta("fracionamento", sev, principal, porque, valor=soma, pagamentos=[p["id"] for p in janela]))
    return saida


def _data(n):
    s = str(n)
    return f"{s[6:8]}/{s[4:6]}/{s[0:4]}"


def regra_dispensa(pagamentos, rc):
    if not rc.get("habilitada", True):
        return []
    saida = []
    for doc, a in _fornecedores(pagamentos).items():
        if not doc or _excluir_nome(a["nome"], rc["excluir_nome"]):
            continue
        if a["sem"] < rc["valor_minimo_centavos"] or a["bruto"] <= 0:
            continue
        n_sem = sum(1 for p in a["pag"] if p["familia"] in ("dispensa", "inexigibilidade"))
        if n_sem < rc["min_pagamentos"]:
            continue
        parte = a["sem"] / a["bruto"]
        if parte < rc["participacao_minima"]:
            continue
        principal = max((p for p in a["pag"] if p["familia"] in ("dispensa", "inexigibilidade")), key=lambda p: p["bruto"])
        sev = _sev(rc["severidade_base"], a["sem"], rc["valor_minimo_centavos"])
        pct = round(parte * 100)
        porque = (
            f"Merece explicação: {pct}% do que {a['nome']} recebeu no ano ({reais(a['sem'])} de {reais(a['bruto'])}) "
            f"foi por dispensa ou inexigibilidade, sem disputa entre empresas. "
            f"Contratar direto é permitido em vários casos; o ponto é entender qual foi o motivo neste valor."
        )
        saida.append(_alerta("dispensa_concentrada", sev, principal, porque, valor=a["sem"]))
    return saida


def regra_concentracao(pagamentos, rc, total_fornecedor):
    if not rc.get("habilitada", True) or total_fornecedor <= 0:
        return []
    saida = []
    for a in _fornecedores(pagamentos).values():
        if _excluir_nome(a["nome"], PADRAO["dispensa_concentrada"]["excluir_nome"]):
            continue
        if a["bruto"] < rc["valor_minimo_centavos"] or a["bruto"] <= 0:
            continue
        parte_cidade = a["bruto"] / total_fornecedor
        parte_sem = a["sem"] / a["bruto"] if a["bruto"] else 0
        if parte_cidade < rc["participacao_minima"] or parte_sem < rc["sem_disputa_minima"]:
            continue
        principal = max(a["pag"], key=lambda p: p["bruto"])
        sev = _sev(rc["severidade_base"], a["bruto"], rc["valor_minimo_centavos"])
        porque = (
            f"Merece explicação: {a['nome']} ficou com {_cada_100(a['bruto'], total_fornecedor)} de cada R$ 100 "
            f"pagos a empresas ({reais(a['bruto'])}), e {round(parte_sem * 100)}% desse valor foi sem disputa. "
            f"Concentração alta aumenta a dependência de um contrato só."
        )
        saida.append(_alerta("concentracao", sev, principal, porque, valor=a["bruto"]))
    return saida


def regra_sem_processo(pagamentos, rc):
    if not rc.get("habilitada", True):
        return []
    fams = set(rc["familias"])
    saida = []
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] < rc["min_centavos"]:
            continue
        if p["familia"] not in fams:
            continue
        if _excluir_nome(p["nome"]):
            continue
        if (p.get("processo") or "").strip():
            continue
        sev = _sev(rc["severidade_base"], p["bruto"], rc["min_centavos"])
        porque = (
            f"Merece explicação: pagamento de {reais(p['bruto'])} a {p['nome']}, classificado como contratação direta, "
            f"sem número de processo no portal. O processo pode existir no Diário Oficial; no dado publicado ele não aparece."
        )
        saida.append(_alerta("sem_processo", sev, p, porque))
    return saida


def regra_fim_de_semana(pagamentos, rc, cfg):
    if not rc.get("habilitada", True):
        return []
    extras = cfg.get("feriados") or {}
    saida = []
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] < rc["min_centavos"] or not p["data"]:
            continue
        if _excluir_nome(p["nome"]):
            continue
        dia = data_obj(p["data"])
        feriado = nome_feriado(dia.date(), extras)
        if dia.weekday() < 5 and not feriado:
            continue
        quando = feriado or ("sábado" if dia.weekday() == 5 else "domingo")
        sev = _sev(rc["severidade_base"], p["bruto"], rc["min_centavos"])
        porque = (
            f"Merece explicação: a data do pagamento ({_data(p['data'])}) cai num {quando}. "
            f"O valor é {reais(p['bruto'])}, para {p['nome']}. "
            f"Pode ser só a data em que o banco liquidou; ainda assim foge do calendário usual de expediente."
        )
        saida.append(_alerta("fim_de_semana", sev, p, porque))
    return saida


def regra_dezembro(pagamentos, rc, cfg):
    if not rc.get("habilitada", True):
        return []
    por_doc = defaultdict(lambda: defaultdict(int))
    pags = defaultdict(list)
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0 or not p["data"]:
            continue
        mes = int(str(p["data"])[4:6])
        por_doc[p["doc"]][mes] += p["bruto"]
        if mes == 12:
            pags[p["doc"]].append(p)
    fim = str(cfg.get("periodo_fim") or "")
    dias_dez = 31
    if len(fim) == 8 and fim[4:6] == "12":
        dias_dez = max(1, int(fim[6:8]))
    extra = rc["ano_eleitoral_extra"] if cfg.get("ano_eleitoral") else 0
    saida = []
    for doc, meses in por_doc.items():
        dez = meses.get(12, 0)
        if dez < rc["min_centavos"] or doc not in pags:
            continue
        if _excluir_nome(pags[doc][0]["nome"]):
            continue
        texto = dobrar(" ".join(p.get("descricao") or "" for p in pags[doc]))
        if "rateio" in texto or "bolsa educacao" in texto or "bolsa educac" in texto:
            continue
        outros = [v for m, v in meses.items() if m != 12 and v > 0]
        if len(outros) < 2:
            continue
        mediana = statistics.median(outros)
        diaria_tipica = mediana / 30
        diaria_dez = dez / dias_dez
        if diaria_tipica <= 0 or diaria_dez < diaria_tipica * rc["fator_diaria"]:
            continue
        principal = max(pags[doc], key=lambda p: p["bruto"])
        sev = min(100, _sev(rc["severidade_base"] + extra, dez, rc["min_centavos"]))
        vezes = diaria_dez / diaria_tipica
        eleicao = " O ano está marcado como eleitoral na config, o que aumenta a atenção a picos de fim de ano." if extra else ""
        porque = (
            f"Merece explicação: em dezembro {principal['nome']} recebeu {reais(dez)} "
            f"em {dias_dez} dias — cerca de {vezes:.0f} vezes a média diária dos outros meses. "
            f"Pode ser parcela de contrato; o ritmo é que destoa.{eleicao}"
        )
        saida.append(_alerta("pico_dezembro", sev, principal, porque, valor=dez))
    return saida


def regra_repetido(pagamentos, rc):
    if not rc.get("habilitada", True):
        return []
    grupos = defaultdict(list)
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["familia"] != "dispensa" or p["bruto"] < rc["min_centavos"]:
            continue
        grupos[(p["doc"], p["bruto"])].append(p)
    saida = []
    for itens in grupos.values():
        itens.sort(key=lambda p: p["data"])
        melhor = None
        for i, inicio in enumerate(itens):
            janela = [inicio]
            d0 = data_obj(inicio["data"])
            for outro in itens[i + 1:]:
                if (data_obj(outro["data"]) - d0).days <= rc["janela_dias"]:
                    janela.append(outro)
            if len(janela) >= rc["min_pagamentos"] and (melhor is None or len(janela) > len(melhor)):
                melhor = janela
        if not melhor:
            continue
        principal = melhor[0]
        soma = sum(p["bruto"] for p in melhor)
        sev = _sev(rc["severidade_base"], soma, rc["min_centavos"])
        porque = (
            f"Merece explicação: o mesmo valor, {reais(principal['bruto'])}, foi pago {len(melhor)} vezes "
            f"a {principal['nome']} por dispensa, entre {_data(melhor[0]['data'])} e {_data(melhor[-1]['data'])}. "
            f"A soma é {reais(soma)}. Parcela mensal de contrato costuma se espalhar pelo ano; aqui a repetição é curta."
        )
        saida.append(_alerta("valor_repetido", sev, principal, porque, valor=soma, pagamentos=[p["id"] for p in melhor]))
    return saida


def regra_repentino(pagamentos, rc, cfg):
    if not rc.get("habilitada", True):
        return []
    fim = int(cfg.get("periodo_fim") or 0)
    if not fim:
        return []
    limite = data_obj(fim) - timedelta(days=rc["dias"])
    limite_n = int(limite.strftime("%Y%m%d"))
    por_doc = defaultdict(list)
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0:
            continue
        por_doc[p["doc"]].append(p)
    saida = []
    for itens in por_doc.values():
        primeira = min(p["data"] for p in itens)
        if primeira < limite_n:
            continue
        total = sum(p["bruto"] for p in itens)
        if total < rc["min_centavos"]:
            continue
        if _excluir_nome(itens[0]["nome"]):
            continue
        if any("restitui" in dobrar(p.get("descricao") or "") for p in itens):
            continue
        principal = max(itens, key=lambda p: p["bruto"])
        sev = _sev(rc["severidade_base"], total, rc["min_centavos"])
        porque = (
            f"Merece explicação: {principal['nome']} não aparece nos pagamentos anteriores deste ano. "
            f"A partir de {_data(primeira)}, perto do fim do período, já soma {reais(total)}. "
            f"Pode ser um contrato novo; vale ver por que só entrou agora."
        )
        saida.append(_alerta("fornecedor_repentino", sev, principal, porque, valor=total))
    return saida


def documentos_para_consulta(pagamentos, alertas, cfg):
    rc = _cfg(cfg)
    if not (cfg.get("cnpj") or {}).get("habilitado", True):
        return []
    minimo = int((cfg.get("cnpj") or {}).get("min_centavos", 5000000))
    docs = set()
    for a in alertas:
        if a["doc"] and len(a["doc"]) == 14:
            docs.add(a["doc"])
    for a in _fornecedores(pagamentos).values():
        if len(a["doc"]) == 14 and a["bruto"] >= minimo and a["sem"] > 0:
            docs.add(a["doc"])
    teto = int((cfg.get("cnpj") or {}).get("max_consultas", 220))
    # prioriza quem já está num alerta
    em_alerta = {a["doc"] for a in alertas}
    ordenados = sorted(docs, key=lambda d: (d not in em_alerta, d))
    return ordenados[:teto]


def _parse_data_abertura(s):
    s = (s or "")[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            from datetime import datetime
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def regras_cnpj(pagamentos, mapa, cfg):
    rc = _cfg(cfg)
    saida = []
    por_doc = _fornecedores(pagamentos)
    # empresa recente e MEI
    for doc, info in (mapa or {}).items():
        if not info or info.get("erro"):
            continue
        a = por_doc.get(doc)
        if not a:
            continue
        principal = max(a["pag"], key=lambda p: p["bruto"])
        abertura = _parse_data_abertura(info.get("abertura"))
        if rc["empresa_recente"].get("habilitada", True) and abertura and a["bruto"] >= rc["empresa_recente"]["min_centavos"]:
            quando = data_obj(principal["data"])
            meses = (quando.year - abertura.year) * 12 + (quando.month - abertura.month)
            if 0 <= meses <= rc["empresa_recente"]["meses"]:
                filial = " Este CNPJ é filial." if info.get("filial") else ""
                sev = _sev(rc["empresa_recente"]["severidade_base"], a["bruto"], rc["empresa_recente"]["min_centavos"])
                porque = (
                    f"Merece explicação: o CNPJ de {a['nome']} foi aberto em {abertura.strftime('%d/%m/%Y')} "
                    f"e recebeu {reais(a['bruto'])} da prefeitura.{filial} "
                    f"Empresa nova pode ser legítima; o valor pede uma frase sobre a experiência de quem contratou."
                )
                saida.append(_alerta("empresa_recente", sev, principal, porque, valor=a["bruto"]))
        if rc["mei_valor_alto"].get("habilitada", True) and info.get("mei") and a["bruto"] >= rc["mei_valor_alto"]["min_centavos"]:
            sev = _sev(rc["mei_valor_alto"]["severidade_base"], a["bruto"], rc["mei_valor_alto"]["min_centavos"])
            porque = (
                f"Merece explicação: a Receita Federal classifica {a['nome']} como MEI, "
                f"e o total recebido da prefeitura foi {reais(a['bruto'])}. "
                f"O MEI tem teto anual de faturamento; passar desse teto com um único contratante merece uma explicação."
            )
            saida.append(_alerta("mei_valor_alto", sev, principal, porque, valor=a["bruto"]))
        if rc["cnae_incompativel"].get("habilitada", True) and a["bruto"] >= rc["cnae_incompativel"]["min_centavos"]:
            cnae = digitos(str(info.get("cnae") or ""))[:4]
            texto = " ".join(dobrar(p.get("descricao_busca") or "") for p in a["pag"][:8])
            for par in rc["cnae_incompativel"]["pares"]:
                if cnae and cnae in par["cnae_nao"] and any(dobrar(t) in texto for t in par["objeto"]):
                    sev = _sev(rc["cnae_incompativel"]["severidade_base"], a["bruto"], rc["cnae_incompativel"]["min_centavos"])
                    porque = (
                        f"Merece explicação: o CNAE principal de {a['nome']} é {info.get('cnae_descricao') or cnae}, "
                        f"e os pagamentos ({reais(a['bruto'])}) descrevem outra atividade. "
                        f"O CNAE não prova o que foi entregue; a distância entre os dois pede conferência."
                    )
                    saida.append(_alerta("cnae_incompativel", sev, principal, porque, valor=a["bruto"]))
                    break
    saida.extend(_socios(por_doc, mapa, rc["socios_em_comum"]))
    saida.extend(_enderecos(por_doc, mapa, rc["mesmo_endereco"]))
    return saida


def _socios(por_doc, mapa, rc):
    if not rc.get("habilitada", True):
        return []
    por_socio = defaultdict(list)
    for doc, info in (mapa or {}).items():
        a = por_doc.get(doc)
        if not a or not info or a["bruto"] < rc["min_centavos_cada"]:
            continue
        for item in info.get("socios") or []:
            nome = item.get("nome") if isinstance(item, dict) else item
            chave = dobrar(nome)
            if len(chave) < 8:
                continue
            por_socio[chave].append((doc, nome, a))
    saida = []
    for chave, lista in por_socio.items():
        unicos = {}
        for doc, nome, a in lista:
            unicos[doc] = (nome, a)
        if not (2 <= len(unicos) <= rc["max_empresas_por_socio"]):
            continue
        pares = list(unicos.values())
        pares.sort(key=lambda x: -x[1]["bruto"])
        a1 = pares[0][1]
        a2 = pares[1][1]
        principal = max(a1["pag"], key=lambda p: p["bruto"])
        soma = a1["bruto"] + a2["bruto"]
        sev = _sev(rc["severidade_base"], soma, rc["min_centavos_cada"])
        socio = pares[0][0]
        porque = (
            f"Merece explicação: {a1['nome']} e {a2['nome']} têm o mesmo sócio na Receita ({socio}). "
            f"Juntos receberam {reais(soma)}. Dividir o mesmo contrato em dois CNPJs, quando acontece, "
            f"é exatamente o tipo de coisa que a prefeitura pode explicar numa frase."
        )
        ids = [max(a1["pag"], key=lambda p: p["bruto"])["id"], max(a2["pag"], key=lambda p: p["bruto"])["id"]]
        saida.append(_alerta("socios_em_comum", sev, principal, porque, valor=soma, pagamentos=ids))
    saida.sort(key=lambda a: -a["severidade"])
    return saida[: rc["max_alertas"]]


def _enderecos(por_doc, mapa, rc):
    if not rc.get("habilitada", True):
        return []
    grupos = defaultdict(list)
    for doc, info in (mapa or {}).items():
        a = por_doc.get(doc)
        if not a or not info or a["bruto"] < rc["min_centavos_cada"]:
            continue
        end = info.get("endereco") or ""
        if not end or end.endswith(" s/n") or end.endswith(" sn"):
            continue
        grupos[end].append(a)
    saida = []
    for end, lista in grupos.items():
        unicos = {a["doc"]: a for a in lista}
        if not (rc["min_empresas"] <= len(unicos) <= rc["max_empresas"]):
            continue
        ordenados = sorted(unicos.values(), key=lambda a: -a["bruto"])
        principal = max(ordenados[0]["pag"], key=lambda p: p["bruto"])
        soma = sum(a["bruto"] for a in ordenados)
        nomes = ", ".join(a["nome"] for a in ordenados[:3])
        sev = _sev(rc["severidade_base"], soma, rc["min_centavos_cada"])
        porque = (
            f"Merece explicação: {nomes} estão no mesmo endereço na Receita ({end}) "
            f"e juntos receberam {reais(soma)}. Endereço igual pode ser coincidência de sala comercial; "
            f"com esses valores, vale perguntar se são a mesma operação."
        )
        ids = [max(a["pag"], key=lambda p: p["bruto"])["id"] for a in ordenados[:4]]
        saida.append(_alerta("mesmo_endereco", sev, principal, porque, valor=soma, pagamentos=ids))
    saida.sort(key=lambda a: -a["severidade"])
    return saida[: rc["max_alertas"]]


def _ano_pag(p):
    if p.get("ano"):
        return int(p["ano"])
    data = p.get("data") or 0
    if data:
        return int(str(data)[:4])
    return 0


def _nomes_meses(meses):
    nomes = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
             "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
    escolhidos = [nomes[m - 1] for m in meses if 1 <= m <= 12]
    if not escolhidos:
        return "os meses anteriores à eleição"
    if len(escolhidos) == 1:
        return escolhidos[0]
    if len(escolhidos) == 2:
        return f"{escolhidos[0]} e {escolhidos[1]}"
    return ", ".join(escolhidos[:-1]) + " e " + escolhidos[-1]


def regra_crescimento(pagamentos, rc, cfg, anterior=None, ano_alvo=None):
    """Fornecedor que já recebia e, de um ano para o outro, cresceu várias vezes.

    `anterior` é {documento: centavos} do ano anterior, quando esses pagamentos
    não estão na lista (atualização semanal, que não rebusca o ano velho).
    """
    if not rc.get("habilitada", True):
        return []
    ano = int(ano_alvo if ano_alvo is not None else cfg.get("exercicio") or 0)
    if not ano:
        return []
    atual = defaultdict(lambda: {"bruto": 0, "nome": "", "pag": []})
    antes = {k: int(v) for k, v in (anterior or {}).items()}
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0 or not p.get("doc"):
            continue
        y = _ano_pag(p)
        if y == ano:
            a = atual[p["doc"]]
            a["bruto"] += p["bruto"]
            a["nome"] = p["nome"]
            a["pag"].append(p)
        elif anterior is None and y == ano - 1:
            antes[p["doc"]] = antes.get(p["doc"], 0) + p["bruto"]
    saida = []
    piso = rc["min_centavos"]
    piso_antes = rc["min_anterior_centavos"]
    mult = rc["multiplicador"]
    for doc, a in atual.items():
        prev = antes.get(doc, 0)
        if prev < piso_antes or a["bruto"] < piso:
            continue
        if a["bruto"] < prev * mult:
            continue
        if _excluir_nome(a["nome"]):
            continue
        principal = max(a["pag"], key=lambda p: p["bruto"])
        vezes = a["bruto"] / prev
        sev = _sev(rc["severidade_base"], a["bruto"], piso)
        porque = (
            f"Merece explicação: em {ano} {a['nome']} recebeu {reais(a['bruto'])}, "
            f"cerca de {vezes:.0f} vezes o que recebeu em {ano - 1} ({reais(prev)}). "
            f"Pode ser contrato novo, reajuste ou mais serviço. O salto de um ano para o outro é que pede uma frase."
        )
        saida.append(_alerta("crescimento_repentino", sev, principal, porque, valor=a["bruto"]))
    saida.sort(key=lambda x: -x["valor"])
    return saida


def regra_pico_eleitoral(pagamentos, rc, cfg):
    """Nos anos eleitorais da config, compara os meses anteriores à eleição com o resto do ano."""
    if not rc.get("habilitada", True):
        return []
    eleicoes = cfg.get("eleicoes") or []
    if not eleicoes:
        return []
    por_ano = {}
    for ele in eleicoes:
        por_ano[int(ele["ano"])] = ele
    grupos = defaultdict(lambda: defaultdict(lambda: {"bruto": 0, "nome": "", "pag": [], "meses": defaultdict(int), "texto": []}))
    for p in pagamentos:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0 or not p.get("doc") or not p.get("data"):
            continue
        ano = _ano_pag(p)
        if ano not in por_ano:
            continue
        mes = int(str(p["data"])[4:6])
        g = grupos[ano][p["doc"]]
        g["bruto"] += p["bruto"]
        g["nome"] = p["nome"]
        g["pag"].append(p)
        g["meses"][mes] += p["bruto"]
        g["texto"].append(p.get("descricao") or "")
    saida = []
    for ano, ele in por_ano.items():
        meses_pre = [int(m) for m in (ele.get("meses_pre") or [7, 8, 9]) if 1 <= int(m) <= 12]
        if not meses_pre:
            continue
        rotulo = ele.get("rotulo") or f"eleição de {ano}"
        quando = _nomes_meses(meses_pre)
        for doc, g in grupos.get(ano, {}).items():
            if _excluir_nome(g["nome"]):
                continue
            pre = sum(g["meses"].get(m, 0) for m in meses_pre)
            if pre < rc["min_centavos"]:
                continue
            texto = dobrar(" ".join(g["texto"]))
            if "rateio" in texto or "bolsa educacao" in texto or "bolsa educac" in texto:
                continue
            outros = [v for m, v in g["meses"].items() if m not in meses_pre and v > 0]
            if len(outros) < rc["min_outros_meses"]:
                continue
            media_pre = pre / len(meses_pre)
            media_resto = sum(outros) / len(outros)
            if media_resto <= 0 or media_pre < media_resto * rc["fator"]:
                continue
            principal = max(g["pag"], key=lambda p: p["bruto"])
            vezes = media_pre / media_resto
            sev = _sev(rc["severidade_base"], pre, rc["min_centavos"])
            porque = (
                f"Merece explicação: em {quando} de {ano}, antes da {rotulo.lower()}, "
                f"{g['nome']} recebeu {reais(pre)}. "
                f"A média mensal desses meses foi cerca de {vezes:.0f} vezes a dos outros meses do ano. "
                f"Pode ser o calendário do contrato; o ritmo é que destoa."
            )
            saida.append(_alerta("pico_pre_eleitoral", sev, principal, porque, valor=pre))
    saida.sort(key=lambda x: -x["valor"])
    return saida


def sem_cnpj(pagamentos, cfg):
    rc = _cfg(cfg)
    cfg = dict(cfg)
    cfg["periodo_fim"] = cfg.get("periodo_fim") or max((p["data"] for p in pagamentos if p["data"]), default=0)
    total_forn = sum(p["bruto"] for p in pagamentos if p["bucket"] == "fornecedor" and p["bruto"] > 0)
    objeto = regra_objeto(pagamentos, rc["objeto_chamativo"])
    ids_objeto = {a["pagamento_id"] for a in objeto}
    partes = [
        objeto,
        regra_mediana(pagamentos, rc["acima_da_mediana"], ids_objeto),
        regra_fracionamento(pagamentos, rc["fracionamento"]),
        regra_dispensa(pagamentos, rc["dispensa_concentrada"]),
        regra_concentracao(pagamentos, rc["concentracao"], total_forn),
        regra_sem_processo(pagamentos, rc["sem_processo"]),
        regra_fim_de_semana(pagamentos, rc["fim_de_semana"], cfg),
        regra_dezembro(pagamentos, rc["pico_dezembro"], cfg),
        regra_repetido(pagamentos, rc["valor_repetido"]),
        regra_repentino(pagamentos, rc["fornecedor_repentino"], cfg),
    ]
    return [a for grupo in partes for a in grupo]


def publicar(alertas, cfg):
    rc = _cfg(cfg)
    piso = rc["publicar_acima_de"]
    teto = rc["max_por_regra"]
    por_regra = defaultdict(list)
    for a in alertas:
        if a["severidade"] >= piso:
            por_regra[a["regra"]].append(a)
    publicados = []
    resumo = []
    for regra, itens in por_regra.items():
        itens.sort(key=lambda a: (-a["severidade"], -a["valor"]))
        # um pagamento não repete a mesma regra
        vistos = set()
        unicos = []
        for a in itens:
            if a["pagamento_id"] in vistos:
                continue
            vistos.add(a["pagamento_id"])
            unicos.append(a)
        titulo, explicacao = REGRAS_TEXTO[regra]
        resumo.append({
            "id": regra,
            "titulo": titulo,
            "explicacao": explicacao,
            "camada": CAMADA.get(regra, "regra"),
            "n": len(unicos),
            "valor": sum(a["valor"] for a in unicos),
        })
        publicados.extend(unicos[:teto])
    publicados.sort(key=lambda a: (-a["severidade"], -a["valor"]))
    resumo.sort(key=lambda r: -r["valor"])
    return publicados, resumo


def faixas(cfg):
    return _cfg(cfg)["faixas"]
