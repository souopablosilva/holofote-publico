"""Tempo de relacionamento do fornecedor: série, IDs sintéticos e contrato JSON."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.historico import (
    aplicar_tempo,
    documento_real,
    gravar_tempo,
    pagamento_conta_tempo,
    tempo_por_documento,
)
from pipeline.run import executar
from pipeline.schema_site import ContratoJsonErro, validar_emp, validar_pasta
from testes.apoio import RAIZ, pagamento
from testes.test_historico import _cfg, _csv
from testes.test_pipeline import _config_fixture, _csv_fixture


def _pag(doc, data, bruto=1000, bucket="fornecedor"):
    return pagamento(doc=doc, data=data, bruto=bruto, liquido=bruto, bucket=bucket)


class DocumentoReal(unittest.TestCase):
    def test_cnpj_e_cpf_validos(self):
        self.assertTrue(documento_real("11222333000181"))
        self.assertTrue(documento_real("54.531.556/0001-33"))
        self.assertTrue(documento_real("39053344705"))

    def test_sintetico_e_invalido_ficam_de_fora(self):
        self.assertFalse(documento_real("00000000000100"))
        self.assertFalse(documento_real("00000000000191"))
        self.assertFalse(documento_real("00000000251003"))
        self.assertFalse(documento_real("00000000025100"))
        self.assertFalse(documento_real("99888777000166"))
        self.assertFalse(documento_real(""))
        self.assertFalse(documento_real("123"))


class CalculoTempo(unittest.TestCase):
    def test_desde_2021_marca_inicio_da_serie(self):
        pags = [
            _pag("11222333000181", 20210115),
            _pag("11222333000181", 20210610),
            _pag("11222333000181", 20220301),
            _pag("11222333000181", 20261204),
        ]
        tempo = tempo_por_documento(pags, 2021, 2026)["11222333000181"]
        self.assertEqual(tempo["primeiroPag"], "2021-01-15")
        self.assertEqual(tempo["ultimoPag"], "2026-12-04")
        self.assertEqual(tempo["mesesAtivos"], 4)
        self.assertEqual(tempo["anosAtivos"], 3)
        self.assertTrue(tempo["inicioSerie"])
        self.assertEqual(tempo["serieDe"], 2021)
        self.assertEqual(tempo["serieAte"], 2026)

    def test_comecou_depois_de_2021(self):
        pags = [
            _pag("11222333000181", 20230312),
            _pag("11222333000181", 20231102),
            _pag("11222333000181", 20240618),
        ]
        tempo = tempo_por_documento(pags, 2021, 2026)["11222333000181"]
        self.assertEqual(tempo["primeiroPag"], "2023-03-12")
        self.assertFalse(tempo["inicioSerie"])
        self.assertEqual(tempo["mesesAtivos"], 3)
        self.assertEqual(tempo["anosAtivos"], 2)

    def test_anos_nao_consecutivos(self):
        pags = [
            _pag("11222333000181", 20210401),
            _pag("11222333000181", 20210420),
            _pag("11222333000181", 20230601),
            _pag("11222333000181", 20260110),
        ]
        tempo = tempo_por_documento(pags, 2021, 2026)["11222333000181"]
        self.assertEqual(tempo["anosAtivos"], 3)
        self.assertEqual(tempo["mesesAtivos"], 3)
        self.assertTrue(tempo["inicioSerie"])
        self.assertEqual(tempo["primeiroPag"], "2021-04-01")
        self.assertEqual(tempo["ultimoPag"], "2026-01-10")

    def test_um_mes_so(self):
        pags = [
            _pag("11222333000181", 20260504),
            _pag("11222333000181", 20260520),
        ]
        tempo = tempo_por_documento(pags, 2021, 2026)["11222333000181"]
        self.assertEqual(tempo["mesesAtivos"], 1)
        self.assertEqual(tempo["anosAtivos"], 1)
        self.assertFalse(tempo["inicioSerie"])
        self.assertEqual(tempo["primeiroPag"], "2026-05-04")
        self.assertEqual(tempo["ultimoPag"], "2026-05-20")

    def test_id_sintetico_ignorado(self):
        pags = [
            _pag("00000000000100", 20210110),
            _pag("00000000000191", 20220310),
            _pag("00000000251003", 20240110),
            _pag("11222333000181", 20240601),
        ]
        mapa = tempo_por_documento(pags, 2021, 2026)
        self.assertNotIn("00000000000100", mapa)
        self.assertNotIn("00000000000191", mapa)
        self.assertNotIn("00000000251003", mapa)
        self.assertIn("11222333000181", mapa)

    def test_extra_e_valor_zero_nao_contam(self):
        pags = [
            _pag("11222333000181", 20210110, bucket="extra"),
            _pag("11222333000181", 20220210, bruto=0),
            _pag("11222333000181", 20230310, bruto=50),
        ]
        self.assertFalse(pagamento_conta_tempo(pags[0]))
        tempo = tempo_por_documento(pags, 2021, 2026)["11222333000181"]
        self.assertEqual(tempo["primeiroPag"], "2023-03-10")
        self.assertEqual(tempo["mesesAtivos"], 1)

    def test_aplicar_tempo_omite_sintetico(self):
        empresas = [
            {"id": "11222333000181", "nome": "A"},
            {"id": "00000000000191", "nome": "Banco"},
        ]
        mapa = tempo_por_documento([_pag("11222333000181", 20210110)], 2021, 2026)
        aplicar_tempo(empresas, mapa)
        self.assertIn("tempo", empresas[0])
        self.assertNotIn("tempo", empresas[1])


class SchemaTempo(unittest.TestCase):
    def _item(self, **troca):
        item = {
            "id": "11222333000181",
            "nome": "A",
            "doc": "11.222.333/0001-81",
            "bruto": 10,
            "n": 1,
            "blocos": {},
        }
        item.update(troca)
        return item

    def test_tempo_ausente_ou_nulo_passa(self):
        self.assertTrue(validar_emp([self._item()]))
        self.assertTrue(validar_emp([self._item(tempo=None)]))

    def test_tempo_completo_passa(self):
        tempo = {
            "primeiroPag": "2021-01-15",
            "ultimoPag": "2026-12-04",
            "mesesAtivos": 68,
            "anosAtivos": 6,
            "inicioSerie": True,
            "serieDe": 2021,
            "serieAte": 2026,
        }
        self.assertTrue(validar_emp([self._item(tempo=tempo)]))

    def test_tempo_sem_campo_falha(self):
        tempo = {
            "primeiroPag": "2021-01-15",
            "ultimoPag": "2026-12-04",
            "mesesAtivos": 4,
            "anosAtivos": 2,
            "inicioSerie": True,
            "serieDe": 2021,
        }
        with self.assertRaises(ContratoJsonErro) as ctx:
            validar_emp([self._item(tempo=tempo)])
        self.assertIn("serieAte", str(ctx.exception))

    def test_inicio_serie_incoerente_falha(self):
        tempo = {
            "primeiroPag": "2023-03-12",
            "ultimoPag": "2024-06-18",
            "mesesAtivos": 3,
            "anosAtivos": 2,
            "inicioSerie": True,
            "serieDe": 2021,
            "serieAte": 2026,
        }
        with self.assertRaises(ContratoJsonErro) as ctx:
            validar_emp([self._item(tempo=tempo)])
        self.assertIn("inicioSerie", str(ctx.exception))


class PipelineTempo(unittest.TestCase):
    def test_fixture_grava_tempo_no_cnpj_valido(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            executar(_config_fixture(pasta, _csv_fixture(pasta)), pasta)
            emp = json.loads((pasta / "data" / "emp.json").read_text(encoding="utf-8"))
            mercearia = next(e for e in emp if e["id"] == "11222333000181")
            self.assertEqual(mercearia["tempo"]["primeiroPag"], "2026-01-15")
            self.assertEqual(mercearia["tempo"]["mesesAtivos"], 2)
            self.assertTrue(mercearia["tempo"]["inicioSerie"])
            self.assertEqual(validar_pasta(pasta / "data"), [])

    def test_csv_dois_anos_atravessa_a_serie(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            executar(_cfg(_csv(pasta)), pasta)
            emp = json.loads((pasta / "data" / "emp.json").read_text(encoding="utf-8"))
            antigo = json.loads((pasta / "data" / "anos" / "2025" / "emp.json").read_text(encoding="utf-8"))
            atual = next(e for e in emp if e["id"] == "11222333000181")
            passado = next(e for e in antigo if e["id"] == "11222333000181")
            self.assertEqual(atual["tempo"]["primeiroPag"], "2025-06-15")
            self.assertEqual(atual["tempo"]["ultimoPag"], "2026-01-15")
            self.assertEqual(atual["tempo"]["serieDe"], 2025)
            self.assertEqual(atual["tempo"]["serieAte"], 2026)
            self.assertTrue(atual["tempo"]["inicioSerie"])
            self.assertEqual(passado["tempo"], atual["tempo"])
            self.assertEqual(validar_pasta(pasta / "data"), [])

    def test_gravar_tempo_le_pag_anual(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            executar(_cfg(_csv(pasta)), pasta)
            emp_path = pasta / "data" / "emp.json"
            emp = json.loads(emp_path.read_text(encoding="utf-8"))
            for item in emp:
                item.pop("tempo", None)
            emp_path.write_text(json.dumps(emp), encoding="utf-8")
            gravar_tempo(pasta)
            de_novo = json.loads(emp_path.read_text(encoding="utf-8"))
            atual = next(e for e in de_novo if e["id"] == "11222333000181")
            self.assertEqual(atual["tempo"]["anosAtivos"], 2)


class PauliniaPublicada(unittest.TestCase):
    def test_cismetro_vem_desde_2021(self):
        emp = json.loads((RAIZ / "data" / "emp.json").read_text(encoding="utf-8"))
        c = next(e for e in emp if e["id"] == "19947645000164")
        self.assertTrue(c["tempo"]["inicioSerie"])
        self.assertEqual(c["tempo"]["serieDe"], 2021)
        self.assertTrue(c["tempo"]["primeiroPag"].startswith("2021-"))
        self.assertGreaterEqual(c["tempo"]["anosAtivos"], 6)

    def test_giz_comecou_depois(self):
        emp = json.loads((RAIZ / "data" / "emp.json").read_text(encoding="utf-8"))
        g = next(e for e in emp if e["id"] == "54531556000133")
        self.assertFalse(g["tempo"]["inicioSerie"])
        self.assertTrue(g["tempo"]["primeiroPag"].startswith("2025-"))

    def test_sintetico_publicado_sem_tempo(self):
        for caminho in [RAIZ / "data" / "emp.json", RAIZ / "data" / "anos" / "2021" / "emp.json"]:
            emp = json.loads(caminho.read_text(encoding="utf-8"))
            sint = [e for e in emp if str(e["id"]).startswith("000000000") or e["id"] == "00000000251003"]
            self.assertTrue(sint, caminho)
            for item in sint:
                self.assertNotIn("tempo", item)
                self.assertIsNone(item.get("tempo"))

    def test_pagina_empresa_tem_bloco_e_camada(self):
        html = (RAIZ / "empresa.html").read_text(encoding="utf-8")
        self.assertIn('id="tempoRel"', html)
        self.assertIn("@layer pages", html)
        self.assertIn("Pelo menos desde", html)
        self.assertIn("Recebe desde", html)
        self.assertIn("Pagamento único em", html)
        self.assertNotRegex(html, r"@media\s*\(\s*max-width")
