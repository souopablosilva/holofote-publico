"""Cruza pagamentos com bases públicas. Nada de nome de cidade neste arquivo.

A config do município traz anos, URLs, código eleitoral e limiares. Os testes
chamam as funções de casamento com listas pequenas, sem rede.
"""
import csv
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from pipeline.alertas import _alerta, reais
from pipeline.funcoes import dobrar
from pipeline.numeros import centavos, data_int, digitos

AVISO_CONFIANCA = {
    "alta": "confiança alta",
    "media": "confiança média",
}


def _trecho_cpf(valor):
    """Seis dígitos do meio do CPF, ou o que a máscara deixou visível."""
    bruto = str(valor or "")
    if "*" in bruto:
        visivel = digitos(bruto)
        return visivel if len(visivel) >= 3 else ""
    doc = digitos(bruto)
    if len(doc) == 11:
        return doc[3:9]
    return ""


def _nome_cheio(nome):
    partes = [p for p in dobrar(nome).split() if len(p) > 1]
    return " ".join(partes) if len(partes) >= 2 else ""


def _socios_de(ficha):
    saida = []
    for item in (ficha or {}).get("socios") or []:
        if isinstance(item, str):
            saida.append({"nome": item, "cpf": ""})
        elif isinstance(item, dict):
            saida.append({
                "nome": item.get("nome") or item.get("nome_socio") or "",
                "cpf": item.get("cpf") or item.get("cnpj_cpf_do_socio") or "",
            })
    return saida


def _municipio_na_ficha(ficha, municipio):
    alvo = dobrar(municipio)
    if not alvo:
        return False
    return alvo in dobrar((ficha or {}).get("endereco") or "")


def casar_doacoes(doacoes, pagamentos, mapa_cnpj, rc, municipio):
    """Doador de campanha que também recebe da prefeitura, ou é sócio de quem recebe.

    CNPJ idêntico é confiança alta. Nome de pessoa só entra com um segundo
    elemento: trecho de CPF ou o município do doador.
    """
    piso_doacao = int(rc.get("min_centavos_doacao", 0))
    piso_recebido = int(rc.get("min_centavos_recebido", 0))
    recebido = defaultdict(int)
    nome_fornecedor = {}
    amostra = {}
    for p in pagamentos:
        if p.get("bucket") != "fornecedor" or not p.get("doc") or p.get("bruto", 0) <= 0:
            continue
        recebido[p["doc"]] += p["bruto"]
        nome_fornecedor[p["doc"]] = p.get("nome") or nome_fornecedor.get(p["doc"])
        if p["doc"] not in amostra or p["bruto"] > amostra[p["doc"]]["bruto"]:
            amostra[p["doc"]] = p
    socios = []
    for doc, ficha in (mapa_cnpj or {}).items():
        if doc not in recebido:
            continue
        for socio in _socios_de(ficha):
            nome = _nome_cheio(socio["nome"])
            if not nome:
                continue
            socios.append({
                "doc": doc,
                "nome": nome,
                "cpf": _trecho_cpf(socio["cpf"]),
                "cidade": _municipio_na_ficha(ficha, municipio),
            })
    por_nome = defaultdict(list)
    for socio in socios:
        por_nome[socio["nome"]].append(socio)

    achados = []
    vistos = set()
    for doacao in doacoes:
        valor_doado = int(doacao.get("valor") or 0)
        if valor_doado < piso_doacao:
            continue
        doc = digitos(doacao.get("doc"))
        if len(doc) == 14 and doc in recebido and recebido[doc] >= piso_recebido:
            chave = ("cnpj", doc, doacao.get("candidato"), doacao.get("ano"))
            if chave in vistos:
                continue
            vistos.add(chave)
            achados.append(_alerta_doacao(
                amostra[doc], doacao, recebido[doc], "alta",
                "o CNPJ de quem doou é o mesmo de quem recebeu da prefeitura", rc,
            ))
            continue
        nome = _nome_cheio(doacao.get("nome"))
        if not nome or nome not in por_nome:
            continue
        trecho = _trecho_cpf(doacao.get("doc") or doacao.get("cpf"))
        cidade_doador = dobrar(doacao.get("municipio")) == dobrar(municipio) and bool(dobrar(municipio))
        for socio in por_nome[nome]:
            if recebido[socio["doc"]] < piso_recebido:
                continue
            if trecho and socio["cpf"] and trecho == socio["cpf"]:
                confianca, motivo = "alta", "nome completo e o mesmo trecho de CPF"
            elif cidade_doador:
                confianca, motivo = "media", "nome completo e o município de quem doou"
            else:
                continue
            chave = ("socio", socio["doc"], nome, doacao.get("candidato"), doacao.get("ano"), confianca)
            if chave in vistos:
                continue
            vistos.add(chave)
            achados.append(_alerta_doacao(amostra[socio["doc"]], doacao, recebido[socio["doc"]], confianca, motivo, rc))
    return achados


