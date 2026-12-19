"""Camada opcional de leitura da descrição. Desligada por padrão.

Dois modos, os dois na config do município:

- arquivo: o pipeline grava candidatos deduplicados e lê um arquivo de rótulos
  preenchido fora daqui. Sem rótulos, nenhum alerta de IA é gerado.
- api: chama um endpoint compatível com a API da OpenAI. A chave fica em
  ONDEFOI_IA_API_KEY ou OPENAI_API_KEY e nunca entra no repositório. O cache
  é por hash da descrição normalizada mais a versão do prompt.
"""
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

from .funcoes import dobrar
from .regras import PADRAO_IA as _PADRAO_IA_REGRAS

PROMPT_VERSAO = "classificacao-objeto-v1"
PROMPT_ARQUIVO = Path(__file__).resolve().parent / "prompts" / "classificacao-objeto-v1.txt"
VERSAO_ESQUEMA = 1

PADRAO_IA = {
    "habilitada": bool(_PADRAO_IA_REGRAS.get("habilitada")),
    "modo": "arquivo",
    "lote": 40,
    "min_centavos": 500000,
    "nota_minima": 60,
    "peso": 0.35,
    "modelo": "gpt-4o-mini",
}


def config_ia(cfg):
    ia = dict(PADRAO_IA)
    ia.update(cfg.get("ia") or {})
    ia["habilitada"] = bool(ia.get("habilitada"))
    return ia


def _prompt():
    return PROMPT_ARQUIVO.read_text(encoding="utf-8")


def chave_descricao(texto):
    """Agrupa descrições iguais ou quase iguais: sem acento, sem número, sem pontuação."""
    t = dobrar(texto or "")
    t = re.sub(r"\(\+\d+\s+itens\)", " ", t)
    t = re.sub(r"\d+", " ", t)
    t = re.sub(r"[^a-z\s]", " ", t)
    palavras = [w for w in t.split() if len(w) > 2]
    nucleo = " ".join(palavras[:28])
    if not nucleo:
        nucleo = dobrar(texto or "")[:80] or "sem-descricao"
    return nucleo


def _id_curto(nucleo):
    return hashlib.sha256(nucleo.encode("utf-8")).hexdigest()[:16]


def candidatos(pagamentos, mapa_cnpj, cfg):
    ia = config_ia(cfg)
    grupos = {}
    for p in pagamentos:
        if p.get("bucket") != "fornecedor" or p.get("bruto", 0) < ia["min_centavos"]:
            continue
        texto = (p.get("descricao_busca") or p.get("descricao") or "").strip()
        if len(texto) < 12 or texto.startswith("(sem descrição"):
            continue
        nucleo = chave_descricao(texto)
        g = grupos.get(nucleo)
        if g is None:
            g = {
                "chave": _id_curto(nucleo),
                "nucleo": nucleo,
                "descricao": texto,
                "valor_centavos": 0,
                "valor_maximo_centavos": 0,
                "n": 0,
                "ids": [],
                "fornecedores": {},
                "areas": {},
            }
            grupos[nucleo] = g
        if len(texto) > len(g["descricao"]):
            g["descricao"] = texto
        g["valor_centavos"] += p["bruto"]
        g["valor_maximo_centavos"] = max(g["valor_maximo_centavos"], p["bruto"])
        g["n"] += 1
        if len(g["ids"]) < 20:
            g["ids"].append(p["id"])
        info = (mapa_cnpj or {}).get(p["doc"]) or {}
        fav = g["fornecedores"].setdefault(p["doc"] or p["nome"], {
            "documento": p["doc"],
            "nome": p["nome"],
            "cnae": info.get("cnae") or None,
            "cnae_descricao": info.get("cnae_descricao") or None,
        })
        if not fav["cnae"] and info.get("cnae"):
            fav["cnae"] = info.get("cnae")
            fav["cnae_descricao"] = info.get("cnae_descricao") or None
        g["areas"][p.get("area_slug") or ""] = p.get("area") or ""
    itens = sorted(grupos.values(), key=lambda g: -g["valor_maximo_centavos"])
    lote = max(1, int(ia["lote"]))
    lotes = []
    for i in range(0, len(itens), lote):
        fatia = []
        for g in itens[i:i + lote]:
            fatia.append({
                "chave": g["chave"],
                "descricao": g["descricao"][:2000],
                "valor_centavos": g["valor_centavos"],
                "valor_maximo_centavos": g["valor_maximo_centavos"],
                "n": g["n"],
                "ids": g["ids"],
                "fornecedores": list(g["fornecedores"].values())[:8],
                "areas": [{"slug": s, "nome": n} for s, n in g["areas"].items() if s],
            })
        lotes.append({"lote": len(lotes) + 1, "itens": fatia})
    return {
        "versao": VERSAO_ESQUEMA,
        "prompt_versao": PROMPT_VERSAO,
        "municipio": cfg.get("id"),
        "exercicio": cfg.get("exercicio"),
        "lote_tamanho": lote,
        "n_itens": len(itens),
        "n_lotes": len(lotes),
        "min_centavos": ia["min_centavos"],
        "instrucao": (
            "Cada item é um grupo de pagamentos com a mesma descrição, ou quase a mesma. "
            "Classifique com o prompt pipeline/prompts/classificacao-objeto-v1.txt e grave "
            "os rótulos no arquivo indicado em ia.rotulos. Não altere este arquivo na mão: "
            "o pipeline o reescreve."
        ),
        "lotes": lotes,
    }


def gravar_candidatos(doc, caminho):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  candidatos de IA: {doc['n_itens']} itens em {doc['n_lotes']} lotes → {caminho}", flush=True)


