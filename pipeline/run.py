"""Um comando: busca → normaliza → valida → agrega → alertas."""
import json
import sys
from pathlib import Path

from .adaptadores.csv_fonte import ler_csv
from .adaptadores.smarapd import buscar as buscar_smarapd
from .adaptadores.smarapd import sondar
from .agregar import montar
from .alertas import documentos_para_consulta, publicar, regras_cnpj, sem_cnpj
from .cnpj_publico import enriquecer
from .ia import aplicar as aplicar_ia
from .ia import candidatos as candidatos_ia
from .ia import config_ia, gravar_candidatos, ler_rotulos, rotulos_da_api
from .normalizar import de_csv, de_smarapd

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


def executar(cfg):
    fonte = cfg.get("fonte") or {}
    tipo = fonte.get("tipo")
    print(f"Município {cfg['nome']} · fonte {tipo}", flush=True)
    if tipo == "smarapd":
        if not fonte.get("url"):
            raise SystemExit("fonte.url é obrigatória para o adaptador smarapd.")
        print("Buscando no portal…", flush=True)
        bruto = buscar_smarapd(cfg, RAIZ)
        print("Normalizando…", flush=True)
        pagamentos = de_smarapd(bruto, cfg)
    elif tipo == "csv":
        if not fonte.get("arquivo"):
            raise SystemExit("fonte.arquivo é obrigatória para o adaptador csv.")
        print("Lendo CSV…", flush=True)
        pagamentos = de_csv(ler_csv(fonte["arquivo"]), cfg)
    else:
        raise SystemExit("fonte.tipo deve ser \"smarapd\" ou \"csv\".")
    if cfg.get("ano_eleitoral"):
        pass
    datas = [p["data"] for p in pagamentos if p["data"]]
    cfg["periodo_fim"] = max(datas) if datas else 0
    print("Alertas…", flush=True)
    base_alertas = sem_cnpj(pagamentos, cfg)
    mapa = {}
    if (cfg.get("cnpj") or {}).get("habilitado", True) and tipo:
        docs = documentos_para_consulta(pagamentos, base_alertas, cfg)
        mapa = enriquecer(docs, RAIZ / "cache" / "cnpj")
        base_alertas = base_alertas + regras_cnpj(pagamentos, mapa, cfg)
    ia = config_ia(cfg)
    if ia["habilitada"]:
        print("Camada de IA…", flush=True)
        doc = candidatos_ia(pagamentos, mapa, cfg)
        if ia.get("candidatos"):
            gravar_candidatos(doc, ia["candidatos"])
        if ia["modo"] == "api":
            rotulos = rotulos_da_api(doc, RAIZ / "cache" / "ia")
        elif ia["modo"] == "arquivo":
            rotulos = ler_rotulos(ia.get("rotulos"))
            print(f"  rótulos de IA lidos: {len(rotulos)}", flush=True)
        else:
            raise SystemExit("ia.modo deve ser \"arquivo\" ou \"api\".")
        base_alertas = aplicar_ia(base_alertas, pagamentos, rotulos, cfg)
    publicados, resumo = publicar(base_alertas, cfg)
    print(f"  {len(publicados)} alertas publicados em {len(resumo)} regras", flush=True)
    for r in resumo:
        print(f"    {r['n']:4}  {r['id']}")
    print("Gerando JSON do site…", flush=True)
    totais = montar(pagamentos, cfg, publicados, resumo, RAIZ)
    validar(pagamentos, cfg, totais)
    print("Pronto. data/ atualizado.", flush=True)
    return publicados


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        raise SystemExit(
            "Uso:\n"
            "  python3 -m pipeline municipios/paulinia.json\n"
            "  python3 -m pipeline probe https://transparencia-cidade.smarapd.com.br [ano]\n"
        )
    if argv[0] == "probe":
        if len(argv) < 2:
            raise SystemExit("Uso: python3 -m pipeline probe URL [ano]")
        sondar(argv[1], int(argv[2]) if len(argv) > 2 else 2026)
        return
    executar(carregar_config(argv[0]))