def _alerta_doacao(pag, doacao, recebido, confianca, motivo, rc):
    sev = int(rc.get("severidade_base", 68))
    if confianca == "media":
        sev = max(40, sev - 8)
    porque = (
        f"Merece explicação: {doacao.get('nome')} doou {reais(int(doacao.get('valor') or 0))} "
        f"para a campanha de {doacao.get('candidato')} ({doacao.get('cargo')}, {doacao.get('partido')}, {doacao.get('ano')}) "
        f"e {pag.get('nome')} recebeu {reais(recebido)} da prefeitura. "
        f"{AVISO_CONFIANCA[confianca]}: {motivo}."
    )
    alerta = _alerta("doou_para_campanha", sev, pag, porque, valor=recebido)
    alerta["confianca"] = confianca
    return alerta


def casar_servidores(servidores, pagamentos, mapa_cnpj, rc, municipio):
    """Servidor da folha cujo nome completo é sócio de um fornecedor da mesma cidade."""
    piso = int(rc.get("min_centavos", 0))
    recebido = defaultdict(int)
    amostra = {}
    nomes = {}
    for p in pagamentos:
        if p.get("bucket") != "fornecedor" or not p.get("doc") or p.get("bruto", 0) <= 0:
            continue
        recebido[p["doc"]] += p["bruto"]
        nomes[p["doc"]] = p.get("nome") or nomes.get(p["doc"])
        if p["doc"] not in amostra or p["bruto"] > amostra[p["doc"]]["bruto"]:
            amostra[p["doc"]] = p
    por_nome = defaultdict(list)
    for doc, ficha in (mapa_cnpj or {}).items():
        if doc not in recebido or recebido[doc] < piso:
            continue
        if not _municipio_na_ficha(ficha, municipio):
            continue
        for socio in _socios_de(ficha):
            nome = _nome_cheio(socio["nome"])
            if nome:
                por_nome[nome].append(doc)
    achados = []
    vistos = set()
    for servidor in servidores:
        nome = _nome_cheio(servidor.get("nome"))
        if not nome or nome not in por_nome:
            continue
        for doc in por_nome[nome]:
            if (nome, doc) in vistos:
                continue
            vistos.add((nome, doc))
            sev = int(rc.get("severidade_base", 66))
            porque = (
                f"Merece explicação: {servidor.get('nome')} aparece na folha de servidores "
                f"({servidor.get('cargo') or 'cargo não informado'}) e o mesmo nome completo é sócio de {nomes.get(doc)}, "
                f"que recebeu {reais(recebido[doc])} da prefeitura. "
                f"Confiança média: o segundo elemento é o município da empresa, não um CPF do servidor."
            )
            alerta = _alerta("servidor_socio", sev, amostra[doc], porque, valor=recebido[doc])
            alerta["confianca"] = "media"
            achados.append(alerta)
    return achados


def casar_sancoes(pagamentos, sancoes, rc):
    """Fornecedor com sanção vigente na data de algum pagamento."""
    piso = int(rc.get("min_centavos", 0))
    por_doc = defaultdict(list)
    for s in sancoes:
        doc = digitos(s.get("doc"))
        if len(doc) == 14:
            por_doc[doc].append(s)
    grupos = defaultdict(list)
    for p in pagamentos:
        if p.get("bucket") != "fornecedor" or p.get("bruto", 0) <= 0:
            continue
        for s in por_doc.get(p.get("doc"), []):
            if _vigente(s, p.get("data")):
                grupos[(p["doc"], s.get("cadastro"), s.get("codigo"))].append((p, s))
                break
    achados = []
    for itens in grupos.values():
        total = sum(p["bruto"] for p, _ in itens)
        if total < piso:
            continue
        pag, s = max(itens, key=lambda par: par[0]["bruto"])
        fim = f" a { _data(s.get('fim'))}" if s.get("fim") else " sem data final publicada"
        porque = (
            f"Merece explicação: {pag.get('nome')} consta no {s.get('cadastro')} "
            f"({s.get('categoria') or 'sanção'}, {s.get('orgao') or 'órgão não informado'}"
            f"{(', ' + s['abrangencia']) if s.get('abrangencia') else ''}), "
            f"vigente desde {_data(s.get('inicio'))}{fim}, "
            f"e recebeu {reais(total)} da prefeitura nesse período."
        )
        alerta = _alerta("empresa_punida", int(rc.get("severidade_base", 76)), pag, porque, valor=total)
        achados.append(alerta)
    return achados