def ler_rotulos(caminho):
    caminho = Path(caminho) if caminho else None
    if not caminho or not caminho.is_file():
        return {}
    bruto = json.loads(caminho.read_text(encoding="utf-8"))
    saida = {}
    for r in bruto.get("rotulos") or []:
        if not r.get("chave"):
            continue
        saida[r["chave"]] = r
    return saida


def _nota(rotulo):
    try:
        nota = int(rotulo.get("nota") or 0)
    except (TypeError, ValueError):
        nota = 0
    nota = max(0, min(100, nota))
    if rotulo.get("essencial") is False:
        nota = min(100, nota + 8)
    if rotulo.get("valor_compativel") is False:
        nota = min(100, nota + 8)
    return nota


def _chamar_api(item, ia):
    chave_api = os.environ.get("ONDEFOI_IA_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not chave_api:
        raise RuntimeError("sem chave")
    base = (os.environ.get("ONDEFOI_IA_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    modelo = os.environ.get("ONDEFOI_IA_MODELO") or ia.get("modelo") or "gpt-4o-mini"
    usuario = {
        "descricao": item["descricao"],
        "valor_reais": round(item["valor_maximo_centavos"] / 100, 2),
        "fornecedor": (item["fornecedores"] or [{}])[0].get("nome"),
        "cnae": (item["fornecedores"] or [{}])[0].get("cnae_descricao"),
        "area": (item["areas"] or [{}])[0].get("nome"),
    }
    corpo = {
        "model": modelo,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _prompt()},
            {"role": "user", "content": json.dumps(usuario, ensure_ascii=False)},
        ],
    }
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(corpo).encode(),
        headers={"Authorization": "Bearer " + chave_api, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        dados = json.load(resp)
    texto = dados["choices"][0]["message"]["content"]
    return json.loads(texto)


def rotulos_da_api(doc, cache_dir):
    """Classifica candidatos ainda sem cache. Sem chave, não chama e devolve vazio."""
    if not (os.environ.get("ONDEFOI_IA_API_KEY") or os.environ.get("OPENAI_API_KEY")):
        print("  IA em modo api sem ONDEFOI_IA_API_KEY: nenhum rótulo novo.", flush=True)
        return {}
    pasta = Path(cache_dir)
    pasta.mkdir(parents=True, exist_ok=True)
    ia = {"modelo": os.environ.get("ONDEFOI_IA_MODELO") or "gpt-4o-mini"}
    saida = {}
    for lote in doc["lotes"]:
        for item in lote["itens"]:
            nucleo = chave_descricao(item["descricao"])
            digest = hashlib.sha256((PROMPT_VERSAO + "\n" + nucleo).encode()).hexdigest()
            cache = pasta / f"{digest}.json"
            if cache.is_file():
                rotulo = json.loads(cache.read_text(encoding="utf-8"))
            else:
                try:
                    bruto = _chamar_api(item, ia)
                except Exception as exc:
                    print(f"  IA falhou em {item['chave']}: {exc}", flush=True)
                    continue
                rotulo = {
                    "chave": item["chave"],
                    "essencial": bool(bruto.get("essencial")),
                    "valor_compativel": bool(bruto.get("valor_compativel", True)),
                    "nota": int(bruto.get("nota") or 0),
                    "justificativa": str(bruto.get("justificativa") or "").strip(),
                }
                cache.write_text(json.dumps(rotulo, ensure_ascii=False), encoding="utf-8")
            rotulo["chave"] = item["chave"]
            saida[item["chave"]] = rotulo
    return saida


def aplicar(alertas, pagamentos, rotulos, cfg):
    """Mistura a nota da IA na severidade e cria alerta quando só a IA disparou."""
    ia = config_ia(cfg)
    if not ia["habilitada"] or not rotulos:
        return alertas
    por_chave = {}
    for p in pagamentos:
        nucleo = chave_descricao(p.get("descricao_busca") or p.get("descricao") or "")
        por_chave.setdefault(_id_curto(nucleo), []).append(p)
    peso = float(ia["peso"])
    piso = int(ia["nota_minima"])
    novos = []
    for chave, rotulo in rotulos.items():
        pags = por_chave.get(chave) or []
        if not pags:
            continue
        nota = _nota(rotulo)
        if nota < piso:
            continue
        ids = [p["id"] for p in pags]
        idset = set(ids)
        principal = max(pags, key=lambda p: p["bruto"])
        justificativa = (rotulo.get("justificativa") or "").strip()
        if not justificativa:
            justificativa = "A leitura da descrição achou que este objeto ou este valor merece uma explicação."
        essencial = "não parece essencial para o serviço público" if rotulo.get("essencial") is False else "pode ser essencial"
        valor = "o valor não parece caber no que o texto descreve" if rotulo.get("valor_compativel") is False else "o valor cabe no texto"
        porque = (
            f"Merece explicação (leitura da descrição, nota {rotulo.get('nota')}): {justificativa} "
            f"A leitura marcou o objeto como algo que {essencial}, e {valor}."
        )
        from .alertas import _alerta
        novos.append(_alerta("ia_objeto", nota, principal, porque, valor=principal["bruto"], pagamentos=ids[:12]))
        for a in alertas:
            if a["pagamento_id"] not in idset and not idset.intersection(a.get("pagamentos") or []):
                continue
            a["severidade"] = min(100, round(a["severidade"] * (1 - peso) + nota * peso))
            cams = list(a.get("camadas") or [a.get("camada")])
            if "ia" not in cams:
                cams.append("ia")
            a["camadas"] = cams
    return alertas + novos
