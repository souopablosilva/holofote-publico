"""Série anual de arrecadação e o comparativo com o gasto orçamentário.

Nada aqui é de um município. O adaptador baixa a visão; este módulo soma,
confere com `esperado` e monta o bloco que `data/serie.json` publica.
Receita extraorçamentária (pensão, retenção, caução) fica de fora: o gasto
comparado também é só o orçamentário.
"""
import json
from pathlib import Path

from .agregar import _dias, _rotulo_periodo
from .numeros import centavos, data_int, eh_orcamentaria, limpar


def fonte_receita(cfg, ano):
    bloco = ((cfg.get("esperado") or {}).get("receitas") or {}).get(str(ano)) or {}
    if bloco.get("fonte"):
        return str(bloco["fonte"])
    portal = ((cfg.get("portal") or {}).get("nome")) or "Portal da transparência"
    return f"{portal}, visão Receita Analítica, exercício {int(ano)}"


def _previsto_por_natureza(linhas):
    """O previsto se repete em cada movimento da mesma natureza. Vale o maior."""
    por = {}
    for r in linhas:
        nat = limpar(r.get("NaturezaReceita"))
        if not nat:
            continue
        por[nat] = max(por.get(nat, 0), centavos(r.get("ValorPrevisto")))
    return sum(por.values())


def agregar_visao(valores, ano, cfg, corte_gasto=None):
    """Soma a Receita Analítica de um exercício. `valores` é a lista bruta do portal."""
    orc = [r for r in (valores or []) if eh_orcamentaria(r.get("TipoReceita")) is True]
    datas = [data_int(r.get("DataMovimento")) for r in orc]
    datas = [d for d in datas if d]
    inicio = min(datas) if datas else 0
    fim = max(datas) if datas else 0
    arrecadado = sum(centavos(r.get("Valor")) for r in orc)
    previsto = _previsto_por_natureza(orc)
    corte = int(corte_gasto) if corte_gasto else 0
    if corte and fim and fim > corte:
        no_corte = sum(
            centavos(r.get("Valor"))
            for r in orc
            if data_int(r.get("DataMovimento")) and data_int(r.get("DataMovimento")) <= corte
        )
    else:
        no_corte = arrecadado
    from .historico import _parcial

    rotulo = _rotulo_periodo(inicio, fim) if inicio and fim else ""
    return {
        "ano": int(ano),
        "arrecadado": arrecadado,
        "previsto": previsto,
        "arrecadado_no_corte": no_corte,
        "inicio": inicio,
        "fim": fim,
        "parcial": _parcial(fim, ano, cfg["exercicio"]),
        "rotulo": rotulo,
        "dias": _dias(inicio, fim) if inicio and fim else 0,
        "n": len(orc),
        "fonte": fonte_receita(cfg, ano),
        "disponivel": bool(orc),
    }


def comparativo_de(totais, receitas):
    """Uma linha por ano: arrecadação, gasto orçamentário e saldo.

    Quando a receita vai além do último pagamento, o saldo usa o mesmo dia
    de corte do gasto. Os dois totais publicados continuam visíveis.
    """
    por_rec = {int(r["ano"]): r for r in receitas or [] if r.get("disponivel")}
    saida = []
    for tot in totais or []:
        ano = int(tot["ano"])
        rec = por_rec.get(ano)
        gasto = int(tot.get("orc") or 0)
        if not rec:
            saida.append({
                "ano": ano,
                "disponivel": False,
                "gasto": gasto,
                "parcial": bool(tot.get("parcial")),
            })
            continue
        corte_gasto = int(tot.get("fim") or 0)
        corte_receita = int(rec.get("fim") or 0)
        alinhado = not (corte_gasto and corte_receita and corte_receita > corte_gasto)
        arrecadado_saldo = int(rec.get("arrecadado_no_corte") if not alinhado else rec.get("arrecadado") or 0)
        if not alinhado and rec.get("arrecadado_no_corte") is None:
            arrecadado_saldo = int(rec.get("arrecadado") or 0)
        saida.append({
            "ano": ano,
            "disponivel": True,
            "arrecadado": int(rec.get("arrecadado") or 0),
            "previsto": int(rec.get("previsto") or 0),
            "arrecadado_no_corte": arrecadado_saldo,
            "gasto": gasto,
            "saldo": arrecadado_saldo - gasto,
            "parcial": bool(tot.get("parcial") or rec.get("parcial")),
            "corte_gasto": corte_gasto,
            "corte_receita": corte_receita,
            "alinhado": alinhado,
            "fonte_receita": rec.get("fonte") or "",
            "fonte_gasto": tot.get("fonte") or "",
        })
    return saida


