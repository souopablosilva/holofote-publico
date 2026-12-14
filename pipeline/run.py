"""Um comando: busca → normaliza → valida → agrega → alertas."""
import json
import sys
from pathlib import Path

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


def validar(pagamentos, cfg, totais):
    esp = cfg.get("esperado") or {}
    print(
        f"  {totais['n']} pagamentos · orçamentário {totais['orc']/100:,.2f} · "
        f"extra {totais['extra']/100:,.2f} · {totais['inicio']} a {totais['fim']}".replace(",", "X").replace(".", ",").replace("X", ".")
    )
    erros = []
    if "pagamentos" in esp and totais["n"] != esp["pagamentos"]:
        erros.append(f"pagamentos: {totais['n']} (esperado {esp['pagamentos']})")
    if "orcamentario_centavos" in esp and totais["orc"] != esp["orcamentario_centavos"]:
        erros.append(f"orçamentário: {totais['orc']} (esperado {esp['orcamentario_centavos']})")
    if "extraorcamentario_centavos" in esp and totais["extra"] != esp["extraorcamentario_centavos"]:
        erros.append(f"extraorçamentário: {totais['extra']} (esperado {esp['extraorcamentario_centavos']})")
    if "inicio" in esp and totais["inicio"] != esp["inicio"]:
        erros.append(f"início: {totais['inicio']} (esperado {esp['inicio']})")
    if "fim" in esp and totais["fim"] != esp["fim"]:
        erros.append(f"fim: {totais['fim']} (esperado {esp['fim']})")
    if "seguranca_centavos" in esp:
        seg = next((a["bruto"] for a in totais["areas"] if a["slug"] == "seguranca-publica"), None)
        if seg != esp["seguranca_centavos"]:
            erros.append(f"segurança pública: {seg} (esperado {esp['seguranca_centavos']})")
    if erros:
        raise SystemExit("Os totais não bateram:\n- " + "\n- ".join(erros))
    if esp:
        print("  totais conferem com a config", flush=True)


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
    print(f"Município {cfg['nome']} · fonte {tipo}", flush=True)
    print("Buscando e normalizando…", flush=True)
    pagamentos = fn(cfg, raiz)
    if cfg.get("ano_eleitoral"):
        pass
    datas = [p["data"] for p in pagamentos if p["data"]]
    cfg["periodo_fim"] = max(datas) if datas else 0
    print("Alertas…", flush=True)
    base_alertas = sem_cnpj(pagamentos, cfg)
    mapa = {}
    if (cfg.get("cnpj") or {}).get("habilitado", True) and tipo:
        docs = documentos_para_consulta(pagamentos, base_alertas, cfg)
        mapa = enriquecer(docs, raiz / "cache" / "cnpj")
        base_alertas = base_alertas + regras_cnpj(pagamentos, mapa, cfg)
    ia = config_ia(cfg)
    if ia["habilitada"]:
        print("Camada de IA…", flush=True)
        doc = candidatos_ia(pagamentos, mapa, cfg)
        if ia.get("candidatos"):
            gravar_candidatos(doc, ia["candidatos"])
        if ia["modo"] == "api":
            rotulos = rotulos_da_api(doc, raiz / "cache" / "ia")
        elif ia["modo"] == "arquivo":
            rotulos = ler_rotulos(ia.get("rotulos"))
            print(f"  rótulos de IA lidos: {len(rotulos)}", flush=True)
        else:
            raise SystemExit("ia.modo deve ser \"arquivo\" ou \"api\".")
        base_alertas = aplicar_ia(base_alertas, pagamentos, rotulos, cfg)
    regiao_doc, alertas_regiao = comparar_regiao(cfg, raiz, pagamentos, mapa)
    if alertas_regiao:
        base_alertas = base_alertas + alertas_regiao
    ids_pncp = set()
    try:
        ligacoes = _pncp((cfg.get("fonte") or {}).get("pncp"))["proc"].get("porPag") or {}
        ids_pncp = {int(k) for k in ligacoes if str(k).isdigit()}
    except Exception:
        ids_pncp = set()
    alertas_cruz, diario_doc = cruzar(cfg, raiz, pagamentos, mapa, ids_pncp)
    if alertas_cruz:
        base_alertas = base_alertas + alertas_cruz
    publicados, resumo = publicar(base_alertas, cfg)
    print(f"  {len(publicados)} alertas publicados em {len(resumo)} regras", flush=True)
    for r in resumo:
        print(f"    {r['n']:4}  {r['id']}")
    print("Gerando JSON do site…", flush=True)
    totais = montar(pagamentos, cfg, publicados, resumo, raiz)
    regiao_path = raiz / "data" / "regiao.json"
    regiao_path.write_text(
        json.dumps(regiao_doc or {"habilitada": False}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  regiao.json {regiao_path.stat().st_size}", flush=True)
    diario_path = raiz / "data" / "diario.json"
    diario_path.write_text(
        json.dumps(diario_doc or {"habilitada": False, "porPagamento": {}}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  diario.json {diario_path.stat().st_size}", flush=True)
    validar(pagamentos, cfg, totais)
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
