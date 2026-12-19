"""Pasta de saída configurável, com o layout atual como padrão."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.run import executar
from testes.test_pipeline import _config_fixture, _csv_fixture


class SaidaMunicipio(unittest.TestCase):
    def test_padrao_grava_na_raiz(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            executar(_config_fixture(pasta, _csv_fixture(pasta)), pasta)
            self.assertTrue((pasta / "data" / "pag.json").is_file())
            self.assertTrue((pasta / "gastos").is_dir())

    def test_saida_alternativa(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            cfg = _config_fixture(pasta, _csv_fixture(pasta))
            cfg["saida"] = "publicado"
            executar(cfg, pasta)
            self.assertTrue((pasta / "publicado" / "data" / "pag.json").is_file())
            self.assertTrue((pasta / "publicado" / "data" / "municipio.json").is_file())
            self.assertFalse((pasta / "data" / "pag.json").is_file())
            mun = json.loads((pasta / "publicado" / "data" / "municipio.json").read_text(encoding="utf-8"))
            self.assertEqual(mun["rotulos"]["previdencia"], "Previdência municipal")
