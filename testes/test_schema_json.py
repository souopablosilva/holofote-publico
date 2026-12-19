"""Contrato formal dos JSON publicados em data/."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.schema_site import ContratoJsonErro, validar_pag, validar_pasta
from testes.apoio import RAIZ


class SchemaPublicado(unittest.TestCase):
    def test_data_publicado_passa_no_contrato(self):
        erros = validar_pasta(RAIZ / "data")
        self.assertEqual(erros, [], "\n".join(erros))

    def test_pag_sem_versao_falha(self):
        with self.assertRaises(ContratoJsonErro) as ctx:
            validar_pag({"fields": [], "dicts": {}, "rows": []})
        self.assertIn("schemaVersion", str(ctx.exception))

    def test_pag_versao_errada_falha(self):
        with self.assertRaises(ContratoJsonErro):
            validar_pag({
                "schemaVersion": 99,
                "fields": [],
                "dicts": {},
                "rows": [],
            })


class SchemaFixture(unittest.TestCase):
    def test_pipeline_grava_schema_version(self):
        from pipeline.run import executar
        from testes.test_pipeline import _config_fixture, _csv_fixture

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            executar(_config_fixture(pasta, _csv_fixture(pasta)), pasta)
            pag = json.loads((pasta / "data" / "pag.json").read_text(encoding="utf-8"))
            self.assertEqual(pag["schemaVersion"], 1)
            self.assertEqual(validar_pasta(pasta / "data"), [])
