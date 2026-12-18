"""Senhas (scrypt), sessões em cookie HttpOnly e CSRF."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from rotulagem.db import agora


def hash_senha(senha: str, *, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dig = hashlib.scrypt(
        senha.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt.hex()}${dig.hex()}"


def verificar_senha(senha: str, armazenado: str) -> bool:
    try:
        algo, salt_h, dig_h = armazenado.split("$", 2)
    except ValueError:
        return False
    if algo != "scrypt":
        return False
    salt = bytes.fromhex(salt_h)
    esperado = hash_senha(senha, salt=salt)
    return hmac.compare_digest(esperado, armazenado)


def novo_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def criar_sessao(con: sqlite3.Connection, usuario_id: int, dias: int = 14) -> tuple[str, str]:
    token = novo_token()
    csrf = novo_token(24)
    agora_dt = datetime.now(timezone.utc)
    expira = (agora_dt + timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ")
    con.execute(
        "INSERT INTO sessoes (token, usuario_id, csrf, criado_em, expira_em) VALUES (?,?,?,?,?)",
        (token, usuario_id, csrf, agora(), expira),
    )
    return token, csrf


def apagar_sessao(con: sqlite3.Connection, token: str | None) -> None:
    if token:
        con.execute("DELETE FROM sessoes WHERE token = ?", (token,))


def usuario_da_sessao(con: sqlite3.Connection, token: str | None) -> sqlite3.Row | None:
    if not token:
        return None
    row = con.execute(
        """
        SELECT u.*, s.csrf AS csrf, s.token AS sessao_token, s.expira_em AS sessao_expira
        FROM sessoes s
        JOIN usuarios u ON u.id = s.usuario_id
        WHERE s.token = ? AND u.ativo = 1
        """,
        (token,),
    ).fetchone()
    if not row:
        return None
    if row["sessao_expira"] < agora():
        con.execute("DELETE FROM sessoes WHERE token = ?", (token,))
        return None
    return row


def exigir_csrf(usuario: sqlite3.Row, token_form: str | None) -> bool:
    if not usuario or not token_form:
        return False
    return hmac.compare_digest(usuario["csrf"], token_form)
