"""Adaptador do portal PAI / SMARAPD.

Muitas prefeituras paulistas publicam no mesmo software. A URL muda; o contrato
do POST modulovisao/filter não. As visões (pagamentos, movimentação, empenho)
são descobertas no MenuPortal pelo título, e a config pode forçar a chave.
"""
import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# Nome em fonte.tipo. O registro acha este módulo sozinho.
TIPO = "smarapd"

# Títulos variam de prefeitura para prefeitura. São sinônimos do mesmo módulo, não um município.
ALVOS = (
    ("pagamentos", ("despesas de pagamento", "despesa por fornecedor")),
    ("movimentacao", ("movimentacao da despesa", "movimento da despesa")),
    ("empenho", ("empenho analitico",)),
)

# Receita não entra em ALVOS: município sem essa visão continua publicando o gasto.
PISTAS_RECEITA = ("receita analitica", "receitas analiticas")


def _dobrar(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def _abrir(url, origem, dados=None, timeout=300):
    headers = {
        "Origin": origem,
        "Referer": origem.rstrip("/") + "/",
        "User-Agent": "HolofotePublico/1.0 (portal cidadao; +https://github.com/souopablosilva/holofote-publico)",
        "Accept": "application/json",
    }
    body = None
    if dados is not None:
        body = json.dumps(dados).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    ultimo = None
    for tentativa in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except Exception as exc:
            ultimo = exc
            time.sleep(2 ** tentativa)
    raise RuntimeError(f"Falha ao consultar {url}: {ultimo}")


def _origem(url):
    # https://host/... → https://host
    m = re.match(r"https?://[^/]+", url.strip())
    if not m:
        raise SystemExit(f"URL do portal inválida: {url}")
    return m.group(0)


def _andar(no, saida):
    if isinstance(no, dict):
        uri = no.get("URI") or ""
        m = re.search(r"/dinamico/([^/]+)/([^/?#]+)", uri)
        if m:
            saida.append({
                "titulo": (no.get("Titulo") or "").strip(),
                "chave": m.group(1),
                "visao": m.group(2),
                "uri": uri,
            })
        for v in no.values():
            if isinstance(v, (dict, list)):
                _andar(v, saida)
    elif isinstance(no, list):
        for item in no:
            _andar(item, saida)


def _visao_receita(itens, fonte=None):
    forcar = ((fonte or {}).get("visoes") or {}).get("receitas")
    if forcar:
        return {"chave": forcar["chave"], "visao": forcar["visao"], "titulo": "receitas"}
    for item in itens:
        titulo = _dobrar(item["titulo"])
        if any(p in titulo for p in PISTAS_RECEITA):
            return item
    return None


def descobrir(url):
    origem = _origem(url)
    menu = _abrir(origem + "/paiportalserver/MenuPortal", origem, timeout=60)
    itens = []
    _andar(menu, itens)
    achados = {}
    for chave, pistas in ALVOS:
        for item in itens:
            titulo = _dobrar(item["titulo"])
            if any(p in titulo for p in pistas):
                achados[chave] = item
                break
    receita = _visao_receita(itens)
    if receita:
        achados["receitas"] = receita
    return origem, achados, itens


def sondar(url, exercicio):
    """Uma página de cada visão, para testar outro município sem baixar o ano."""
    origem, achados, itens = descobrir(url)
    print(f"Portal {origem}")
    print(f"Itens de menu com visão dinâmica: {len(itens)}")
    for chave, _ in ALVOS:
        item = achados.get(chave)
        if not item:
            print(f"  {chave}: não achei pelo título")
            continue
        corpo = {
            "ChaveModulo": item["chave"],
            "NomeVisao": item["visao"],
            "Filtros": [],
            "Exercicio": int(exercicio),
            "Pagina": 1,
            "QuantidadeRegistros": 1,
            "Ordenacao": [],
        }
        dados = _abrir(origem + "/paiportalserver/modulovisao/filter", origem, corpo, timeout=90)
        n = dados.get("QuantidadeRegistros")
        cols = list((dados.get("Valores") or [{}])[0].keys())[:8]
        print(f"  {chave}: {item['chave']}/{item['visao']} · {n} registros · {item['titulo']}")
        print(f"    colunas: {', '.join(cols)}")
    return achados


def _baixar_um(origem, item, exercicio, destino):
    destino = Path(destino)
    if destino.exists() and destino.stat().st_size > 100:
        try:
            pronto = json.loads(destino.read_text())
            vals = pronto.get("Valores") or []
            if vals and pronto.get("QuantidadeRegistros") == len(vals):
                print(f"  cache {destino.name} ({len(vals)} registros)", flush=True)
                return destino
        except json.JSONDecodeError:
            pass
    corpo = {
        "ChaveModulo": item["chave"],
        "NomeVisao": item["visao"],
        "Filtros": [],
        "Exercicio": int(exercicio),
        "Pagina": 1,
        "QuantidadeRegistros": 200000,
        "Ordenacao": [],
    }
    print(f"  baixando {item['chave']}/{item['visao']} {exercicio}…", flush=True)
    dados = _abrir(origem + "/paiportalserver/modulovisao/filter", origem, corpo, timeout=300)
    vals = dados.get("Valores") or []
    total = dados.get("QuantidadeRegistros")
    if total and len(vals) < total:
        raise RuntimeError(
            f"{item['visao']} {exercicio} veio incompleto: {len(vals)} de {total}. "
            "Aumente a página ou rode de novo."
        )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(dados, ensure_ascii=False))
    print(f"  ok {destino.name} ({len(vals)} registros)", flush=True)
    return destino