def _vigente(sancao, data):
    if not data or not sancao.get("inicio"):
        return False
    if data < sancao["inicio"]:
        return False
    fim = sancao.get("fim") or 0
    if fim and data > fim:
        return False
    return True


def _data(n):
    s = str(n or "")
    if len(s) != 8 or not s.isdigit():
        return "data não informada"
    return f"{s[6:8]}/{s[4:6]}/{s[0:4]}"


def achar_diario(processo, mencoes):
    """A menção entra se o número do processo aparece no trecho."""
    alvo = (processo or "").strip()
    if len(alvo) < 4:
        return None
    for m in mencoes or []:
        if alvo in (m.get("trecho") or ""):
            return m
    return None


def ler_sancoes_csv(texto, cadastro):
    """Uma lista de sanções a partir do CSV do Portal da Transparência."""
    leitor = csv.DictReader(io.StringIO(texto), delimiter=";")
    saida = []
    for row in leitor:
        doc = digitos(row.get("CPF OU CNPJ DO SANCIONADO"))
        if len(doc) != 14:
            continue
        saida.append({
            "cadastro": cadastro,
            "codigo": (row.get("CÓDIGO DA SANÇÃO") or "").strip(),
            "doc": doc,
            "nome": (row.get("RAZÃO SOCIAL - CADASTRO RECEITA") or row.get("NOME DO SANCIONADO") or "").strip(),
            "categoria": (row.get("CATEGORIA DA SANÇÃO") or "").strip(),
            "orgao": (row.get("ÓRGÃO SANCIONADOR") or "").strip(),
            "abrangencia": (row.get("ABRAGÊNCIA DA SANÇÃO") or "").strip(),
            "inicio": data_int(row.get("DATA INÍCIO SANÇÃO")),
            "fim": data_int(row.get("DATA FINAL SANÇÃO")),
        })
    return saida


def ler_receitas_tse(texto, municipio, uf, cargos, ano):
    """Receitas de campanha da cidade, só os cargos pedidos na config."""
    leitor = csv.DictReader(io.StringIO(texto), delimiter=";")
    cidade = dobrar(municipio)
    uf_alvo = (uf or "").strip().upper()
    cargos_ok = [dobrar(c) for c in cargos]
    saida = []
    for row in leitor:
        if uf_alvo and (row.get("SG_UF") or "").strip().upper() != uf_alvo:
            continue
        if cidade and dobrar(row.get("NM_UE")) != cidade:
            continue
        cargo = dobrar(row.get("DS_CARGO"))
        if cargos_ok and not any(c in cargo for c in cargos_ok):
            continue
        nome = (row.get("NM_DOADOR_RFB") or row.get("NM_DOADOR") or "").strip()
        if not nome:
            continue
        saida.append({
            "ano": ano,
            "nome": nome,
            "doc": row.get("NR_CPF_CNPJ_DOADOR") or "",
            "municipio": row.get("NM_MUNICIPIO_DOADOR") or "",
            "candidato": (row.get("NM_CANDIDATO") or "").strip(),
            "cargo": (row.get("DS_CARGO") or "").strip(),
            "partido": (row.get("SG_PARTIDO") or "").strip(),
            "valor": centavos(row.get("VR_RECEITA")),
        })
    return saida


def _baixar(url, destino):
    destino = Path(destino)
    if destino.exists() and destino.stat().st_size > 1000:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": "HolofotePublico/1.0"})
    with urlopen(req, timeout=300) as resp:
        destino.write_bytes(resp.read())
    return destino


