"""No holofote: um gasto por pagamento, títulos e filtros."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.titulos import (
    agrupar_gastos,
    carregar,
    limpar_porque,
    titulo_do_gasto,
    titulo_ia_de,
    titulo_limpo,
)
from pipeline.tipogasto import tipo_gasto
from testes.apoio import RAIZ, ler as ler_json


class AgruparGastos(unittest.TestCase):
    def test_paulinia_178_viram_156(self):
        doc = ler_json(RAIZ / "data" / "alertas.json")
        itens = doc["itens"]
        self.assertEqual(len(itens), 178)
        gastos = agrupar_gastos(itens, doc.get("faixas"))
        self.assertEqual(len(gastos), 156)
        pids = [g["pagamento_id"] for g in gastos]
        self.assertEqual(len(pids), len(set(pids)))

    def test_ordem_alta_depois_valor(self):
        itens = [
            {"id": "a", "pagamento_id": 1, "severidade": 40, "valor": 900},
            {"id": "b", "pagamento_id": 2, "severidade": 80, "valor": 100},
            {"id": "c", "pagamento_id": 3, "severidade": 80, "valor": 500},
            {"id": "d", "pagamento_id": 2, "severidade": 50, "valor": 100},
        ]
        gastos = agrupar_gastos(itens, {"alta": 70, "media": 45})
        self.assertEqual([g["pagamento_id"] for g in gastos], [3, 2, 1])
        self.assertEqual(gastos[0]["nivel"], "Atenção alta")
        self.assertEqual(len(gastos[1]["alertas"]), 2)

    def test_sem_duplicata_na_lista(self):
        doc = ler_json(RAIZ / "data" / "alertas.json")
        gastos = agrupar_gastos(doc["itens"], doc.get("faixas"))
        hrefs = [g["principal"]["id"] for g in gastos]
        self.assertEqual(len(hrefs), len(set(hrefs)))


class TitulosIa(unittest.TestCase):
    def test_arquivo_tem_um_por_pagamento(self):
        doc = carregar(RAIZ / "data" / "titulos_ia.json")
        self.assertTrue(doc.get("habilitada"))
        mapa = doc["por_pagamento"]
        alertas = ler_json(RAIZ / "data" / "alertas.json")["itens"]
        pids = {str(a["pagamento_id"]) for a in alertas}
        self.assertEqual(set(mapa), pids)
        for titulo in mapa.values():
            self.assertLessEqual(len(str(titulo).split()), 6)
            self.assertNotIn("merece explicação", str(titulo).lower())
            self.assertNotIn("fraude", str(titulo).lower())

    def test_cemiterio_e_decoracao(self):
        cfg = {"ia": {"habilitada": True, "titulos": str(RAIZ / "data" / "titulos_ia.json")}}
        doc = carregar(RAIZ / "data" / "titulos_ia.json")
        self.assertEqual(
            titulo_do_gasto(cfg, 170700, "Lote 03: conservação de cemitérios: contempla equipe", doc),
            "Conservação de cemitérios",
        )
        self.assertEqual(
            titulo_do_gasto(
                cfg,
                163153,
                "CONTRATAÇÃO DE EMPRESA ESPECIALIZADA PARA A REALIZAÇÃO DA DECORAÇÃO NATALINA",
                doc,
            ),
            "Decoração natalina",
        )

    def test_toggle_desliga_titulo_ia(self):
        cfg = {"ia": {"habilitada": False}}
        desc = "CONTRATAÇÃO DE EMPRESA ESPECIALIZADA PARA A REALIZAÇÃO DA DECORAÇÃO NATALINA, INCLUINDO MONTAGEM"
        self.assertEqual(titulo_do_gasto(cfg, 163153, desc), titulo_limpo(desc))

    def test_fallback_sem_arquivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = {"ia": {"habilitada": True, "titulos": str(Path(tmp) / "sumiu.json")}}
            desc = "CONTRATAÇÃO DE EMPRESA PARA LOCAÇÃO DE TENDA"
            self.assertEqual(titulo_do_gasto(cfg, 99, desc), titulo_limpo(desc))

    def test_titulo_ia_corta_em_seis(self):
        t = titulo_ia_de("contratação de empresa especializada para a realização da conservação de cemitérios municipais com equipe")
        self.assertLessEqual(len(t.split()), 6)

    def test_limpar_porque_tira_metodo(self):
        bruto = (
            "Merece explicação (leitura da descrição, nota 92): Decoração de Natal. "
            "A leitura marcou o objeto como algo que não parece essencial."
        )
        limpo = limpar_porque(bruto)
        self.assertNotIn("leitura", limpo.lower())
        self.assertNotIn("nota 92", limpo.lower())
        self.assertIn("Decoração", limpo)


class TipoGastoFiltro(unittest.TestCase):
    def test_elemento_e_texto(self):
        self.assertEqual(tipo_gasto("3.3.90.51.00", "qualquer", ""), "Obras")
        self.assertEqual(tipo_gasto("3.3.90.39.00", "decoração natalina", ""), "Eventos")
        self.assertEqual(tipo_gasto("3.3.90.39.00", "serviço genérico", "Educação"), "Educação")


class ListaHtml(unittest.TestCase):
    def test_lista_sem_parede_de_filtros(self):
        tela = (RAIZ / "atencao.html").read_text(encoding="utf-8")
        self.assertIn("No holofote", tela)
        self.assertIn("Gastos que merecem explicação", tela)
        self.assertIn("Como classificamos", tela)
        self.assertIn("Nenhum gasto com esses filtros", tela)
        self.assertIn("Filtrar", tela)
        self.assertIn("agrupar", tela)
        self.assertNotIn("id=\"camadas\"", tela)
        self.assertNotIn("id=\"regras\"", tela)
        self.assertNotIn("Novos desta semana", tela)
        self.assertNotIn("fraude", tela.lower())

    def test_nav_e_comparar(self):
        lib = (RAIZ / "assets" / "lib.js").read_text(encoding="utf-8")
        self.assertIn("'No holofote'", lib)
        self.assertIn("Comparar anos", lib)
        self.assertNotIn(">Tendência<", lib)
        self.assertNotIn("'Atenção'", lib)
