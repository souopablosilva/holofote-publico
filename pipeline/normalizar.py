"""Cruza pagamentos com empenho e movimentação e devolve o contrato normalizado."""
import json
from collections import defaultdict
from pathlib import Path

from .funcoes import classificar_funcao, texto_da_funcao
from .numeros import (
    centavos, data_int, data_obj, digitos, eh_orcamentaria, familia_modalidade,
    formatar_doc, limpar,
)


def _carregar(caminho):
    with open(caminho, encoding="utf-8") as fh:
        return json.load(fh)


def _indexar_movimentacao(arquivos):
    idx = {}
    for ano, caminho in arquivos.items():
        dados = _carregar(caminho)
        for r in dados.get("Valores") or []:
            chave = (int(r.get("Exercicio") or ano), int(r["NroEmpenho"]), digitos(r.get("CPFCNPJ")))
            atual = idx.get(chave)
            funcao = limpar(texto_da_funcao(r.get("Funcao"), r.get("ClassificacaoFuncional")))
            if atual is None or (funcao and not atual.get("funcao")):
                fonte_cod = limpar(r.get("Vinculo"))
                fonte_nome = limpar(r.get("DescrVinculo"))
                fonte = " — ".join(p for p in (fonte_cod, fonte_nome) if p)
                nat_cod = limpar(r.get("NaturezaDespesa"))
                nat_nome = limpar(r.get("DescrNaturezaDespesa"))
                natureza = " — ".join(p for p in (nat_cod, nat_nome) if p)
                el_cod = limpar(r.get("ElementoDespesa"))
                el_nome = limpar(r.get("DescrElementoDespesa"))
                elemento = " — ".join(p for p in (el_cod, el_nome) if p)
                idx[chave] = {
                    "funcao": funcao,
                    "sub": limpar(r.get("SubFuncao")),
                    "tipo": limpar(r.get("TipoDespesa")),
                    "orgao": limpar(r.get("DescrUnidadeOrcamentaria")),
                    "natureza": natureza,
                    "elemento": elemento,
                    "fonte": fonte,
                    "programa": limpar(r.get("Programa")),
                    "acao": limpar(r.get("Acao")),
                    "empenhado": centavos(r.get("Empenhado")),
                }
            elif atual.get("empenhado", 0) < centavos(r.get("Empenhado")):
                atual["empenhado"] = centavos(r.get("Empenhado"))
    return idx


def _indexar_empenho(arquivos, textos):
    idx = defaultdict(list)
    for ano, caminho in arquivos.items():
        dados = _carregar(caminho)
        for r in dados.get("Valores") or []:
            if r.get("Item") == 999:
                continue
            chave = (int(ano), int(r["NroEmpenho"]), digitos(r.get("CPFCNPJFornecedor")))
            cheio = textos.get(f"{ano}:{r.get('ID')}")
            if not cheio and r.get("ColunasTextoTruncado"):
                cheio = None
            idx[chave].append({
                "item": r.get("Item") or 0,
                "texto": limpar(cheio or r.get("DescricaoItem")),
                "processo": limpar(r.get("NroProcessoAdmin")),
                "licitacao": limpar(r.get("ProcessoLicitatorio")),
                "data": data_int(r.get("DataMovto")),
                "modalidade": limpar(r.get("Modalidade")),
            })
    for itens in idx.values():
        itens.sort(key=lambda x: x["item"])
    return idx


def _escolher_ano(pagamento, anos, mov, emp):
    cnpj = digitos(pagamento.get("CPFCNPJ"))
    nro = int(pagamento["NroEmpenho"])
    cands = [y for y in anos if (y, nro, cnpj) in mov or (y, nro, cnpj) in emp]
    if not cands:
        return None, "sem_empenho"
    if len(cands) == 1:
        return cands[0], ""
    proc = limpar(pagamento.get("NroProcesso"))
    if proc:
        bate = []
        for y in cands:
            itens = emp.get((y, nro, cnpj), [])
            if any(proc and proc in f"{it['processo']} {it['licitacao']}" for it in itens):
                bate.append(y)
        if len(bate) == 1:
            return bate[0], ""
        if bate:
            cands = bate
    pdt = data_int(pagamento.get("DataPagamento"))

    def primeira(y):
        datas = [it["data"] for it in emp.get((y, nro, cnpj), []) if it["data"]]
        return min(datas) if datas else None

    com_data = [y for y in cands if primeira(y) is None or primeira(y) <= pdt]
    if len(com_data) == 1:
        return com_data[0], ""
    pool = com_data or cands
    valor = centavos(pagamento.get("ValorTotal"))
    cabe = [y for y in pool if mov.get((y, nro, cnpj), {}).get("empenhado", 0) >= valor > 0]
    if len(cabe) == 1:
        return cabe[0], ""
    pool = cabe or pool
    ano_pag = int(str(pdt)[:4]) if pdt else max(pool)
    antes = [y for y in pool if y <= ano_pag]
    return max(antes or pool), "ambiguo"


