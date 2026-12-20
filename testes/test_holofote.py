"""No holofote: um gasto por pagamento, títulos e filtros."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from pipeline.titulos import (
    agrupar_gastos,
    carregar,
    limpar_porque,
    paragrafos_porque,
    titulo_do_gasto,
    titulo_ia_de,
    titulo_limpo,
)
from pipeline.tipogasto import tipo_gasto
from testes.apoio import RAIZ, ler as ler_json

_TITULO_SEM_ACENTO = re.compile(
    r"(?i)(?:\bao\s|\bcao\b|\bate\s|\bremocao\b|\blocacao\b|\bcontratacao\b|"
    r"\bmanutencao\b|\bconservacao\b|\bpredio\b|\biluminacao\b)"
)
_TITULO_GRUDADO = re.compile(
    r"(?i)(?:limpezade|eatividades|paraimplant|empresasespecial|frotaMunicipal)"
)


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
        self.assertTrue(pids.issubset(set(mapa)), "faltam títulos IA dos alertas")
        self.assertGreaterEqual(len(mapa), len(pids))
        for titulo in mapa.values():
            self.assertLessEqual(len(str(titulo).split()), 6, titulo)
            self.assertNotRegex(
                str(titulo),
                r"[–—-]\s*(?:\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{1,2}/\d{4})\s*$",
                f"data no título (vai na meta): {titulo}",
            )
            self.assertNotIn("merece explicação", str(titulo).lower())
            self.assertNotIn("fraude", str(titulo).lower())
            self.assertFalse(
                str(titulo).lower().startswith("contrato de rateio"),
                f"prefixo administrativo no título: {titulo}",
            )

    def test_cemiterio_e_decoracao(self):
        cfg = {"ia": {"habilitada": True, "titulos": str(RAIZ / "data" / "titulos_ia.json")}}
        doc = carregar(RAIZ / "data" / "titulos_ia.json")
        # 170700 reúne 3 lotes (limpeza urbana, áreas verdes, cemitérios): o título é do conjunto.
        self.assertEqual(
            titulo_do_gasto(cfg, 170700, "Lote 03: conservação de cemitérios: contempla equipe", doc),
            "Serviços essenciais de limpeza urbana",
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

    def test_titulo_ia_tira_letra_solta(self):
        from pipeline.titulos import limpar_titulo_gravado
        self.assertEqual(
            titulo_ia_de("FISIOTERAPIA NEUROMENTAL INFANTIL I"),
            "Fisioterapia neuromental infantil",
        )
        self.assertEqual(
            limpar_titulo_gravado("Fisioterapia neuromotor infantil i"),
            "Fisioterapia neuromotor infantil",
        )
        self.assertEqual(
            limpar_titulo_gravado("Cateter venoso média permanência 22 g"),
            "Cateter venoso média permanência 22 g",
        )
        self.assertEqual(
            limpar_titulo_gravado("Rateio do consórcio – 12/01"),
            "Rateio do consórcio",
        )
        self.assertEqual(
            titulo_do_gasto(
                {"ia": {"habilitada": True, "titulos": str(RAIZ / "data" / "titulos_ia.json")}},
                999001,
                "GIRA CARROSSEL",
                {"habilitada": True, "por_pagamento": {"999001": "Gira carrossel – 02/09"}},
            ),
            "Gira carrossel",
        )

    def test_limpar_porque_tira_metodo(self):
        bruto = (
            "Merece explicação (leitura da descrição, nota 92): Decoração de Natal. "
            "A leitura marcou o objeto como algo que não parece essencial."
        )
        limpo = limpar_porque(bruto)
        self.assertNotIn("leitura", limpo.lower())
        self.assertNotIn("nota 92", limpo.lower())
        self.assertIn("Decoração", limpo)

    def test_titulos_sem_acento_comum_nem_grudado(self):
        mapa = carregar(RAIZ / "data" / "titulos_ia.json")["por_pagamento"]
        alertas = ler_json(RAIZ / "data" / "alertas.json")["itens"]
        # Curadoria dos alertas: o mapa completo (todos os pagamentos) é gerado
        # automaticamente e pode trazer "ao"/"a" sem ser erro de acentuação.
        pids = {str(a["pagamento_id"]) for a in alertas}
        for pid in pids:
            titulo = mapa[pid]
            with self.subTest(pid=pid, titulo=titulo):
                self.assertFalse(
                    _TITULO_SEM_ACENTO.search(titulo),
                    f"título sem acento comum: {titulo}",
                )
                self.assertFalse(
                    _TITULO_GRUDADO.search(titulo),
                    f"palavras grudadas: {titulo}",
                )
                self.assertLessEqual(len(str(titulo).split()), 6, titulo)
                self.assertFalse(re.search(r"(?i)\b(lote|item)\s*\d+", titulo))

    def test_porque_neutro_dois_paragrafos(self):
        alerta = {
            "valor": 321036270,
            "porque": "O enfeite não é serviço essencial. Não é uma irregularidade — conclusão.",
            "regra": "objeto_chamativo",
        }
        pags = paragrafos_porque(alerta, {"bruto": 321036270}, "Decoração natalina")
        self.assertEqual(len(pags), 2)
        texto = " ".join(pags).lower()
        self.assertIn("r$", texto)
        self.assertIn("decoração natalina", texto)
        self.assertIn("prefeitura pode esclarecer", texto)
        self.assertNotIn("enfeite", texto)
        self.assertNotIn("irregularidade", texto)
        self.assertNotIn("conclusão", texto)
        self.assertNotIn("—", " ".join(pags))
        self.assertNotIn("pedido", texto)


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
        self.assertIn("É um ponto de atenção, não uma acusação.", tela)
        # Direção C: segmentos de ano (montarAnosSegs) + chips; Como = link → sheet
        self.assertIn('id="anosHost"', tela)
        self.assertIn("montarAnosSegs", tela)
        self.assertIn('id="chipPeriodo"', tela)
        self.assertIn('id="chipTipo"', tela)
        self.assertIn('id="chipNivel"', tela)
        self.assertIn('id="abrirComo"', tela)
        self.assertIn('id="folhaComo"', tela)
        self.assertNotIn("<details", tela)
        self.assertNotIn("optgroup", tela)
        self.assertIn("Todos os níveis", tela)
        self.assertIn("Todos os tipos", tela)
        self.assertNotIn("Toda a atenção", tela)
        self.assertNotIn("até agora", tela)
        self.assertNotIn("DIREÇÃO C", tela)
        self.assertIn("Nenhum gasto com esses filtros", tela)
        self.assertIn("Filtros", tela)
        self.assertIn("agrupar", tela)
        self.assertNotIn("id=\"camadas\"", tela)
        self.assertNotIn("id=\"regras\"", tela)
        self.assertNotIn("Novos desta semana", tela)
        self.assertNotIn("fraude", tela.lower())
        # texto do painel: três cards, níveis e fontes públicas
        painel = tela.split('id="folhaComo"', 1)[1].split('id="entendiComo"', 1)[0]
        mais = painel.lower()
        self.assertIn("o que analisamos", mais)
        self.assertIn("os três níveis", mais)
        self.assertIn("fontes públicas cruzadas", mais)
        self.assertIn("atenção alta", mais)
        self.assertIn("atenção média", mais)
        self.assertIn("atenção baixa", mais)
        self.assertIn("ceis/cnep", mais)
        self.assertIn("tse", mais)
        self.assertIn("receita federal", mais)
        self.assertIn("nunca uma acusação", mais)
        self.assertNotIn("objeto_chamativo", mais)
        self.assertNotIn("severidade", mais)
        self.assertNotIn("score", mais)
        self.assertNotIn("fraude", mais)

    def test_nav_e_comparar(self):
        lib = (RAIZ / "assets" / "lib.js").read_text(encoding="utf-8")
        home = (RAIZ / "index.html").read_text(encoding="utf-8")
        explorar = (RAIZ / "home-b-mapa.html").read_text(encoding="utf-8")
        atencao = (RAIZ / "atencao.html").read_text(encoding="utf-8")
        self.assertIn("'No holofote'", lib)
        # Comparar anos só no menu (topnav/tabbar), não na barra de ano.
        self.assertIn("tendencia.html", lib)
        self.assertIn("Comparar anos", lib)
        self.assertIn("comparar", lib)
        self.assertIn("'trend'", lib)
        self.assertNotIn("filtro-bar-acao", lib)
        self.assertNotIn("acaoComparar", lib)
        self.assertNotIn("(até agora)", lib)
        self.assertNotIn("Comparar anos", home)
        self.assertNotIn("Comparar anos", explorar)
        self.assertNotIn("tendencia.html", atencao)
        self.assertNotIn(">Tendência<", lib)
        self.assertNotIn("'Atenção'", lib)
