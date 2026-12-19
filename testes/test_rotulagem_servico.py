"""Serviço de rotulagem: auth, convite, permissões, fila, export, flag, ML limpeza."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from testes.apoio import RAIZ

try:
    from fastapi.testclient import TestClient
except (ImportError, RuntimeError):
    # RuntimeError: starlette exige httpx instalado para o TestClient
    TestClient = None


def _cfg_tmp(tmpdir: Path, *, habilitada: bool = True) -> Path:
    mun = json.loads((RAIZ / "municipios" / "paulinia.json").read_text(encoding="utf-8"))
    mun["id"] = "teste_rotulo"
    mun["nome"] = "Cidade Teste"
    mun["rotulagem"] = {
        "habilitada": habilitada,
        "fila_tamanho": 12,
        "fracao_amostra": 0.35,
        "exercicio": 2026,
        "top_n_metrica": 5,
        "min_rotulos_metrica": 3,
    }
    pasta = tmpdir / "municipios"
    pasta.mkdir(parents=True)
    (pasta / "teste_rotulo.json").write_text(json.dumps(mun), encoding="utf-8")
    # data mínima: ranking sintético + apontar raiz
    data = tmpdir / "data" / "rotulagem" / "teste_rotulo"
    data.mkdir(parents=True)
    ids = [str(1000 + i) for i in range(20)]
    ranking = {
        "municipio_id": "teste_rotulo",
        "exercicio": 2026,
        "n_ranking": 20,
        "itens": [{"pagamento_id": i, "rank": n + 1, "score": 1.0 - n * 0.01, "tags": []} for n, i in enumerate(ids)],
        "universo_ids": ids,
        "limpezas": ["utilidade_fora_do_treino", "agrupar_recorrentes", "peso_medicamento_pregao"],
    }
    (data / "ranking_2026.json").write_text(json.dumps(ranking), encoding="utf-8")
    # pag.json stub — só os ids do ranking
    anos = tmpdir / "data" / "anos" / "2026"
    anos.mkdir(parents=True)
    dicts = {
        "desc": ["Objeto de teste"] * 20,
        "areaSlug": ["saude"],
        "area": ["Saúde"],
        "sub": ["Geral"],
        "fav": ["EMPRESA TESTE LTDA"],
        "docId": ["04192554000199"],
        "org": ["ORGAO"],
        "mod": ["PREGÃO"],
        "proc": ["1/2026"],
        "prog": [""],
        "acao": [""],
        "nat": ["3.3.90.39"],
        "fonte": [""],
    }
    rows = []
    for i, pid in enumerate(ids):
        # id,data,desc,areaSlug,sub,fav,docId,org,bruto,descontos,liquido,mod,fam,proc,bucket,prog,acao,nat,fonte,empenho
        rows.append([
            int(pid), 20260301 + i, 0, 0, 0, 0, 0, 0,
            1_000_000 + i * 1000, 0, 1_000_000 + i * 1000,
            0, 0, 0, 0, 0, 0, 0, 0, 1,
        ])
    pack = {
        "schemaVersion": 1,
        "fields": [
            "id", "data", "desc", "areaSlug", "sub", "fav", "docId", "org",
            "bruto", "descontos", "liquido", "mod", "fam", "proc", "bucket",
            "prog", "acao", "nat", "fonte", "empenho",
        ],
        "dicts": dicts,
        "rows": rows,
    }
    (anos / "pag.json").write_text(json.dumps(pack), encoding="utf-8")
    (tmpdir / "data" / "pag.json").write_text(json.dumps(pack), encoding="utf-8")
    (tmpdir / "pipeline").mkdir(exist_ok=True)
    return tmpdir


@unittest.skipUnless(TestClient, "fastapi não instalado")
class RotulagemServico(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = _cfg_tmp(Path(self.tmp.name), habilitada=True)
        self.db = self.raiz / "rotulagem.sqlite"
        os.environ["ROTULAGEM_RAIZ"] = str(self.raiz)
        os.environ["MUNICIPIO_ID"] = "teste_rotulo"
        os.environ["ROTULAGEM_DB"] = str(self.db)
        os.environ["ROTULAGEM_SECRET"] = "teste-secret"
        os.environ["ROTULAGEM_BASE_URL"] = "http://test"
        # limpa caches
        from rotulagem import config, pagamentos

        config.carregar_municipio.cache_clear()
        pagamentos._pack.cache_clear()
        from rotulagem.db import init_db
        from rotulagem import auth
        from rotulagem.db import agora, db

        init_db(self.db)
        with db(self.db) as con:
            con.execute(
                """
                INSERT INTO usuarios (municipio_id, email, nome, senha_hash, papel, ativo, criado_em)
                VALUES (?,?,?,?, 'admin', 1, ?)
                """,
                ("teste_rotulo", "admin@teste.local", "Admin", auth.hash_senha("senha-admin-1"), agora()),
            )
            con.execute(
                """
                INSERT INTO usuarios (municipio_id, email, nome, senha_hash, papel, ativo, criado_em)
                VALUES (?,?,?,?, 'rotulador', 1, ?)
                """,
                ("teste_rotulo", "rot@teste.local", "Rot", auth.hash_senha("senha-rot-123"), agora()),
            )
        # reimport app fresh
        import importlib
        import rotulagem.app as appmod

        importlib.reload(appmod)
        self.client = TestClient(appmod.create_app(), raise_server_exceptions=False)

    def tearDown(self):
        self.tmp.cleanup()
        for k in ("ROTULAGEM_RAIZ", "MUNICIPIO_ID", "ROTULAGEM_DB", "ROTULAGEM_SECRET", "ROTULAGEM_BASE_URL"):
            os.environ.pop(k, None)

    def _login(self, email, senha):
        r = self.client.post("/entrar", data={"email": email, "senha": senha}, follow_redirects=False)
        self.assertIn(r.status_code, (303, 302), r.text[:200])
        return r

    def test_login_ok_e_falha(self):
        r = self._login("admin@teste.local", "senha-admin-1")
        self.assertEqual(r.headers["location"], "/fila")
        bad = self.client.post("/entrar", data={"email": "admin@teste.local", "senha": "errada"})
        self.assertEqual(bad.status_code, 401)
        self.assertIn("não conferem", bad.text)

    def test_rotulador_nao_acessa_admin(self):
        self._login("rot@teste.local", "senha-rot-123")
        r = self.client.get("/admin/progresso")
        self.assertEqual(r.status_code, 403)
        r2 = self.client.get("/admin/convidar")
        self.assertEqual(r2.status_code, 403)

    def test_admin_progresso_e_export(self):
        self._login("admin@teste.local", "senha-admin-1")
        r = self.client.get("/admin/progresso")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Progresso", r.text)
        self.assertNotIn("iforest", r.text.lower())
        self.assertNotIn("no holofote", r.text.lower())
        self.assertNotIn("score do modelo", r.text.lower())
        csv_r = self.client.get("/admin/export.csv")
        self.assertEqual(csv_r.status_code, 200)
        self.assertIn("municipio_id", csv_r.text)
        js = self.client.get("/admin/export.json")
        self.assertEqual(js.status_code, 200)
        self.assertIsInstance(js.json(), list)

    def test_convite_e_expiracao(self):
        self._login("admin@teste.local", "senha-admin-1")
        # CSRF do admin
        page = self.client.get("/admin/convidar")
        # pega csrf do html
        import re

        m = re.search(r'name="csrf" value="([^"]+)"', page.text)
        self.assertTrue(m)
        csrf = m.group(1)
        r = self.client.post(
            "/admin/convidar",
            data={"email": "nova@teste.local", "prazo_dias": "7", "csrf": csrf},
            follow_redirects=False,
        )
        self.assertEqual(r.status_code, 303)
        link = r.headers["location"]
        token = link.rsplit("/", 1)[-1]
        # marca expirado
        from rotulagem.db import db

        passado = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with db(self.db) as con:
            con.execute("UPDATE convites SET expira_em = ? WHERE token = ?", (passado, token))
        exp = self.client.get(f"/convite/{token}")
        self.assertIn("expirado", exp.text.lower())

    def test_rotular_e_desfazer(self):
        self._login("rot@teste.local", "senha-rot-123")
        g = self.client.get("/gasto")
        self.assertEqual(g.status_code, 200)
        self.assertIn("Gasto para rotular", g.text)
        self.assertNotIn("iforest", g.text.lower())
        self.assertNotIn("score", g.text.lower())
        import re

        m = re.search(r'name="csrf" value="([^"]+)"', g.text)
        pid = re.search(r'name="pagamento_id" value="([^"]+)"', g.text).group(1)
        csrf = m.group(1)
        r = self.client.post(
            "/gasto/rotular",
            data={"csrf": csrf, "pagamento_id": pid, "valor": "merece_explicacao", "comentario": "x"},
            follow_redirects=False,
        )
        self.assertEqual(r.status_code, 303)
        # desfazer
        g2 = self.client.get("/gasto")
        self.assertIn("Rótulo salvo", g2.text)
        m2 = re.search(r'name="csrf" value="([^"]+)"', g2.text)
        d = self.client.post(
            "/gasto/desfazer",
            data={"csrf": m2.group(1), "pagamento_id": pid},
            follow_redirects=False,
        )
        self.assertEqual(d.status_code, 303)
        from rotulagem.db import db

        with db(self.db) as con:
            n = con.execute("SELECT COUNT(*) AS n FROM rotulos").fetchone()["n"]
        self.assertEqual(n, 0)

    def test_fila_sem_lista_proximos(self):
        self._login("rot@teste.local", "senha-rot-123")
        r = self.client.get("/fila")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Começar", r.text)
        self.assertNotIn("Na fila", r.text)
        self.assertNotIn("Próximo gasto", r.text)


class LimpezaMl(unittest.TestCase):
    def test_utilidade_e_med_pregao(self):
        from experimentos.anomalia.limpeza import (
            agrupar_recorrentes,
            elegivel_treino,
            peso_medicamento_pregao,
        )

        self.assertFalse(
            elegivel_treino({"bucket": "fornecedor", "bruto": 1_000_000, "nome": "CPFL ENERGIA", "descricao": "x", "natureza": "3.3.90.39"})
        )
        self.assertFalse(
            elegivel_treino({"bucket": "fornecedor", "bruto": 1_000_000, "nome": "ACME", "descricao": "energia eletrica", "natureza": "3.3.90.39"})
        )
        self.assertTrue(
            elegivel_treino({"bucket": "fornecedor", "bruto": 1_000_000, "nome": "ACME", "descricao": "equipamento", "natureza": "3.3.90.39"})
        )
        feat = {
            "familia_grupo": "licitacao",
            "elemento": "3.3.90.32.00",
            "descricao": "medicamento X",
            "forn_n_anteriores": 10,
        }
        self.assertLess(peso_medicamento_pregao(feat), 1.0)
        grupo = agrupar_recorrentes([
            {"doc": "1", "descricao": "Mesmo objeto", "bruto": 100000, "score_ajuste": 1.0, "id": 1},
            {"doc": "1", "descricao": "Mesmo objeto", "bruto": 100000, "score_ajuste": 2.0, "id": 2},
        ])
        self.assertEqual(len(grupo), 1)
        self.assertEqual(grupo[0]["id"], 2)


class FlagDesligada(unittest.TestCase):
    @unittest.skipUnless(TestClient, "fastapi não instalado")
    def test_503_quando_desligada(self):
        tmp = tempfile.TemporaryDirectory()
        raiz = _cfg_tmp(Path(tmp.name), habilitada=False)
        os.environ["ROTULAGEM_RAIZ"] = str(raiz)
        os.environ["MUNICIPIO_ID"] = "teste_rotulo"
        os.environ["ROTULAGEM_DB"] = str(raiz / "x.sqlite")
        from rotulagem import config

        config.carregar_municipio.cache_clear()
        import importlib
        import rotulagem.app as appmod

        importlib.reload(appmod)
        client = TestClient(appmod.create_app(), raise_server_exceptions=False)
        r = client.get("/entrar")
        self.assertEqual(r.status_code, 503)
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