def erros_receitas(receitas, cfg):
    """Frases. Lista vazia: bate com esperado.receitas, ou a config não pede conferência.

    Mesma regra dos pagamentos: ano fechado exato; ano aberto (`exercicio`) pode
    crescer no arrecadado e na data final, e a data inicial pode só ficar igual
    ou anterior. O previsto confere exato em todos os anos.
    """
    esperado = ((cfg.get("esperado") or {}).get("receitas") or {})
    if not esperado:
        return []
    from .historico import ano_aberto, conferir

    por = {int(r["ano"]): r for r in receitas or []}
    erros = []
    for chave, bloco in esperado.items():
        ano = int(chave)
        rec = por.get(ano)
        if not rec or not rec.get("disponivel"):
            erros.append(f"{ano} receita: visão ausente (esperado arrecadação)")
            continue
        aberto = ano_aberto(cfg, ano)
        regras = (
            ("arrecadado_centavos", "arrecadado", "arrecadado", ">=" if aberto else "=="),
            ("previsto_centavos", "previsto", "previsto", "=="),
            ("inicio", "inicio", "receita início", "<=" if aberto else "=="),
            ("fim", "fim", "receita fim", ">=" if aberto else "=="),
        )
        for campo, chave_rec, nome, regra in regras:
            if campo not in bloco:
                continue
            erro = conferir(str(ano), nome, rec[chave_rec], bloco[campo], regra)
            if erro:
                erros.append(erro)
    return erros


def _modulo_fonte(cfg):
    tipo = ((cfg.get("fonte") or {}).get("tipo") or "").strip()
    if not tipo:
        return None
    pasta = Path(__file__).resolve().parent / "adaptadores"
    for arq in sorted(pasta.glob("*.py")):
        if arq.name.startswith("_") or arq.name == "__init__.py":
            continue
        mod = __import__(f"pipeline.adaptadores.{arq.stem}", fromlist=["TIPO"])
        if getattr(mod, "TIPO", None) == tipo:
            return mod
    return None


def _ler_serie_anterior(raiz, cfg=None):
    from .saida import pasta_dados

    caminho = pasta_dados(raiz, cfg) / "serie.json"
    if not caminho.is_file():
        return []
    try:
        doc = json.loads(caminho.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return list(doc.get("receitas") or [])


def _cache_ano(cfg, raiz, ano):
    caminho = Path(raiz) / "cache" / cfg["id"] / f"receitas-{int(ano)}.json"
    if not caminho.is_file():
        return None
    try:
        return json.loads(caminho.read_text(encoding="utf-8")).get("Valores") or []
    except json.JSONDecodeError:
        return None


def coletar(cfg, raiz, totais):
    """Busca no adaptador, reaproveita anos anteriores na semana e monta o bloco."""
    from .historico import anos_configurados, so_exercicio

    anteriores = {int(r["ano"]): r for r in _ler_serie_anterior(raiz, cfg) if r.get("ano")}
    buscados = []
    mod = _modulo_fonte(cfg)
    fn = getattr(mod, "receitas", None) if mod else None
    if callable(fn):
        try:
            buscados = list(fn(cfg, raiz) or [])
        except Exception as exc:
            print(f"  receitas: não deu para ler a visão ({exc})", flush=True)
            buscados = []
    por = {}
    if so_exercicio() or not buscados:
        por.update(anteriores)
    for item in buscados:
        por[int(item["ano"])] = item
    por_tot = {int(t["ano"]): t for t in totais or []}
    saida = []
    for ano in anos_configurados(cfg):
        tot = por_tot.get(int(ano)) or {}
        bruto = _cache_ano(cfg, raiz, ano)
        if bruto:
            saida.append(agregar_visao(bruto, ano, cfg, tot.get("fim")))
            continue
        item = por.get(int(ano))
        if item and item.get("disponivel"):
            rec = dict(item)
            corte = int(tot.get("fim") or 0)
            fim = int(rec.get("fim") or 0)
            if corte and fim and fim <= corte:
                rec["arrecadado_no_corte"] = rec.get("arrecadado")
            saida.append(rec)
            continue
        saida.append({
            "ano": int(ano),
            "disponivel": False,
            "fonte": fonte_receita(cfg, ano),
        })
    return saida


def anexar(serie, cfg, raiz):
    """Inclui receitas e comparativo em serie.json, sem apagar os campos antigos."""
    totais = serie.get("totais") or []
    receitas = coletar(cfg, raiz, totais)
    publicas = []
    for rec in receitas:
        item = {k: v for k, v in rec.items() if k != "_valores"}
        publicas.append(item)
    erros = erros_receitas(publicas, cfg)
    if erros and any(r.get("disponivel") for r in publicas):
        raise SystemExit("Os totais de receita não bateram:\n- " + "\n- ".join(erros))
    serie["receitas"] = publicas
    serie["comparativo"] = comparativo_de(totais, publicas)
    n_ok = sum(1 for r in publicas if r.get("disponivel"))
    print(f"  receitas: {n_ok} de {len(publicas)} anos com arrecadação", flush=True)
    return serie