def _descricao(itens):
    vistos = []
    for it in itens:
        t = it["texto"]
        if t and t not in vistos:
            vistos.append(t)
    if not vistos:
        return "", ""
    busca = " | ".join(vistos)
    if len(busca) > 2500:
        busca = busca[:2497] + "..."
    curto = " | ".join(vistos[:3])
    if len(vistos) > 3:
        curto += f" (+{len(vistos) - 3} itens)"
    if len(curto) > 600:
        curto = curto[:597] + "..."
    return curto, busca


def _bucket(doc, orcamentaria, cfg):
    docs = cfg.get("documentos") or {}
    folha = set(digitos(x) for x in docs.get("folha") or [])
    prev = set(digitos(x) for x in docs.get("previdencia") or [])
    if not orcamentaria:
        return "extra"
    if doc and doc in folha:
        return "folha"
    if doc and doc in prev:
        return "iprev"
    return "fornecedor"


def _arquivos_pagamento(bruto, cfg):
    pags = bruto["pagamentos"]
    if isinstance(pags, dict):
        return {int(ano): caminho for ano, caminho in pags.items()}
    return {int(cfg["exercicio"]): pags}


def de_smarapd(bruto, cfg):
    textos = {}
    if bruto.get("textos"):
        caminho = Path(bruto["textos"])
        if not caminho.is_file():
            raise SystemExit(f"Arquivo de textos não encontrado: {caminho}")
        textos = _carregar(caminho)
    mov = _indexar_movimentacao(bruto["movimentacao"])
    emp = _indexar_empenho(bruto["empenho"], textos)
    anteriores = int((cfg.get("fonte") or {}).get("anos_anteriores", 2))
    apelidos = cfg.get("funcoes_alias") or {}
    saida = []
    ambiguos = 0
    sem = 0
    for ano_arquivo, caminho in sorted(_arquivos_pagamento(bruto, cfg).items()):
        # A janela é a do próprio exercício. Um ano a mais no índice não pode
        # mudar o casamento do ano corrente.
        anos = list(range(int(ano_arquivo) - anteriores, int(ano_arquivo) + 1))
        pagamentos_brutos = _carregar(caminho).get("Valores") or []
        for p in pagamentos_brutos:
            ano, flag = _escolher_ano(p, anos, mov, emp)
            if flag == "ambiguo":
                ambiguos += 1
            if ano is None:
                sem += 1
            doc = digitos(p.get("CPFCNPJ"))
            nro = int(p["NroEmpenho"])
            info = mov.get((ano, nro, doc), {}) if ano else {}
            itens = emp.get((ano, nro, doc), []) if ano else []
            curto, busca = _descricao(itens)
            if not curto:
                curto = limpar(info.get("acao")) or "(sem descrição no portal)"
                busca = curto
            orc = eh_orcamentaria(info.get("tipo"))
            if orc is None:
                # sem movimentação: modalidade vazia costuma ser extraorçamentário
                orc = bool(limpar(p.get("ModalidadeLicitacao")))
            area_nome, area_slug = classificar_funcao(info.get("funcao"), apelidos)
            if not orc:
                area_nome, area_slug = "Sem área definida", "sem-area"
            sub = info.get("sub") or ""
            if not sub:
                # se a "função" do portal era na verdade a subfunção, guarda esse nome
                nome_portal = limpar(info.get("funcao"))
                if nome_portal and classificar_funcao(nome_portal, apelidos)[1] == area_slug and nome_portal != area_nome:
                    sub = nome_portal
            modalidade = limpar(p.get("ModalidadeLicitacao")) or (itens[0]["modalidade"] if itens else "")
            fam = familia_modalidade(modalidade)
            if not orc:
                fam = "nao_informada"
            natureza = info.get("natureza") or ""
            bucket = _bucket(doc, orc, cfg)
            naturezas_folha = [digitos(x) for x in ((cfg.get("documentos") or {}).get("folha_naturezas") or [])]
            if orc and naturezas_folha and any(digitos(natureza).startswith(n) for n in naturezas_folha) and len(doc) == 11:
                bucket = "folha"
            saida.append({
                "id": int(p["ID"]),
                "data": data_int(p.get("DataPagamento")),
                "bruto": centavos(p.get("ValorTotal")),
                "descontos": centavos(p.get("Descontos")),
                "liquido": centavos(p.get("ValorLiquido")),
                "doc": doc,
                "doc_fmt": formatar_doc(doc),
                "nome": limpar(p.get("NomeFornecedor")) or "(sem nome)",
                "descricao": curto,
                "descricao_busca": busca,
                "area": area_nome,
                "area_slug": area_slug,
                "sub": sub or "Não informada",
                "orgao": info.get("orgao") or "Não informado",
                "natureza": natureza or "Não informada",
                "elemento": info.get("elemento") or "",
                "fonte": info.get("fonte") or "",
                "programa": info.get("programa") or "",
                "acao": info.get("acao") or "",
                "modalidade": modalidade,
                "familia": fam,
                "processo": limpar(p.get("NroProcesso")),
                "empenho": nro,
                "exercicio": ano or 0,
                "ano": int(ano_arquivo),
                "bucket": bucket,
                "tipo": "orcamentaria" if orc else "extraorcamentaria",
                "banco": limpar(p.get("Banco")),
                "ambiguo": flag == "ambiguo",
            })
    saida.sort(key=lambda r: (r["data"], r["id"]))
    print(f"  normalizados {len(saida)} · sem empenho {sem} · ano ambíguo {ambiguos}", flush=True)
    return saida