def _cache_pronto(destino):
    destino = Path(destino)
    if not destino.exists() or destino.stat().st_size <= 100:
        return False
    try:
        pronto = json.loads(destino.read_text())
    except json.JSONDecodeError:
        return False
    vals = pronto.get("Valores") or []
    return bool(vals) and pronto.get("QuantidadeRegistros") == len(vals)


def _tarefas(cfg, cache):
    """Pagamentos dos exercícios da config. Movimentação e empenho cobrem a janela de cada um.

    Com ONDEFOI_SO_EXERCICIO=1 (atualização semanal) só entra o ano corrente.
    """
    from pipeline.historico import anos_para_buscar

    fonte = cfg["fonte"]
    anteriores = int(fonte.get("anos_anteriores", 2))
    anos_pag = anos_para_buscar(cfg)
    anos_mov = list(range(min(anos_pag) - anteriores, max(anos_pag) + 1))
    tarefas = [("pagamentos", y, cache / f"pagamentos-{y}.json") for y in anos_pag]
    for y in anos_mov:
        tarefas.append(("movimentacao", y, cache / f"movimentacao-{y}.json"))
        tarefas.append(("empenho", y, cache / f"empenho-{y}.json"))
    return anos_pag, anos_mov, tarefas


def _caminhos(cfg, cache, anos_pag, anos_mov, origem):
    return {
        "origem": origem,
        "pagamentos": {y: cache / f"pagamentos-{y}.json" for y in anos_pag},
        "movimentacao": {y: cache / f"movimentacao-{y}.json" for y in anos_mov},
        "empenho": {y: cache / f"empenho-{y}.json" for y in anos_mov},
        "textos": (cfg.get("fonte") or {}).get("textos"),
    }


def buscar(cfg, raiz):
    """Baixa (ou reusa o cache) e devolve os caminhos dos JSON brutos.

    Vários exercícios saem em sequência, com uma pausa entre pedidos novos.
    Um exercício só (o caso da semana) continua em paralelo, como antes.
    """
    fonte = cfg["fonte"]
    url = fonte["url"]
    cache = Path(raiz) / "cache" / cfg["id"]
    cache.mkdir(parents=True, exist_ok=True)
    anos_pag, anos_mov, tarefas = _tarefas(cfg, cache)
    if all(_cache_pronto(dest) for _, _, dest in tarefas):
        print("  cache completo, sem consultar o portal", flush=True)
        return _caminhos(cfg, cache, anos_pag, anos_mov, url.rstrip("/"))
    origem, achados, _ = descobrir(url)
    visoes = dict(achados)
    for chave, forcar in (fonte.get("visoes") or {}).items():
        visoes[chave] = {"chave": forcar["chave"], "visao": forcar["visao"], "titulo": chave}
    faltando = [k for k, _ in ALVOS if k not in visoes]
    if faltando:
        raise SystemExit(
            "Não achei estas visões no menu do portal: "
            + ", ".join(faltando)
            + ". Informe fonte.visoes na config do município."
        )
    if len(anos_pag) == 1:
        with ThreadPoolExecutor(max_workers=3) as pool:
            futuros = [
                pool.submit(_baixar_um, origem, visoes[tipo], y, dest)
                for tipo, y, dest in tarefas
            ]
            for fut in as_completed(futuros):
                fut.result()
    else:
        baixou = False
        for tipo, y, dest in tarefas:
            if _cache_pronto(dest):
                pronto = json.loads(Path(dest).read_text())
                print(f"  cache {Path(dest).name} ({len(pronto.get('Valores') or [])} registros)", flush=True)
                continue
            if baixou:
                time.sleep(2)
            _baixar_um(origem, visoes[tipo], y, dest)
            baixou = True
    return _caminhos(cfg, cache, anos_pag, anos_mov, origem)


def pagamentos(cfg, raiz):
    """Lista normalizada. É o que o registro chama."""
    from pipeline.normalizar import de_smarapd
    if not (cfg.get("fonte") or {}).get("url"):
        raise SystemExit("fonte.url é obrigatória para o adaptador smarapd.")
    return de_smarapd(buscar(cfg, raiz), cfg)


def receitas(cfg, raiz):
    """Arrecadação orçamentária por exercício. Cache em cache/<id>/receitas-<ano>.json.

    Sem a visão no menu, devolve lista vazia: o gasto segue publicado e a
    tela de comparar anos mostra o estado indisponível.
    """
    from pipeline.historico import anos_para_buscar
    from pipeline.receitas import agregar_visao

    fonte = cfg.get("fonte") or {}
    if not fonte.get("url"):
        raise SystemExit("fonte.url é obrigatória para o adaptador smarapd.")
    cache = Path(raiz) / "cache" / cfg["id"]
    cache.mkdir(parents=True, exist_ok=True)
    anos = anos_para_buscar(cfg)
    destinos = {y: cache / f"receitas-{y}.json" for y in anos}
    faltam = [y for y, dest in destinos.items() if not _cache_pronto(dest)]
    visao = None
    origem = fonte["url"].rstrip("/")
    if faltam:
        origem, achados, itens = descobrir(fonte["url"])
        visao = _visao_receita(itens, fonte) or achados.get("receitas")
        if not visao:
            print("  receitas: o menu do portal não tem Receita Analítica", flush=True)
            return []
        baixou = False
        for ano in anos:
            dest = destinos[ano]
            if _cache_pronto(dest):
                print(f"  cache {dest.name}", flush=True)
                continue
            if baixou:
                time.sleep(2)
            _baixar_um(origem, visao, ano, dest)
            baixou = True
    saida = []
    for ano in anos:
        dest = destinos[ano]
        if not _cache_pronto(dest):
            continue
        valores = json.loads(dest.read_text(encoding="utf-8")).get("Valores") or []
        saida.append(agregar_visao(valores, ano, cfg))
    return saida
