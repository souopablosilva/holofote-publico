"""Confere a lista que um adaptador devolve contra o esquema e os totais."""
import importlib.util
from pathlib import Path

from .adaptadores.registro import descobrir

CAMPOS = {
    "id": int,
    "data": int,
    "bruto": int,
    "descontos": int,
    "liquido": int,
    "doc": str,
    "nome": str,
    "descricao": str,
    "area": str,
    "area_slug": str,
    "bucket": str,
    "tipo": str,
}
BUCKETS = {"fornecedor", "folha", "iprev", "extra"}
TIPOS = {"orcamentaria", "extraorcamentaria"}
FAMILIAS = {
    "pregao_eletronico", "pregao_presencial", "concorrencia", "dispensa",
    "inexigibilidade", "nao_se_aplica", "nao_informada",
}
LIMITE_ERROS = 40


def _tipo_ok(valor, tipo):
    if isinstance(valor, bool) or not isinstance(valor, tipo):
        return False
    return True


def checar(pagamentos, cfg):
    """Lista de frases. Lista vazia significa que o contrato passou."""
    erros = []
    if not isinstance(pagamentos, list):
        return [f"o adaptador devolveu {type(pagamentos).__name__}; o contrato pede uma lista de pagamentos"]
    if not pagamentos:
        erros.append("a lista de pagamentos veio vazia")
    for i, p in enumerate(pagamentos):
        if len(erros) >= LIMITE_ERROS:
            erros.append(f"e mais erros; parei em {LIMITE_ERROS}")
            break
        if not isinstance(p, dict):
            erros.append(f"pagamento índice {i}: não é um objeto")
            continue
        ident = p.get("id", f"índice {i}")
        for campo, tipo in CAMPOS.items():
            if campo not in p:
                erros.append(f"pagamento {ident}: falta o campo obrigatório \"{campo}\"")
                continue
            if not _tipo_ok(p[campo], tipo):
                erros.append(
                    f"pagamento {ident}: campo \"{campo}\" é {type(p[campo]).__name__}, esperado {tipo.__name__}"
                )
        if "bucket" in p and p["bucket"] not in BUCKETS:
            erros.append(f"pagamento {ident}: bucket \"{p['bucket']}\" não é um de {sorted(BUCKETS)}")
        if "tipo" in p and p["tipo"] not in TIPOS:
            erros.append(f"pagamento {ident}: tipo \"{p['tipo']}\" não é um de {sorted(TIPOS)}")
        if "familia" in p and p["familia"] not in FAMILIAS:
            erros.append(f"pagamento {ident}: familia \"{p['familia']}\" está fora da lista")
        data = p.get("data")
        if isinstance(data, int) and not isinstance(data, bool) and not (20000101 <= data <= 21001231):
            erros.append(f"pagamento {ident}: data {data} não é AAAAMMDD")
    if erros:
        return erros
    esp = cfg.get("esperado") or {}
    if not esp:
        return []
    orc = sum(p["bruto"] for p in pagamentos if p["bucket"] != "extra")
    extra = sum(p["bruto"] for p in pagamentos if p["bucket"] == "extra")
    datas = [p["data"] for p in pagamentos if p["data"]]
    inicio, fim = (min(datas), max(datas)) if datas else (None, None)
    areas = {}
    for p in pagamentos:
        if p["bucket"] == "extra":
            continue
        areas[p["area_slug"]] = areas.get(p["area_slug"], 0) + p["bruto"]
    if "pagamentos" in esp and len(pagamentos) != esp["pagamentos"]:
        erros.append(f"pagamentos: {len(pagamentos)} (esperado {esp['pagamentos']})")
    if "orcamentario_centavos" in esp and orc != esp["orcamentario_centavos"]:
        erros.append(f"orçamentário: {orc} (esperado {esp['orcamentario_centavos']})")
    if "extraorcamentario_centavos" in esp and extra != esp["extraorcamentario_centavos"]:
        erros.append(f"extraorçamentário: {extra} (esperado {esp['extraorcamentario_centavos']})")
    if "inicio" in esp and inicio != esp["inicio"]:
        erros.append(f"início: {inicio} (esperado {esp['inicio']})")
    if "fim" in esp and fim != esp["fim"]:
        erros.append(f"fim: {fim} (esperado {esp['fim']})")
    if "seguranca_centavos" in esp and areas.get("seguranca-publica") != esp["seguranca_centavos"]:
        erros.append(
            f"segurança pública: {areas.get('seguranca-publica')} (esperado {esp['seguranca_centavos']})"
        )
    return erros


def carregar_modulo(caminho, raiz):
    path = Path(caminho)
    if not path.is_absolute():
        path = Path(raiz) / path
    if not path.is_file():
        raise SystemExit(f"Não achei o adaptador em {path}")
    spec = importlib.util.spec_from_file_location("adaptador_sob_teste", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fn = getattr(mod, "pagamentos", None)
    if not callable(fn):
        raise SystemExit(f"{path} não define pagamentos(cfg, raiz)")
    return fn


def rodar(cfg, raiz, modulo=None):
    fonte = cfg.get("fonte") or {}
    tipo = fonte.get("tipo")
    if modulo:
        fn = carregar_modulo(modulo, raiz)
        print(f"Contrato do módulo {modulo}", flush=True)
    else:
        achados = descobrir()
        fn = achados.get(tipo)
        if fn is None:
            nomes = ", ".join(sorted(achados)) or "(nenhum)"
            raise SystemExit(f"Adaptador \"{tipo}\" não está na pasta. Encontrei: {nomes}")
        print(f"Contrato do adaptador \"{tipo}\"", flush=True)
    pagamentos = fn(cfg, raiz)
    erros = checar(pagamentos, cfg)
    if erros:
        print("Contrato falhou:", flush=True)
        for erro in erros:
            print(f"- {erro}", flush=True)
        return 1
    print(f"Contrato ok: {len(pagamentos)} pagamentos.", flush=True)
    return 0
