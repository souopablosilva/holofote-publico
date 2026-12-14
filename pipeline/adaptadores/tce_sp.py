"""Adaptador do Portal da Transparência Municipal do TCE-SP.

Não substitui o SMARAPD. Serve de fonte de comparação: a config do município
lista as cidades e os anos. O arquivo é o CSV "Despesa Detalhada" de cada
município (zip), publicado em transparencia.tce.sp.gov.br.

Cada linha é um evento (empenhado, liquidado, pago, anulação), não um
pagamento do portal da prefeitura. Há histórico do empenho e CNPJ do
fornecedor pessoa jurídica. O CPF de pessoa física vem mascarado.
"""
import csv
import io
import time
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

from pipeline.cortesia import repetir

from pipeline.funcoes import classificar_funcao
from pipeline.numeros import centavos, data_int, digitos, familia_modalidade, formatar_doc, limpar

TIPO = "tce-sp"
BASE_PADRAO = "https://transparencia.tce.sp.gov.br"


def _baixar(url, destino):
    destino = Path(destino)
    if destino.exists() and destino.stat().st_size > 1000:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": "HolofotePublico/1.0"})

    def uma():
        with urlopen(req, timeout=180) as resp:
            return resp.read()

    try:
        blob = repetir(uma)
    except Exception as exc:
        print(f"  TCE sem arquivo {url}: {exc}", flush=True)
        return None
    if blob[:2] != b"PK":
        print(f"  TCE resposta inesperada em {url}", flush=True)
        return None
    destino.write_bytes(blob)
    time.sleep(1)
    return destino


def _linhas(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        nome = next(n for n in zf.namelist() if n.endswith(".csv"))
        with zf.open(nome) as bruto:
            texto = io.TextIOWrapper(bruto, encoding="latin-1", newline="")
            yield from csv.DictReader(texto, delimiter=";")


def _cnpj(identificador):
    texto = identificador or ""
    if "CNPJ" not in texto.upper():
        return ""
    doc = digitos(texto)
    return doc if len(doc) == 14 else ""


def resumo_mensal(cfg, raiz, slug, orgao_contem=""):
    """Soma empenhado, liquidado e pago de uma cidade, por mês. Lê o zip em cache."""
    fonte = cfg.get("fonte") or {}
    base = (fonte.get("base_url") or BASE_PADRAO).rstrip("/")
    anos = [int(a) for a in (fonte.get("exercicios") or [])]
    filtro = (orgao_contem or "").strip().upper()
    cache = Path(raiz) / "cache" / "tce-sp"
    mapa = {"Valor Pago": "pago", "Empenhado": "empenhado", "Valor Liquidado": "liquidado", "Anulação": "anulacao"}
    totais = {}
    for ano in anos:
        url = f"{base}/sites/default/files/csv/despesas-{slug}-{ano}.zip"
        caminho = _baixar(url, cache / f"despesas-{slug}-{ano}.zip")
        if caminho is None:
            continue
        for row in _linhas(caminho):
            orgao = (row.get("ds_orgao") or "").upper()
            if filtro and filtro not in orgao:
                continue
            chave = mapa.get(row.get("tp_despesa"))
            if not chave:
                continue
            mes = int(row.get("mes_referencia") or 0)
            slot = totais.setdefault(mes, {"pago": 0, "empenhado": 0, "liquidado": 0, "anulacao": 0})
            slot[chave] += centavos(row.get("vl_despesa"))
    return totais


def pagamentos(cfg, raiz):
    """Lista normalizada dos eventos 'Valor Pago' das cidades pedidas.

    A config usa fonte.municipios = [{slug, nome}] e fonte.exercicios.
    orgao_contem, se existir, fica só com órgãos cujo nome contém o texto
    (em Paulínia, PREFEITURA, para não misturar câmara e previdência).
    """
    fonte = cfg.get("fonte") or {}
    base = (fonte.get("base_url") or BASE_PADRAO).rstrip("/")
    anos = [int(a) for a in (fonte.get("exercicios") or [cfg.get("exercicio")])]
    cidades = fonte.get("municipios") or []
    if not cidades:
        raise SystemExit("O adaptador tce-sp precisa de fonte.municipios na config.")
    filtro = (fonte.get("orgao_contem") or "").strip().upper()
    cache = Path(raiz) / "cache" / "tce-sp"
    apelidos = cfg.get("funcoes_alias") or {}
    saida = []
    seq = 0
    for cidade in cidades:
        slug = cidade["slug"] if isinstance(cidade, dict) else cidade
        nome = cidade.get("nome") if isinstance(cidade, dict) else slug
        for ano in anos:
            url = f"{base}/sites/default/files/csv/despesas-{slug}-{ano}.zip"
            caminho = _baixar(url, cache / f"despesas-{slug}-{ano}.zip")
            if caminho is None:
                continue
            print(f"  TCE {nome} {ano}", flush=True)
            for row in _linhas(caminho):
                if row.get("tp_despesa") != "Valor Pago":
                    continue
                orgao = limpar(row.get("ds_orgao"))
                if filtro and filtro not in orgao.upper():
                    continue
                doc = _cnpj(row.get("identificador_despesa"))
                historico = limpar(row.get("historico_despesa")) or limpar(row.get("ds_elemento"))
                area_nome, area_slug = classificar_funcao(row.get("ds_funcao_governo"), apelidos)
                seq += 1
                saida.append({
                    "id": seq,
                    "data": data_int(row.get("dt_emissao_despesa")),
                    "bruto": centavos(row.get("vl_despesa")),
                    "descontos": 0,
                    "liquido": centavos(row.get("vl_despesa")),
                    "doc": doc,
                    "doc_fmt": formatar_doc(doc),
                    "nome": limpar(row.get("ds_despesa")) or "(sem nome)",
                    "descricao": historico[:600],
                    "descricao_busca": historico[:2500],
                    "area": area_nome,
                    "area_slug": area_slug,
                    "sub": limpar(row.get("ds_subfuncao_governo")) or "Não informada",
                    "orgao": orgao or "Não informado",
                    "natureza": limpar(row.get("ds_elemento")) or "",
                    "elemento": limpar(row.get("ds_elemento")) or "",
                    "fonte": limpar(row.get("ds_fonte_recurso")) or "",
                    "programa": limpar(row.get("ds_programa")) or "",
                    "acao": limpar(row.get("ds_acao")) or "",
                    "modalidade": limpar(row.get("ds_modalidade_lic")) or "",
                    "familia": familia_modalidade(row.get("ds_modalidade_lic")),
                    "processo": "",
                    "empenho": int(digitos(row.get("nr_empenho")) or 0),
                    "exercicio": int(row.get("ano_exercicio") or ano),
                    "bucket": "fornecedor",
                    "tipo": "orcamentaria",
                    "banco": "",
                    "ambiguo": False,
                    "municipio": nome,
                    "municipio_slug": slug,
                    "mes": int(row.get("mes_referencia") or 0),
                })
    print(f"  TCE pagamentos (valor pago): {len(saida)}", flush=True)
    return saida
