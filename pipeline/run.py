"""Um comando: busca → normaliza → valida → agrega → alertas."""
import json
import shutil
import sys
from pathlib import Path

from .saida import pasta_dados, raiz_publicacao
from .schema_site import validar_ou_sair
from .adaptadores.registro import descobrir
from .adaptadores.smarapd import sondar
from .agregar import _pncp, montar
from .contrato import rodar as rodar_contrato
from .cruzamentos import cruzar
from .regiao import comparar as comparar_regiao
from .alertas import documentos_para_consulta, publicar, regras_cnpj, sem_cnpj
from .cnpj_publico import enriquecer
from .ia import aplicar as aplicar_ia
from .ia import candidatos as candidatos_ia
from .ia import config_ia, gravar_candidatos, ler_rotulos, rotulos_da_api

RAIZ = Path(__file__).resolve().parents[1]


def _caminho(p):
    if not p:
        return None
    path = Path(p)
    return path if path.is_absolute() else RAIZ / path


def carregar_config(arquivo):
    path = _caminho(arquivo)
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if "id" not in cfg or "exercicio" not in cfg or "nome" not in cfg:
        raise SystemExit("A config precisa de id, nome e exercicio.")
    fonte = cfg.get("fonte") or {}
    if fonte.get("textos"):
        fonte["textos"] = str(_caminho(fonte["textos"]))
    if fonte.get("pncp"):
        fonte["pncp"] = str(_caminho(fonte["pncp"]))
    if fonte.get("arquivo"):
        fonte["arquivo"] = str(_caminho(fonte["arquivo"]))
    cfg["fonte"] = fonte
    ia = cfg.get("ia") or {}
    for chave in ("candidatos", "rotulos"):
        if ia.get(chave):
            ia[chave] = str(_caminho(ia[chave]))
    cfg["ia"] = ia
    return cfg


def _reais(centavos):
    texto = f"{centavos / 100:,.2f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def validar(pagamentos, cfg, totais):
    from .historico import fonte_do_ano, partir, totais_de, validar_todos

    print(
        f"  {totais['n']} pagamentos · orçamentário {_reais(totais['orc'])} · "
        f"extra {_reais(totais['extra'])} · {totais['inicio']} a {totais['fim']}"
    )
    por = partir(pagamentos, cfg)
    for ano in sorted(por):
        t = totais_de(por[ano])
        print(
            f"  {ano}: {t['n']} pagamentos · orçamentário {_reais(t['orc'])} · "
            f"extra {_reais(t['extra'])} · fonte: {fonte_do_ano(cfg, ano)}",
            flush=True,
        )
    erros = validar_todos(por, cfg)
    if erros:
        raise SystemExit("Os totais não bateram:\n- " + "\n- ".join(erros))
    if cfg.get("esperado"):
        print("  totais conferem com a config", flush=True)


def _mapa_fornecedores(rows):
    mapa = {}
    for p in rows:
        if p["bucket"] != "fornecedor" or p["bruto"] <= 0 or not p.get("doc"):
            continue
        mapa[p["doc"]] = mapa.get(p["doc"], 0) + p["bruto"]
    return mapa


def _anterior(por_ano, ano, raiz, cfg=None):
    from .historico import ler_resumos

    if (ano - 1) in por_ano:
        return _mapa_fornecedores(por_ano[ano - 1])
    for res in ler_resumos(raiz, cfg=cfg):
        if int(res.get("ano") or 0) == ano - 1:
            return {f["doc"]: f["bruto"] for f in res.get("fornecedores") or []}
    return {}


def _gravar_outros_anos(por_ano, cfg, raiz, rc):
    from .agregar import montar
    from .alertas import publicar, regra_crescimento, regra_pico_eleitoral
    from .historico import gravar_resumo, resumo_de

    exercicio = int(cfg["exercicio"])
    for ano in sorted(por_ano):
        if ano == exercicio:
            continue
        rows = por_ano[ano]
        cfg_ano = dict(cfg)
        cfg_ano["_ano_partida"] = ano
        hist = regra_crescimento(
            rows, rc["crescimento_repentino"], cfg,
            anterior=_anterior(por_ano, ano, raiz, cfg), ano_alvo=ano,
        )
        hist += regra_pico_eleitoral(rows, rc["pico_pre_eleitoral"], cfg)
        publicados, resumo = publicar(hist, cfg)
        pasta = pasta_dados(raiz, cfg) / "anos" / str(ano)
        montar(rows, cfg_ano, publicados, resumo, raiz, pasta=pasta, completo=False)
        gravar_resumo(raiz, resumo_de(rows, cfg, ano), cfg)
        print(f"  ano {ano}: {len(publicados)} alertas de histórico", flush=True)


