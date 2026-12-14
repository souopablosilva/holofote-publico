"""Consulta cadastral pública de CNPJ, com cache em disco.

Tenta a BrasilAPI e, se ela falhar, a Minha Receita. Não é dado da prefeitura:
é o cadastro aberto da Receita, usado só para idade da empresa, porte, CNAE,
sócios e endereço. Erro de rede vira um buraco no cache, e a regra correspondente
simplesmente não gera alerta.
"""
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "HolofotePublico/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def _normalizar(bruto):
    if not isinstance(bruto, dict) or bruto.get("message") or bruto.get("erro"):
        return {"erro": True}
    qsa = bruto.get("qsa") or []
    socios = []
    for s in qsa:
        nome = (s.get("nome_socio") or s.get("nome") or "").strip()
        if nome:
            socios.append({
                "nome": nome,
                "cpf": (s.get("cnpj_cpf_do_socio") or "").strip(),
            })
    tipo_log = (bruto.get("descricao_tipo_de_logradouro") or "").strip()
    log = (bruto.get("logradouro") or "").strip()
    num = (bruto.get("numero") or "").strip()
    mun = (bruto.get("municipio") or "").strip()
    uf = (bruto.get("uf") or "").strip()
    num_limpo = "".join(ch for ch in num.lower() if ch.isalnum())
    if not log or num_limpo in ("", "sn"):
        endereco = ""
    else:
        rua = " ".join(p for p in (tipo_log, log) if p).strip()
        endereco = ", ".join(p for p in (f"{rua}, {num}".strip(", "), mun, uf) if p)
        endereco = " ".join(endereco.lower().split())
    mei = bool(bruto.get("opcao_pelo_mei")) or str(bruto.get("porte") or "").upper() == "MEI"
    natureza = " ".join(
        p for p in (
            str(bruto.get("codigo_natureza_juridica") or ""),
            bruto.get("descricao_natureza_juridica") or bruto.get("natureza_juridica") or "",
        ) if p
    ).strip()
    ident = bruto.get("identificador_matriz_filial")
    return {
        "erro": False,
        "razao": bruto.get("razao_social") or "",
        "abertura": (bruto.get("data_inicio_atividade") or "")[:10],
        "mei": mei,
        "porte": bruto.get("porte") or "",
        "cnae": bruto.get("cnae_fiscal") or "",
        "cnae_descricao": bruto.get("cnae_fiscal_descricao") or "",
        "socios": socios,
        "endereco": endereco,
        "filial": ident in (2, "2", "FILIAL"),
        "natureza": natureza,
    }


def _consultar(cnpj, pasta):
    destino = pasta / f"{cnpj}.json"
    if destino.exists():
        try:
            return cnpj, json.loads(destino.read_text())
        except json.JSONDecodeError:
            pass
    urls = (
        f"https://brasilapi.com.br/api/cnpj/v1/{cnpj}",
        f"https://minhareceita.org/{cnpj}",
    )
    info = {"erro": True}
    for url in urls:
        try:
            info = _normalizar(_get(url))
            if not info.get("erro"):
                break
        except Exception:
            info = {"erro": True}
        time.sleep(0.2)
    destino.write_text(json.dumps(info, ensure_ascii=False))
    return cnpj, info


def enriquecer(docs, cache_dir):
    pasta = Path(cache_dir)
    pasta.mkdir(parents=True, exist_ok=True)
    if not docs:
        return {}
    print(f"  consultando {len(docs)} CNPJs (cache em {pasta})", flush=True)
    mapa = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futuros = [pool.submit(_consultar, doc, pasta) for doc in docs]
        feitos = 0
        for fut in as_completed(futuros):
            doc, info = fut.result()
            mapa[doc] = info
            feitos += 1
            if feitos % 40 == 0:
                print(f"  CNPJ {feitos}/{len(docs)}", flush=True)
    ok = sum(1 for v in mapa.values() if v and not v.get("erro"))
    print(f"  CNPJ com ficha: {ok} de {len(docs)}", flush=True)
    return mapa
