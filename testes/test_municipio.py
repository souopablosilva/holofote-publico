"""Uma config fictícia com CSV gera o site sem mudar código."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.run import executar

from testes.apoio import ler
from testes.test_pipeline import _config_fixture, _csv_fixture


class TrocaDeMunicipio(unittest.TestCase):
    def test_cidade_ficticia_sai_no_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            cfg = _config_fixture(pasta, _csv_fixture(pasta))
            cfg["nome"] = "Rio Claro de Teste"
            cfg["textos"]["marca_sufixo"] = "Rio Claro de Teste 2026"
            executar(cfg, pasta)
            mun = ler(pasta / "data" / "municipio.json")
            base = ler(pasta / "data" / "base.json")
            self.assertTrue((pasta / "data" / "pag.json").is_file())
            self.assertTrue((pasta / "data" / "alertas.json").is_file())
        self.assertEqual(mun["nome"], "Rio Claro de Teste")
        self.assertNotIn("Paulínia", json.dumps(mun, ensure_ascii=False))
        self.assertEqual(base["orc"]["bruto"], cfg["esperado"]["orcamentario_centavos"])
