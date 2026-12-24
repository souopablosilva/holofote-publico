"""Contrato dos JSON que o site estático lê."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .regras import BUCKETS, FAMILIAS, SCHEMA_PAG

CAMPOS_PAG = [
    "id", "data", "desc", "areaSlug", "sub", "fav", "docId", "org",
    "bruto", "descontos", "liquido", "mod", "fam", "proc", "bucket",
    "prog", "acao", "nat", "fonte", "empenho",
]


class ContratoJsonErro(ValueError):
    pass


def _erro(arquivo, msg):
    raise ContratoJsonErro(f"{arquivo}: {msg}")


def _ler(caminho):
    path = Path(caminho)
    if not path.is_file():
        raise ContratoJsonErro(f"{path}: arquivo ausente")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ContratoJsonErro(f"{path}: JSON inválido ({exc})") from exc


def validar_pag(doc, arquivo="pag.json"):
    if not isinstance(doc, dict):
        _erro(arquivo, "precisa ser um objeto")
    if "schemaVersion" not in doc:
        _erro(arquivo, 'falta o campo obrigatório "schemaVersion"')
    if doc["schemaVersion"] != SCHEMA_PAG:
        _erro(arquivo, f"schemaVersion {doc['schemaVersion']!r} não é {SCHEMA_PAG}")
    for chave in ("fields", "dicts", "rows"):
        if chave not in doc:
            _erro(arquivo, f'falta o campo obrigatório "{chave}"')
    if list(doc["fields"]) != CAMPOS_PAG:
        _erro(arquivo, "fields não bate com o contrato de pag.json")
    dicts = doc["dicts"]
    if not isinstance(dicts, dict):
        _erro(arquivo, "dicts precisa ser um objeto")
    for nome in ("desc", "areaSlug", "area", "fav", "docId"):
        if nome not in dicts or not isinstance(dicts[nome], list):
            _erro(arquivo, f'dicts.{nome} precisa ser uma lista')
    if not isinstance(doc["rows"], list):
        _erro(arquivo, "rows precisa ser uma lista")
    n = len(CAMPOS_PAG)
    fam_i = CAMPOS_PAG.index("fam")
    bucket_i = CAMPOS_PAG.index("bucket")
    for i, row in enumerate(doc["rows"]):
        if not isinstance(row, list) or len(row) != n:
            _erro(arquivo, f"rows[{i}] precisa ter {n} colunas")
        fam = row[fam_i]
        bucket = row[bucket_i]
        if not isinstance(fam, int) or not (0 <= fam < len(FAMILIAS)):
            _erro(arquivo, f"rows[{i}].fam fora da lista de famílias")
        if not isinstance(bucket, int) or not (0 <= bucket < len(BUCKETS)):
            _erro(arquivo, f"rows[{i}].bucket fora da lista de buckets")
    return True


def validar_municipio(doc, arquivo="municipio.json"):
    if not isinstance(doc, dict):
        _erro(arquivo, "precisa ser um objeto")
    for chave in ("id", "nome", "exercicio", "periodo", "portal", "textos", "anos"):
        if chave not in doc:
            _erro(arquivo, f'falta o campo obrigatório "{chave}"')
    if not isinstance(doc["anos"], list) or not doc["anos"]:
        _erro(arquivo, "anos precisa ser uma lista não vazia")
    return True


def validar_base(doc, arquivo="base.json"):
    if not isinstance(doc, dict):
        _erro(arquivo, "precisa ser um objeto")
    for chave in ("cidade", "periodo", "orc", "totais", "blocos", "meses", "areas"):
        if chave not in doc:
            _erro(arquivo, f'falta o campo obrigatório "{chave}"')
    for bucket in BUCKETS:
        if bucket not in (doc.get("blocos") or {}):
            _erro(arquivo, f'blocos.{bucket} ausente')
    return True


def _validar_receitas(doc, arquivo):
    receitas = doc.get("receitas")
    if receitas is None:
        return
    if not isinstance(receitas, list):
        _erro(arquivo, "receitas precisa ser uma lista")
    for i, rec in enumerate(receitas):
        if not isinstance(rec, dict):
            _erro(arquivo, f"receitas[{i}] precisa ser um objeto")
        if "ano" not in rec:
            _erro(arquivo, f'receitas[{i}] sem o campo "ano"')
        if rec.get("disponivel") is False:
            continue
        for chave in ("arrecadado", "previsto", "inicio", "fim", "fonte"):
            if chave not in rec:
                _erro(arquivo, f'receitas[{i}] sem o campo "{chave}"')
        if not isinstance(rec["arrecadado"], int) or not isinstance(rec["previsto"], int):
            _erro(arquivo, f"receitas[{i}] arrecadado e previsto precisam ser inteiros em centavos")


def _validar_comparativo(doc, arquivo):
    comparativo = doc.get("comparativo")
    if comparativo is None:
        return
    if not isinstance(comparativo, list):
        _erro(arquivo, "comparativo precisa ser uma lista")
    for i, linha in enumerate(comparativo):
        if not isinstance(linha, dict):
            _erro(arquivo, f"comparativo[{i}] precisa ser um objeto")
        for chave in ("ano", "gasto"):
            if chave not in linha:
                _erro(arquivo, f'comparativo[{i}] sem o campo "{chave}"')
        if linha.get("disponivel") is False:
            continue
        for chave in ("arrecadado", "arrecadado_no_corte", "saldo"):
            if chave not in linha:
                _erro(arquivo, f'comparativo[{i}] sem o campo "{chave}"')
        if linha["saldo"] != linha["arrecadado_no_corte"] - linha["gasto"]:
            _erro(arquivo, f"comparativo[{i}] saldo não bate com arrecadado_no_corte − gasto")


def validar_serie(doc, arquivo="serie.json"):
    if not isinstance(doc, dict):
        _erro(arquivo, "precisa ser um objeto")
    for chave in ("exercicio", "anos", "totais"):
        if chave not in doc:
            _erro(arquivo, f'falta o campo obrigatório "{chave}"')
    if not isinstance(doc["totais"], list) or not doc["totais"]:
        _erro(arquivo, "totais precisa ser uma lista não vazia")
    _validar_receitas(doc, arquivo)
    _validar_comparativo(doc, arquivo)
    return True


CAMPOS_TEMPO = (
    "primeiroPag", "ultimoPag", "mesesAtivos", "anosAtivos",
    "inicioSerie", "serieDe", "serieAte",
)
_DATA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _validar_tempo(tempo, arquivo, indice):
    if tempo is None:
        return
    if not isinstance(tempo, dict):
        _erro(arquivo, f"item[{indice}].tempo precisa ser um objeto ou nulo")
    for chave in CAMPOS_TEMPO:
        if chave not in tempo:
            _erro(arquivo, f'item[{indice}].tempo sem o campo "{chave}"')
    for chave in ("primeiroPag", "ultimoPag"):
        valor = tempo[chave]
        if not isinstance(valor, str) or not _DATA_ISO.match(valor):
            _erro(arquivo, f"item[{indice}].tempo.{chave} precisa ser YYYY-MM-DD")
    if tempo["primeiroPag"] > tempo["ultimoPag"]:
        _erro(arquivo, f"item[{indice}].tempo.primeiroPag depois de ultimoPag")
    for chave in ("mesesAtivos", "anosAtivos", "serieDe", "serieAte"):
        if not isinstance(tempo[chave], int) or isinstance(tempo[chave], bool):
            _erro(arquivo, f"item[{indice}].tempo.{chave} precisa ser inteiro")
    if tempo["mesesAtivos"] < 1 or tempo["anosAtivos"] < 1:
        _erro(arquivo, f"item[{indice}].tempo precisa ter mês e ano ativos")
    if tempo["anosAtivos"] > tempo["mesesAtivos"]:
        _erro(arquivo, f"item[{indice}].tempo.anosAtivos maior que mesesAtivos")
    if not isinstance(tempo["inicioSerie"], bool):
        _erro(arquivo, f"item[{indice}].tempo.inicioSerie precisa ser booleano")
    if tempo["serieDe"] > tempo["serieAte"]:
        _erro(arquivo, f"item[{indice}].tempo.serieDe depois de serieAte")
    ano_primeiro = int(tempo["primeiroPag"][:4])
    if tempo["inicioSerie"] != (ano_primeiro == tempo["serieDe"]):
        _erro(arquivo, f"item[{indice}].tempo.inicioSerie não bate com o ano de primeiroPag")


def validar_emp(doc, arquivo="emp.json"):
    if not isinstance(doc, list):
        _erro(arquivo, "precisa ser uma lista")
    if doc:
        item = doc[0]
        for chave in ("id", "nome", "doc", "bruto", "n", "blocos"):
            if chave not in item:
                _erro(arquivo, f'item sem o campo "{chave}"')
    for i, item in enumerate(doc):
        if not isinstance(item, dict):
            _erro(arquivo, f"item[{i}] precisa ser um objeto")
        if "tempo" in item:
            _validar_tempo(item.get("tempo"), arquivo, i)
    return True


def validar_alertas(doc, arquivo="alertas.json"):
    if not isinstance(doc, dict):
        _erro(arquivo, "precisa ser um objeto")
    for chave in ("faixas", "regras", "itens"):
        if chave not in doc:
            _erro(arquivo, f'falta o campo obrigatório "{chave}"')
    if not isinstance(doc["itens"], list):
        _erro(arquivo, "itens precisa ser uma lista")
    return True


def validar_assumidos_arquivo(doc, arquivo="assumidos.json"):
    from .assumidos import AssumidosErro, validar_assumidos
    try:
        validar_assumidos(doc, arquivo)
    except AssumidosErro as exc:
        raise ContratoJsonErro(str(exc))
    return True


VALIDADORES = {
    "assumidos.json": validar_assumidos_arquivo,
    "pag.json": validar_pag,
    "municipio.json": validar_municipio,
    "base.json": validar_base,
    "serie.json": validar_serie,
    "emp.json": validar_emp,
    "alertas.json": validar_alertas,
}


def validar_pasta(pasta):
    pasta = Path(pasta)
    erros = []
    for nome, fn in VALIDADORES.items():
        caminho = pasta / nome
        try:
            fn(_ler(caminho), str(caminho))
        except ContratoJsonErro as exc:
            erros.append(str(exc))
    atual = pasta / "assumidos.json"
    if atual.is_file() and (pasta / "base.json").is_file():
        from .assumidos import AssumidosErro, validar_assumidos
        try:
            validar_assumidos(_ler(atual), str(atual), _ler(pasta / "base.json")["orc"]["bruto"])
        except AssumidosErro as exc:
            erros.append(str(exc))
    anos = pasta / "anos"
    if anos.is_dir():
        for pag in sorted(anos.glob("*/pag.json")):
            try:
                validar_pag(_ler(pag), str(pag))
            except ContratoJsonErro as exc:
                erros.append(str(exc))
        for emp in sorted(anos.glob("*/emp.json")):
            try:
                validar_emp(_ler(emp), str(emp))
            except ContratoJsonErro as exc:
                erros.append(str(exc))
        for doc_ano in sorted(anos.glob("*/assumidos.json")):
            try:
                validar_assumidos_arquivo(_ler(doc_ano), str(doc_ano))
                base_ano = doc_ano.parent / "base.json"
                if base_ano.is_file():
                    from .assumidos import AssumidosErro, validar_assumidos
                    try:
                        validar_assumidos(_ler(doc_ano), str(doc_ano), _ler(base_ano)["orc"]["bruto"])
                    except AssumidosErro as exc:
                        raise ContratoJsonErro(str(exc))
            except ContratoJsonErro as exc:
                erros.append(str(exc))
    return erros


def validar_ou_sair(pasta):
    erros = validar_pasta(pasta)
    if erros:
        raise SystemExit("Contrato JSON falhou:\n- " + "\n- ".join(erros))
    return True
