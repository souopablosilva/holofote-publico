"""Contrato formal dos JSON publicados em data/."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.schema_site import ContratoJsonErro, validar_pag, validar_pasta, validar_serie
from testes.apoio import RAIZ, ler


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

    def test_serie_publicada_traz_receitas_e_comparativo(self):
        serie = ler(RAIZ / "data" / "serie.json")
        self.assertTrue(validar_serie(serie))
        self.assertEqual([r["ano"] for r in serie["receitas"]], serie["anos"])
        self.assertEqual([c["ano"] for c in serie["comparativo"]], serie["anos"])
        self.assertTrue(all(r.get("disponivel") for r in serie["receitas"]))
        for linha in serie["comparativo"]:
            self.assertEqual(linha["saldo"], linha["arrecadado_no_corte"] - linha["gasto"])

    def test_serie_receita_sem_fonte_falha(self):
        serie = {
            "exercicio": 2026,
            "anos": [2026],
            "totais": [{"ano": 2026}],
            "receitas": [{"ano": 2026, "disponivel": True, "arrecadado": 1, "previsto": 1, "inicio": 1, "fim": 1}],
        }
        with self.assertRaises(ContratoJsonErro) as ctx:
            validar_serie(serie)
        self.assertIn("fonte", str(ctx.exception))

    def test_serie_saldo_errado_falha(self):
        serie = {
            "exercicio": 2026,
            "anos": [2026],
            "totais": [{"ano": 2026}],
            "comparativo": [{
                "ano": 2026, "disponivel": True, "gasto": 10,
                "arrecadado": 20, "arrecadado_no_corte": 20, "saldo": 0,
            }],
        }
        with self.assertRaises(ContratoJsonErro) as ctx:
            validar_serie(serie)
        self.assertIn("saldo", str(ctx.exception))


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
            serie = json.loads((pasta / "data" / "serie.json").read_text(encoding="utf-8"))
            self.assertTrue(serie["receitas"])
            self.assertTrue(all(r.get("disponivel") is False for r in serie["receitas"]))
            self.assertTrue(validar_serie(serie))
