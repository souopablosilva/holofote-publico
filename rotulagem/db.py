"""SQLite: usuários, convites, filas, rótulos."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
  id INTEGER PRIMARY KEY,
  municipio_id TEXT NOT NULL,
  email TEXT NOT NULL,
  nome TEXT NOT NULL,
  senha_hash TEXT NOT NULL,
  papel TEXT NOT NULL CHECK (papel IN ('admin','rotulador')),
  ativo INTEGER NOT NULL DEFAULT 1,
  criado_em TEXT NOT NULL,
  UNIQUE (municipio_id, email)
);

CREATE TABLE IF NOT EXISTS convites (
  token TEXT PRIMARY KEY,
  municipio_id TEXT NOT NULL,
  email TEXT NOT NULL,
  papel TEXT NOT NULL CHECK (papel IN ('admin','rotulador')),
  expira_em TEXT NOT NULL,
  usado_em TEXT,
  revogado_em TEXT,
  criado_por INTEGER REFERENCES usuarios(id),
  criado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS filas (
  id INTEGER PRIMARY KEY,
  municipio_id TEXT NOT NULL,
  exercicio INTEGER NOT NULL,
  seed INTEGER NOT NULL,
  tamanho INTEGER NOT NULL,
  criada_em TEXT NOT NULL,
  UNIQUE (municipio_id, exercicio, seed)
);

CREATE TABLE IF NOT EXISTS fila_itens (
  fila_id INTEGER NOT NULL REFERENCES filas(id),
  pagamento_id TEXT NOT NULL,
  posicao INTEGER NOT NULL,
  origem TEXT NOT NULL CHECK (origem IN ('topo_modelo','amostra')),
  PRIMARY KEY (fila_id, pagamento_id)
);

CREATE TABLE IF NOT EXISTS rotulos (
  id INTEGER PRIMARY KEY,
  municipio_id TEXT NOT NULL,
  pagamento_id TEXT NOT NULL,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
  valor TEXT NOT NULL CHECK (valor IN ('normal','merece_explicacao','nao_sei')),
  comentario TEXT,
  criado_em TEXT NOT NULL,
  atualizado_em TEXT NOT NULL,
  UNIQUE (municipio_id, pagamento_id, usuario_id)
);

CREATE TABLE IF NOT EXISTS sessoes (
  token TEXT PRIMARY KEY,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
  csrf TEXT NOT NULL,
  criado_em TEXT NOT NULL,
  expira_em TEXT NOT NULL
);
"""


def agora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(caminho: Path) -> sqlite3.Connection:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(caminho), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db(caminho: Path) -> None:
    with connect(caminho) as con:
        con.executescript(SCHEMA)
        con.commit()


@contextmanager
def db(caminho: Path):
    con = connect(caminho)
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
