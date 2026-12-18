"""Monta a fila ~200 (topo limpo + amostra) e progresso por usuário."""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timezone

from rotulagem.db import agora
from rotulagem.ranking import carregar_ranking, gerar_ranking


def obter_ou_criar_fila(
    con: sqlite3.Connection,
    *,
    municipio_id: str,
    exercicio: int,
    tamanho: int,
    fracao_amostra: float,
    seed: int | None = None,
    raiz=None,
) -> sqlite3.Row:
    row = con.execute(
        """
        SELECT * FROM filas
        WHERE municipio_id = ? AND exercicio = ?
        ORDER BY id DESC LIMIT 1
        """,
        (municipio_id, exercicio),
    ).fetchone()
    if row:
        return row

    seed = int(seed if seed is not None else datetime.now(timezone.utc).timestamp())
    ranking = carregar_ranking(municipio_id, exercicio, raiz)
    if ranking is None:
        ranking = gerar_ranking(municipio_id, exercicio, raiz=raiz)

    ids_topo = [str(it["pagamento_id"]) for it in ranking.get("itens") or []]
    universo = [str(x) for x in (ranking.get("universo_ids") or ids_topo)]
    n_amostra = max(0, min(tamanho, int(round(tamanho * fracao_amostra))))
    n_topo = max(0, tamanho - n_amostra)

    topo = ids_topo[:n_topo]
    resto = [i for i in universo if i not in set(topo)]
    rng = random.Random(seed)
    if len(resto) < n_amostra:
        # completa com o que sobrou do ranking além do topo
        extra = [i for i in ids_topo[n_topo:] if i not in set(topo)]
        resto = list(dict.fromkeys(resto + extra))
    amostra = rng.sample(resto, k=min(n_amostra, len(resto))) if resto else []

    misturados = topo + amostra
    # dedupe preservando ordem, depois embaralha
    vistos = set()
    unicos = []
    for pid in misturados:
        if pid in vistos:
            continue
        vistos.add(pid)
        unicos.append(pid)
    origem = {pid: ("topo_modelo" if pid in set(topo) else "amostra") for pid in unicos}
    rng.shuffle(unicos)

    cur = con.execute(
        """
        INSERT INTO filas (municipio_id, exercicio, seed, tamanho, criada_em)
        VALUES (?,?,?,?,?)
        """,
        (municipio_id, exercicio, seed, len(unicos), agora()),
    )
    fila_id = cur.lastrowid
    con.executemany(
        """
        INSERT INTO fila_itens (fila_id, pagamento_id, posicao, origem)
        VALUES (?,?,?,?)
        """,
        [(fila_id, pid, i, origem[pid]) for i, pid in enumerate(unicos)],
    )
    return con.execute("SELECT * FROM filas WHERE id = ?", (fila_id,)).fetchone()


def itens_da_fila(con: sqlite3.Connection, fila_id: int) -> list[sqlite3.Row]:
    return list(
        con.execute(
            "SELECT * FROM fila_itens WHERE fila_id = ? ORDER BY posicao",
            (fila_id,),
        )
    )


def progresso_usuario(con: sqlite3.Connection, fila_id: int, municipio_id: str, usuario_id: int) -> dict:
    itens = itens_da_fila(con, fila_id)
    total = len(itens)
    rotulados = {
        str(r["pagamento_id"]): r
        for r in con.execute(
            """
            SELECT pagamento_id, valor, comentario, atualizado_em
            FROM rotulos
            WHERE municipio_id = ? AND usuario_id = ?
            """,
            (municipio_id, usuario_id),
        )
    }
    feitos = sum(1 for it in itens if str(it["pagamento_id"]) in rotulados)
    proximo = None
    for it in itens:
        if str(it["pagamento_id"]) not in rotulados:
            proximo = it
            break
    return {
        "total": total,
        "feitos": feitos,
        "restam": max(0, total - feitos),
        "proximo": proximo,
        "itens": itens,
        "rotulados": rotulados,
    }


def top30_ids(ranking: dict | None, n: int = 30) -> list[str]:
    if not ranking:
        return []
    return [str(it["pagamento_id"]) for it in (ranking.get("itens") or [])[:n]]


def metrica_top30(
    con: sqlite3.Connection,
    *,
    municipio_id: str,
    top_ids: list[str],
    min_rotulos: int = 20,
) -> dict:
    """Quantos dos 30 primeiros já rotulados foram 'Merece explicação'."""
    if not top_ids:
        return {"pronta": False, "motivo": "sem_ranking", "marcados": 0, "rotulados": 0, "total": 0}

    # Rótulos por pagamento (maioria simples; empate não conta como merece).
    rows = con.execute(
        """
        SELECT pagamento_id, valor, COUNT(*) AS n
        FROM rotulos
        WHERE municipio_id = ? AND pagamento_id IN ({})
        GROUP BY pagamento_id, valor
        """.format(",".join("?" * len(top_ids))),
        (municipio_id, *top_ids),
    ).fetchall()

    por_pag: dict[str, dict[str, int]] = {}
    for r in rows:
        por_pag.setdefault(str(r["pagamento_id"]), {})[r["valor"]] = int(r["n"])

    n_rotulados = len(por_pag)
    if n_rotulados < min_rotulos:
        return {
            "pronta": False,
            "motivo": "poucos_rotulos",
            "marcados": 0,
            "rotulados": n_rotulados,
            "total": len(top_ids),
            "faltam": max(0, min_rotulos - n_rotulados),
            "min_rotulos": min_rotulos,
        }

    marcados = 0
    for pid in top_ids:
        votos = por_pag.get(pid) or {}
        if not votos:
            continue
        # ignora nao_sei no denominário da decisão
        uteis = {k: v for k, v in votos.items() if k != "nao_sei"}
        if not uteis:
            continue
        vencedor = max(uteis.items(), key=lambda kv: kv[1])[0]
        if vencedor == "merece_explicacao":
            marcados += 1

    return {
        "pronta": True,
        "marcados": marcados,
        "rotulados": n_rotulados,
        "total": len(top_ids),
    }