def carregar_sancoes(cfg, raiz):
    bloco = ((cfg.get("cruzamentos") or {}).get("sancoes") or {})
    if not bloco.get("habilitado"):
        return []
    cache = Path(raiz) / "cache" / "sancoes"
    saida = []
    for cadastro, chave in (("CEIS", "ceis_url"), ("CNEP", "cnep_url")):
        url = bloco.get(chave)
        if not url:
            continue
        nome = url.rstrip("/").split("/")[-2] + "-" + url.rstrip("/").split("/")[-1] + ".zip"
        try:
            caminho = _baixar(url, cache / nome)
        except Exception as exc:
            print(f"  {cadastro} sem arquivo: {exc}", flush=True)
            continue
        with zipfile.ZipFile(caminho) as zf:
            membro = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
            texto = zf.read(membro).decode("latin-1")
        saida.extend(ler_sancoes_csv(texto, cadastro))
    print(f"  sanções lidas: {len(saida)}", flush=True)
    return saida


def carregar_doacoes(cfg, raiz):
    bloco = ((cfg.get("cruzamentos") or {}).get("tse") or {})
    if not bloco.get("habilitado"):
        return []
    cache = Path(raiz) / "cache" / "tse"
    municipio = bloco.get("municipio") or cfg.get("nome")
    uf = bloco.get("uf") or cfg.get("uf")
    cargos = bloco.get("cargos") or ["prefeito", "vice-prefeito", "vereador"]
    saida = []
    for ano in bloco.get("anos") or []:
        url = (bloco.get("url") or "").replace("{ano}", str(ano))
        membro = (bloco.get("arquivo") or "receitas_candidatos_{ano}_SP.csv").replace("{ano}", str(ano))
        if not url:
            continue
        try:
            zip_path = _baixar(url, cache / f"candidatos-{ano}.zip")
        except Exception as exc:
            print(f"  TSE {ano} sem arquivo: {exc}", flush=True)
            continue
        with zipfile.ZipFile(zip_path) as zf:
            nome = next((n for n in zf.namelist() if n.endswith(membro) or n.endswith("/" + membro)), None)
            if not nome:
                print(f"  TSE {ano} não tem {membro}", flush=True)
                continue
            texto = zf.read(nome).decode("latin-1")
        parte = ler_receitas_tse(texto, municipio, uf, cargos, ano)
        print(f"  TSE {ano}: {len(parte)} receitas em {municipio}", flush=True)
        saida.extend(parte)
    return saida


def carregar_servidores(cfg, raiz):
    bloco = ((cfg.get("cruzamentos") or {}).get("servidores") or {})
    if not bloco.get("habilitado"):
        return []
    fonte = cfg.get("fonte") or {}
    if fonte.get("tipo") != "smarapd" or not fonte.get("url"):
        return []
    from pipeline.adaptadores.smarapd import _abrir, _origem, descobrir

    ano = int(cfg["exercicio"])
    cache = Path(raiz) / "cache" / cfg["id"] / f"servidores-{ano}.json"
    if cache.exists() and cache.stat().st_size > 1000:
        bruto = json.loads(cache.read_text(encoding="utf-8"))
    else:
        origem = _origem(fonte["url"])
        chave = bloco.get("chave")
        visao = bloco.get("visao")
        if not chave or not visao:
            _, achados, itens = descobrir(fonte["url"])
            pistas = [dobrar(p) for p in (bloco.get("pistas") or ["pagamentos a servidores", "pagamento a servidor"])]
            item = next((i for i in itens if any(p in dobrar(i["titulo"]) for p in pistas)), None)
            if not item:
                print("  servidores: visão não encontrada no menu", flush=True)
                return []
            chave, visao = item["chave"], item["visao"]
        corpo = {
            "ChaveModulo": chave,
            "NomeVisao": visao,
            "Filtros": [],
            "Exercicio": ano,
            "Pagina": 1,
            "QuantidadeRegistros": 200000,
            "Ordenacao": [],
        }
        dados = _abrir(origem + "/paiportalserver/modulovisao/filter", origem, corpo, timeout=300)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        bruto = dados
    vistos = {}
    for row in bruto.get("Valores") or []:
        nome = (row.get("NomeServidor") or "").strip()
        if not nome or row.get("DtRescisao"):
            continue
        vistos[_nome_cheio(nome)] = {"nome": nome, "cargo": row.get("Cargo") or ""}
    print(f"  servidores na folha: {len(vistos)}", flush=True)
    return list(vistos.values())