def _espelhar_ano(raiz, ano, cfg=None):
    dest = pasta_dados(raiz, cfg) / "anos" / str(ano)
    dest.mkdir(parents=True, exist_ok=True)
    for nome in ("base.json", "pag.json", "emp.json", "alertas.json"):
        origem = pasta_dados(raiz, cfg) / nome
        if origem.is_file():
            shutil.copyfile(origem, dest / nome)


def executar(cfg, raiz=None):
    """Gera data/ a partir da config. raiz é a pasta do repositório (cache e saída)."""
    raiz = Path(raiz) if raiz is not None else RAIZ
    fonte = cfg.get("fonte") or {}
    tipo = fonte.get("tipo")
    adaptadores = descobrir()
    fn = adaptadores.get(tipo)
    if fn is None:
        nomes = ", ".join(sorted(adaptadores)) or "(nenhum)"
        raise SystemExit(f"Adaptador \"{tipo}\" não está na pasta. Encontrei: {nomes}")
    from .alertas import _cfg as juntar_regras
    from .alertas import regra_crescimento, regra_pico_eleitoral
    from .historico import (
        gravar_emp_anos, gravar_resumo, gravar_tempo, ler_resumos, partir, publicar_serie, resumo_de, so_exercicio,
    )

    print(f"Município {cfg['nome']} · fonte {tipo}", flush=True)
    print("Buscando e normalizando…", flush=True)
    pagamentos = fn(cfg, raiz)
    por_ano = partir(pagamentos, cfg)
    exercicio = int(cfg["exercicio"])
    atual = por_ano.get(exercicio, [])
    rc = juntar_regras(cfg)
    if not so_exercicio() and any(ano != exercicio for ano in por_ano):
        print("Anos anteriores…", flush=True)
        _gravar_outros_anos(por_ano, cfg, raiz, rc)
    datas = [p["data"] for p in atual if p["data"]]
    cfg["periodo_fim"] = max(datas) if datas else 0
    print("Alertas…", flush=True)
    base_alertas = sem_cnpj(atual, cfg)
    mapa = {}
    if (cfg.get("cnpj") or {}).get("habilitado", True) and tipo:
        docs = documentos_para_consulta(atual, base_alertas, cfg)
        mapa = enriquecer(docs, raiz / "cache" / "cnpj")
        base_alertas = base_alertas + regras_cnpj(atual, mapa, cfg)
    ia = config_ia(cfg)
    if ia["habilitada"]:
        print("Camada de IA…", flush=True)
        doc = candidatos_ia(atual, mapa, cfg)
        if ia.get("candidatos"):
            gravar_candidatos(doc, ia["candidatos"])
        if ia["modo"] == "api":
            rotulos = rotulos_da_api(doc, raiz / "cache" / "ia")
        elif ia["modo"] == "arquivo":
            rotulos = ler_rotulos(ia.get("rotulos"))
            print(f"  rótulos de IA lidos: {len(rotulos)}", flush=True)
        else:
            raise SystemExit("ia.modo deve ser \"arquivo\" ou \"api\".")
        base_alertas = aplicar_ia(base_alertas, atual, rotulos, cfg)
    regiao_doc, alertas_regiao = comparar_regiao(cfg, raiz, atual, mapa)
    if alertas_regiao:
        base_alertas = base_alertas + alertas_regiao
    ids_pncp = set()
    try:
        ligacoes = _pncp((cfg.get("fonte") or {}).get("pncp"))["proc"].get("porPag") or {}
        ids_pncp = {int(k) for k in ligacoes if str(k).isdigit()}
    except Exception:
        ids_pncp = set()
    alertas_cruz, diario_doc = cruzar(cfg, raiz, atual, mapa, ids_pncp)
    if alertas_cruz:
        base_alertas = base_alertas + alertas_cruz
    base_alertas = base_alertas + regra_crescimento(
        atual, rc["crescimento_repentino"], cfg,
        anterior=_anterior(por_ano, exercicio, raiz, cfg), ano_alvo=exercicio,
    )
    base_alertas = base_alertas + regra_pico_eleitoral(atual, rc["pico_pre_eleitoral"], cfg)
    publicados, resumo = publicar(base_alertas, cfg)
    print(f"  {len(publicados)} alertas publicados em {len(resumo)} regras", flush=True)
    for r in resumo:
        print(f"    {r['n']:4}  {r['id']}")
    print("Gerando JSON do site…", flush=True)
    totais = montar(atual, cfg, publicados, resumo, raiz)
    dados = pasta_dados(raiz, cfg)
    dados.mkdir(parents=True, exist_ok=True)
    regiao_path = dados / "regiao.json"
    regiao_path.write_text(
        json.dumps(regiao_doc or {"habilitada": False}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  regiao.json {regiao_path.stat().st_size}", flush=True)
    diario_path = dados / "diario.json"
    diario_path.write_text(
        json.dumps(diario_doc or {"habilitada": False, "porPagamento": {}}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  diario.json {diario_path.stat().st_size}", flush=True)
    resumo_atual = resumo_de(atual, cfg, exercicio)
    gravar_resumo(raiz, resumo_atual, cfg)
    _espelhar_ano(raiz, exercicio, cfg)
    if so_exercicio():
        resumos = [r for r in ler_resumos(raiz, cfg=cfg) if int(r.get("ano") or 0) != exercicio]
        resumos.append(resumo_atual)
    else:
        resumos = [resumo_de(por_ano[ano], cfg, ano) for ano in sorted(por_ano)]
    publicar_serie(raiz, resumos, cfg)
    print(f"  serie.json {(dados / 'serie.json').stat().st_size}", flush=True)
    caminho_emp_anos = gravar_emp_anos(raiz, resumos, cfg)
    print(f"  emp_anos.json {caminho_emp_anos.stat().st_size}", flush=True)
    mapa_tempo, arquivos_tempo = gravar_tempo(raiz, cfg)
    print(f"  tempo em {len(arquivos_tempo)} emp.json · {len(mapa_tempo)} documentos", flush=True)
    validar(pagamentos, cfg, totais)
    from .assumidos import AssumidosErro, gerar_assumidos
    try:
        for caminho in gerar_assumidos(dados, cfg):
            print(f"  {caminho.relative_to(dados.parent)} {caminho.stat().st_size}", flush=True)
    except AssumidosErro as exc:
        raise SystemExit(f"Gastos assumidos: {exc}")
    validar_ou_sair(dados)
    try:
        from .marca import gerar as gerar_marca
        if gerar_marca(raiz, cfg.get("nome")):
            print("  og.png", flush=True)
    except Exception as exc:
        print(f"  marca: cartão não regenerado ({exc})", flush=True)
    print("Pronto. data/ atualizado.", flush=True)
    return publicados


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        raise SystemExit(
            "Uso:\n"
            "  python3 -m pipeline municipios/paulinia.json\n"
            "  python3 -m pipeline contrato municipios/paulinia.json\n"
            "  python3 -m pipeline contrato municipios/paulinia.json --modulo testes/adaptador_quebrado.py\n"
            "  python3 -m pipeline probe https://transparencia-cidade.smarapd.com.br [ano]\n"
        )
    if argv[0] == "contrato":
        modulo = None
        args = argv[1:]
        if "--modulo" in args:
            i = args.index("--modulo")
            modulo = args[i + 1]
            del args[i:i + 2]
        if len(args) != 1:
            raise SystemExit("Uso: python3 -m pipeline contrato CONFIG [--modulo ARQUIVO.py]")
        raise SystemExit(rodar_contrato(carregar_config(args[0]), RAIZ, modulo))
    if argv[0] == "probe":
        if len(argv) < 2:
            raise SystemExit("Uso: python3 -m pipeline probe URL [ano]")
        sondar(argv[1], int(argv[2]) if len(argv) > 2 else 2026)
        return
    executar(carregar_config(argv[0]))