def de_csv(linhas, cfg):
    apelidos = cfg.get("funcoes_alias") or {}
    saida = []
    for i, row in enumerate(linhas, start=1):
        doc = digitos(row.get("documento"))
        data = data_int(row.get("data"))
        bruto = centavos(row.get("valor"))
        descontos = centavos(row.get("descontos"))
        liquido = centavos(row.get("liquido")) if limpar(row.get("liquido")) else bruto - descontos
        tipo = (row.get("tipo") or "").strip().lower()
        if tipo.startswith("extra"):
            orc = False
        elif tipo.startswith("orc"):
            orc = True
        else:
            orc = bool(limpar(row.get("funcao")))
        area_nome, area_slug = classificar_funcao(row.get("funcao"), apelidos)
        if row.get("area_slug"):
            area_slug = limpar(row.get("area_slug"))
            area_nome = limpar(row.get("area")) or area_nome
        if not orc:
            area_nome, area_slug = "Sem área definida", "sem-area"
        modalidade = limpar(row.get("modalidade"))
        desc = limpar(row.get("descricao")) or "(sem descrição)"
        bucket = _bucket(doc, orc, cfg)
        saida.append({
            "id": int(row["id"]) if str(row.get("id") or "").isdigit() else i,
            "data": data,
            "bruto": bruto,
            "descontos": descontos,
            "liquido": liquido,
            "doc": doc,
            "doc_fmt": formatar_doc(doc),
            "nome": limpar(row.get("nome")) or "(sem nome)",
            "descricao": desc[:600],
            "descricao_busca": desc[:2500],
            "area": area_nome,
            "area_slug": area_slug,
            "sub": limpar(row.get("subfuncao")) or "Não informada",
            "orgao": limpar(row.get("orgao")) or "Não informado",
            "natureza": limpar(row.get("natureza")) or "Não informada",
            "elemento": limpar(row.get("elemento")),
            "fonte": limpar(row.get("fonte")),
            "programa": limpar(row.get("programa")),
            "acao": limpar(row.get("acao")),
            "modalidade": modalidade,
            "familia": familia_modalidade(modalidade) if orc else "nao_informada",
            "processo": limpar(row.get("processo")),
            "empenho": int(row["empenho"]) if str(row.get("empenho") or "").isdigit() else 0,
            "exercicio": int(row["exercicio"]) if str(row.get("exercicio") or "").isdigit() else int(cfg["exercicio"]),
            "ano": int(str(data)[:4]) if data >= 19000101 else int(cfg["exercicio"]),
            "bucket": bucket,
            "tipo": "orcamentaria" if orc else "extraorcamentaria",
            "banco": limpar(row.get("banco")),
            "ambiguo": False,
        })
    saida.sort(key=lambda r: (r["data"], r["id"]))
    return saida