def consultar_diario(cfg, raiz, pagamentos, ids_com_pncp):
    """Busca no diário, com teto de consultas, as dispensas que não estão no PNCP."""
    bloco = ((cfg.get("cruzamentos") or {}).get("diario") or {})
    if not bloco.get("habilitado"):
        return {"habilitada": False, "porPagamento": {}}
    base = (bloco.get("url") or "").rstrip("/")
    territorio = str(bloco.get("territorio") or cfg.get("ibge") or "")
    if not base or not territorio:
        return {"habilitada": False, "porPagamento": {}, "nota": "Diário sem URL ou território na config."}
    teto = int(bloco.get("max_consultas", 40))
    ano = int(cfg["exercicio"])
    cache = Path(raiz) / "cache" / "diario"
    cache.mkdir(parents=True, exist_ok=True)
    candidatos = []
    for p in pagamentos:
        if p.get("familia") not in ("dispensa", "inexigibilidade"):
            continue
        if p["id"] in ids_com_pncp:
            continue
        proc = (p.get("processo") or "").strip()
        if len(proc) < 4:
            continue
        candidatos.append(p)
    candidatos.sort(key=lambda p: -p["bruto"])
    consultas = {}
    for p in candidatos:
        proc = p["processo"].strip()
        if proc in consultas or len(consultas) >= teto:
            continue
        destino = cache / f"{(digitos(proc) or 'sem')[:40]}.json"
        if destino.exists():
            consultas[proc] = json.loads(destino.read_text(encoding="utf-8"))
            continue
        url = (
            f"{base}/gazettes?territory_ids={territorio}&querystring={quote(proc)}"
            f"&published_since={ano}-01-01&published_until={ano}-12-31"
            f"&excerpt_size=280&number_of_excerpts=1&size=3"
        )
        try:
            req = Request(url, headers={"User-Agent": "HolofotePublico/1.0", "Accept": "application/json"})
            with urlopen(req, timeout=12) as resp:
                dados = json.load(resp)
        except Exception as exc:
            print(f"  diário sem resposta para {proc}: {exc}", flush=True)
            consultas[proc] = []
            continue
        mencoes = []
        for g in dados.get("gazettes") or []:
            trecho = " ".join(g.get("excerpts") or [])
            mencoes.append({"data": g.get("date") or "", "url": g.get("url") or "", "trecho": trecho})
        destino.write_text(json.dumps(mencoes, ensure_ascii=False), encoding="utf-8")
        consultas[proc] = mencoes
    por_pagamento = {}
    for p in candidatos:
        proc = (p.get("processo") or "").strip()
        achado = achar_diario(proc, consultas.get(proc) or [])
        if not achado:
            continue
        por_pagamento[str(p["id"])] = {
            "data": achado.get("data"),
            "url": achado.get("url"),
            "trecho": (achado.get("trecho") or "")[:400],
            "fonte": bloco.get("rotulo") or "Diário oficial",
        }
    print(f"  diário: {len(consultas)} consultas, {len(por_pagamento)} pagamentos com trecho", flush=True)
    return {
        "habilitada": True,
        "fonte": bloco.get("rotulo") or "Diário oficial",
        "fonteUrl": base,
        "porPagamento": por_pagamento,
        "nota": "Trecho buscado no diário pelo número do processo. Não é a justificativa inteira.",
    }


def cruzar(cfg, raiz, pagamentos, mapa_cnpj, ids_com_pncp):
    cruz = cfg.get("cruzamentos") or {}
    if not cruz:
        return [], {"habilitada": False, "porPagamento": {}}
    municipio = (cruz.get("municipio") or cfg.get("nome") or "")
    alertas = []
    tse = cruz.get("tse") or {}
    if tse.get("habilitado"):
        doacoes = carregar_doacoes(cfg, raiz)
        alertas.extend(casar_doacoes(doacoes, pagamentos, mapa_cnpj, tse, municipio))
    servidores_cfg = cruz.get("servidores") or {}
    if servidores_cfg.get("habilitado"):
        pessoas = carregar_servidores(cfg, raiz)
        alertas.extend(casar_servidores(pessoas, pagamentos, mapa_cnpj, servidores_cfg, municipio))
    sancoes_cfg = cruz.get("sancoes") or {}
    if sancoes_cfg.get("habilitado"):
        sancoes = carregar_sancoes(cfg, raiz)
        alertas.extend(casar_sancoes(pagamentos, sancoes, sancoes_cfg))
    diario = consultar_diario(cfg, raiz, pagamentos, ids_com_pncp)
    print(
        f"  cruzamentos: doação {sum(1 for a in alertas if a['regra']=='doou_para_campanha')} · "
        f"servidor {sum(1 for a in alertas if a['regra']=='servidor_socio')} · "
        f"sanção {sum(1 for a in alertas if a['regra']=='empresa_punida')}",
        flush=True,
    )
    return alertas, diario
