"""CLI: python -m rotulagem bootstrap-admin | servir | gerar-ranking | gerar-fila."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rotulagem")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_boot = sub.add_parser("bootstrap-admin", help="Cria o primeiro admin (ou redefine a senha).")
    p_boot.add_argument("--email", required=True)
    p_boot.add_argument("--senha", required=True)
    p_boot.add_argument("--nome", default="Admin")
    p_boot.add_argument("--municipio", default=None)

    p_rank = sub.add_parser("gerar-ranking", help="Gera ranking limpo do modelo.")
    p_rank.add_argument("--municipio", default=None)
    p_rank.add_argument("--exercicio", type=int, default=None)

    p_fila = sub.add_parser("gerar-fila", help="Materializa a fila no SQLite a partir do ranking.")
    p_fila.add_argument("--municipio", default=None)
    p_fila.add_argument("--seed", type=int, default=42)

    p_serve = sub.add_parser("servir", help="Sobe o servidor HTTP.")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8090)

    args = parser.parse_args(argv)

    if args.municipio if hasattr(args, "municipio") else None:
        os.environ["MUNICIPIO_ID"] = args.municipio

    from rotulagem.config import carregar_municipio, db_path, municipio_id, rotulagem_cfg
    from rotulagem.db import agora, db, init_db

    if args.cmd == "bootstrap-admin":
        from rotulagem import auth

        mid = municipio_id()
        init_db(db_path())
        with db(db_path()) as con:
            h = auth.hash_senha(args.senha)
            row = con.execute(
                "SELECT id FROM usuarios WHERE municipio_id = ? AND email = ?",
                (mid, args.email.strip().lower()),
            ).fetchone()
            if row:
                con.execute(
                    "UPDATE usuarios SET senha_hash = ?, nome = ?, papel = 'admin', ativo = 1 WHERE id = ?",
                    (h, args.nome, row["id"]),
                )
                print(f"Admin atualizado: {args.email} ({mid})")
            else:
                con.execute(
                    """
                    INSERT INTO usuarios (municipio_id, email, nome, senha_hash, papel, ativo, criado_em)
                    VALUES (?,?,?,?, 'admin', 1, ?)
                    """,
                    (mid, args.email.strip().lower(), args.nome, h, agora()),
                )
                print(f"Admin criado: {args.email} ({mid})")
        return 0

    if args.cmd == "gerar-ranking":
        from rotulagem.ranking import gerar_ranking

        cfg = rotulagem_cfg()
        mid = municipio_id()
        ex = args.exercicio or int(cfg["exercicio"])
        art = gerar_ranking(mid, ex)
        print(f"Ranking {mid}/{ex}: {art['n_ranking']} itens → data/rotulagem/{mid}/ranking_{ex}.json")
        return 0

    if args.cmd == "gerar-fila":
        from rotulagem.fila import obter_ou_criar_fila
        from rotulagem.ranking import carregar_ranking, gerar_ranking

        cfg = rotulagem_cfg()
        mid = municipio_id()
        ex = int(cfg["exercicio"])
        if carregar_ranking(mid, ex) is None:
            gerar_ranking(mid, ex)
        init_db(db_path())
        with db(db_path()) as con:
            # apaga fila anterior do exercício para recriar com seed
            con.execute("DELETE FROM fila_itens WHERE fila_id IN (SELECT id FROM filas WHERE municipio_id=? AND exercicio=?)", (mid, ex))
            con.execute("DELETE FROM filas WHERE municipio_id=? AND exercicio=?", (mid, ex))
            fila = obter_ou_criar_fila(
                con,
                municipio_id=mid,
                exercicio=ex,
                tamanho=int(cfg["fila_tamanho"]),
                fracao_amostra=float(cfg["fracao_amostra"]),
                seed=args.seed,
            )
            n = con.execute("SELECT COUNT(*) AS n FROM fila_itens WHERE fila_id=?", (fila["id"],)).fetchone()["n"]
            print(f"Fila {mid}/{ex}: {n} itens (seed={fila['seed']})")
        return 0

    if args.cmd == "servir":
        import uvicorn
        from rotulagem.app import app

        uvicorn.run(app, host=args.host, port=args.port, log_level="info")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
