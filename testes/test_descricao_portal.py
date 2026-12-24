"""Descrição cortada pelo portal: itens em lista, aviso honesto e objeto do PNCP. Sem rede."""
import json
import subprocess
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pipeline.descricao import (
    AVISO_TRUNCADO,
    fechar_com_reticencias,
    item_truncado,
    itens_da_descricao,
    objeto_legivel,
)
from pipeline.paginas import gerar, html_descricao_portal, html_objeto_pncp
from testes.apoio import RAIZ
from testes.test_alerta_pagina import _alerta, _cfg, _municipio_minimo, _regras

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ITEM_LOTE_3 = "Lote 03: Conservação de Cemitérios: Contempla equipe de manutenção em cemitérios."
ITEM_LOTE_2 = (
    "Lote 02: Manutenção de Áreas Verdes: Abrange roçada manual;roçada mecanizada; "
    "equipe de podas e supressão de árvores; e"
)
ITEM_LOTE_1 = (
    "Lote 01: Gestão Integrada de Resíduos Sólidos Urbanos: Inclui coleta manual, "
    "mecanizada e automatizada, transporte de re"
)
DESC_170700 = f"{ITEM_LOTE_3} | {ITEM_LOTE_2} | {ITEM_LOTE_1}"
OBJETO = "SERVIÇOS ESSENCIAIS DE LIMPEZA URBANA NO MUNICÍPIO DE ITAPORÃ DO SUL."
COMPLETO_120 = "A" * 60 + " " + "B" * 59  # 120 caracteres, sem ponto final


def _js(script, entrada):
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / "entrada.json"
        arquivo.write_text(json.dumps(entrada), encoding="utf-8")
        r = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            env={"ENTRADA": str(arquivo), "PATH": "/usr/local/bin:/usr/bin:/bin"},
        )
    if r.returncode != 0:
        raise AssertionError(r.stderr or r.stdout)
    return json.loads(r.stdout)


_LE = "import { readFileSync } from 'node:fs'; const casos = JSON.parse(readFileSync(process.env.ENTRADA, 'utf8'));"


class ItensEmLista(unittest.TestCase):
    def test_separa_itens_e_conta_o_resumo(self):
        itens, extra = itens_da_descricao(DESC_170700)
        self.assertEqual(itens, [ITEM_LOTE_3, ITEM_LOTE_2, ITEM_LOTE_1])
        self.assertEqual(extra, 0)
        itens, extra = itens_da_descricao("MONITOR | NOBREAK (+26 itens)")
        self.assertEqual(itens, ["MONITOR", "NOBREAK"])
        self.assertEqual(extra, 26)

    def test_html_vira_lista_com_um_item_por_linha(self):
        html = html_descricao_portal(DESC_170700)
        self.assertEqual(html.count("<li>"), 3)
        self.assertNotIn(" | ", html)
        self.assertIn("<ul", html)
        self.assertNotIn("desc-toggle", html)

    def test_resumo_de_itens_vira_linha_propria(self):
        html = html_descricao_portal("Monitor | Nobreak | Mouse (+26 itens)")
        self.assertEqual(html.count("<li>"), 3)
        self.assertIn("e mais 26 itens", html)

    def test_texto_unico_curto_nao_tem_botao_nem_lista(self):
        html = html_descricao_portal("Material de expediente")
        self.assertNotIn("<ul", html)
        self.assertNotIn("desc-toggle", html)
        self.assertNotIn("desc-aviso", html)

    def test_texto_unico_longo_mantem_o_botao(self):
        longo = ("Aquisição de material de consumo para as unidades de saúde do município. " * 5).strip()
        html = html_descricao_portal(longo)
        self.assertIn("Ver descrição completa", html)
        self.assertNotIn("desc-aviso", html)


class TextoCortadoNaFonte(unittest.TestCase):
    def test_casos_reais_de_170700(self):
        self.assertTrue(item_truncado(ITEM_LOTE_2))
        self.assertTrue(item_truncado(ITEM_LOTE_1))
        self.assertEqual(len(ITEM_LOTE_1), 120)
        self.assertFalse(item_truncado(ITEM_LOTE_3))

    def test_sem_falso_positivo_em_texto_curto_e_completo(self):
        for texto in ("", "Material de expediente", "MONITOR", "Folha de pagamento", ITEM_LOTE_3):
            with self.subTest(texto=texto):
                self.assertFalse(item_truncado(texto))

    def test_pontuacao_final_e_texto_longo_demais_nao_sao_corte(self):
        self.assertFalse(item_truncado(COMPLETO_120[:-1] + "."))
        self.assertFalse(item_truncado(COMPLETO_120[:-1] + ")"))
        self.assertFalse(item_truncado(COMPLETO_120 + "X"))  # 121: não é a coluna do portal
        self.assertFalse(item_truncado(COMPLETO_120[:-3] + "..."))  # resumo nosso, não do portal
        self.assertTrue(item_truncado(COMPLETO_120))

    def test_perto_do_limite_so_vale_se_o_fim_e_aberto(self):
        base = "x" * 112
        self.assertTrue(item_truncado(base + " de"))  # 115, termina em preposição
        self.assertTrue(item_truncado(base + "  a;"))  # 116, termina em ';'
        self.assertFalse(item_truncado(base + " 123"))  # 116, fim de número
        self.assertFalse(item_truncado("x" * 114 + "y"))  # 115 sem sinal de corte
        self.assertFalse(item_truncado("x" * 100 + " de"))  # curto: o portal não cortou

    def test_reticencias_substituem_pontuacao_aberta(self):
        self.assertEqual(fechar_com_reticencias("transporte de re"), "transporte de re…")
        self.assertEqual(fechar_com_reticencias("árvores; e"), "árvores; e…")
        self.assertEqual(fechar_com_reticencias("coleta,"), "coleta…")

    def test_lista_fecha_item_cortado_e_avisa_so_uma_vez(self):
        html = html_descricao_portal(DESC_170700)
        self.assertIn("supressão de árvores; e…</li>", html)
        self.assertIn("transporte de re…</li>", html)
        self.assertIn("cemitérios.</li>", html)
        self.assertEqual(html.count(AVISO_TRUNCADO), 1)
        self.assertIn("limite de 120 caracteres por item", AVISO_TRUNCADO)

    def test_sem_corte_nao_tem_aviso(self):
        html = html_descricao_portal(f"{ITEM_LOTE_3} | Monitor")
        self.assertNotIn("desc-aviso", html)
        self.assertNotIn("…", html)

    def test_texto_que_ja_e_do_pncp_nao_leva_aviso(self):
        html = html_descricao_portal(COMPLETO_120, do_pncp=True)
        self.assertNotIn("desc-aviso", html)

    def test_dado_bruto_nao_muda(self):
        antes = DESC_170700
        html_descricao_portal(DESC_170700)
        self.assertEqual(DESC_170700, antes)
        self.assertTrue(DESC_170700.endswith("transporte de re"))

    def test_python_e_js_decidem_igual(self):
        pag = json.loads((RAIZ / "data" / "pag.json").read_text(encoding="utf-8"))
        textos = pag["dicts"]["desc"]
        reais = sorted({seg for d in textos for seg in itens_da_descricao(d)[0]})
        casos = [
            "", "Material de expediente", ITEM_LOTE_1, ITEM_LOTE_2, ITEM_LOTE_3, COMPLETO_120,
            COMPLETO_120 + "X", "x" * 112 + " de", "x" * 112 + "  a;", "x" * 112 + " 123", *reais,
        ]
        js = _js(
            "import { itemTruncado, fecharComReticencias } from './assets/lib.js';" + _LE +
            "console.log(JSON.stringify(casos.map(c => [itemTruncado(c), fecharComReticencias(c)])));",
            casos,
        )
        py = [[item_truncado(c), fechar_com_reticencias(c)] for c in casos]
        self.assertEqual(py, js)
        self.assertGreater(sum(1 for c in reais if item_truncado(c)), 100)


class ObjetoDoPncp(unittest.TestCase):
    def test_objeto_legivel_sai_da_caixa_alta(self):
        self.assertEqual(
            objeto_legivel(OBJETO),
            "Serviços essenciais de limpeza urbana no município de Itaporã do Sul.",
        )
        self.assertEqual(objeto_legivel("Já está em frase comum."), "Já está em frase comum.")

    def test_python_e_js_escrevem_igual(self):
        casos = [OBJETO, "Já está em frase comum.", "", "COMPRA DE ÁLCOOL. ENTREGA NA CIDADE DE SÃO PAULO, EM LOTES."]
        js = _js(
            "import { objetoLegivel } from './assets/lib.js';" + _LE +
            "console.log(JSON.stringify(casos.map(objetoLegivel)));",
            casos,
        )
        self.assertEqual([objeto_legivel(c) for c in casos], js)

    def test_bloco_aparece_quando_difere_da_descricao(self):
        html = html_objeto_pncp(OBJETO, DESC_170700)
        self.assertIn("Objeto completo no contrato (PNCP)", html)
        self.assertIn("Serviços essenciais de limpeza urbana", html)

    def test_bloco_some_sem_objeto_ou_se_ja_e_a_descricao(self):
        self.assertEqual(html_objeto_pncp("", DESC_170700), "")
        self.assertEqual(html_objeto_pncp(OBJETO, OBJETO), "")


def _gerar_pagina(desc, objeto):
    """Gera gastos/9.html numa pasta temporária; com objeto, liga o pagamento a um processo do PNCP."""
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "data").mkdir()
        (raiz / "municipios" / "vila").mkdir(parents=True)
        if objeto:
            (raiz / "municipios" / "vila" / "pncp.json").write_text(json.dumps({
                "processos": [{"id": "p1", "objeto": objeto, "url": "https://exemplo.invalid/p1"}],
                "porPagamento": {"9": {"processoId": "p1", "confianca": "alta", "criterio": "teste"}},
            }), encoding="utf-8")
        (raiz / "data" / "novos.json").write_text(
            json.dumps({"atualizado_em": "2026-12-14", "rotulo": "14/12/2026", "ids": []}), encoding="utf-8"
        )
        (raiz / "data" / "municipio.json").write_text(json.dumps(_municipio_minimo()), encoding="utf-8")
        (raiz / "data" / "alertas.json").write_text(json.dumps({
            "faixas": {"alta": 70, "media": 45},
            "regras": _regras(),
            "camadas": [{"id": "cruzamento", "titulo": "Cruzamento"}],
            "itens": [_alerta(descricao=desc)],
        }), encoding="utf-8")
        (raiz / "data" / "pag.json").write_text(json.dumps({
            "fields": ["id", "data", "desc", "proc", "fav", "docId"],
            "dicts": {"desc": [desc], "proc": ["99/2026"], "fav": ["EMPRESA NOVA LTDA"], "docId": ["11222333000181"]},
            "rows": [[9, 20260323, 0, 0, 0, 0]],
        }), encoding="utf-8")
        gerar(raiz, _cfg())
        return (raiz / "gastos" / "9.html").read_text(encoding="utf-8")


class PaginaGerada(unittest.TestCase):
    def test_pagina_com_processo_no_pncp_mostra_o_objeto(self):
        html = _gerar_pagina(DESC_170700, OBJETO)
        self.assertEqual(html.count("<li>"), 3)
        self.assertIn(AVISO_TRUNCADO, html)
        self.assertIn("Objeto completo no contrato (PNCP)", html)
        self.assertIn("Serviços essenciais de limpeza urbana no município de Itaporã do Sul.", html)

    def test_pagina_sem_processo_nao_mostra_bloco(self):
        html = _gerar_pagina(DESC_170700, "")
        self.assertNotIn("Objeto completo no contrato", html)
        self.assertIn(AVISO_TRUNCADO, html)

    def test_objeto_que_completa_a_descricao_nao_repete_nem_avisa(self):
        cortada = OBJETO[:40]
        html = _gerar_pagina(cortada, OBJETO)
        self.assertNotIn("Objeto completo no contrato", html)
        self.assertNotIn("desc-aviso", html)

    def test_pagina_real_de_170700(self):
        html = (RAIZ / "gastos" / "170700.html").read_text(encoding="utf-8")
        self.assertEqual(html.count('<ul class="small desc-itens">'), 1)
        self.assertIn("transporte de re…</li>", html)
        self.assertIn(AVISO_TRUNCADO, html)
        self.assertIn("Objeto completo no contrato (PNCP)", html)
        self.assertNotIn("re</p>", html)


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class TelaReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(RAIZ), **kwargs)

            def log_message(self, fmt, *args):
                return

        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()

    def _abrir(self, largura, caminho):
        page = self.browser.new_page(viewport={"width": largura, "height": 800})
        erros = []
        page.on("pageerror", lambda exc: erros.append(str(exc)))
        page.goto(self.base + caminho, wait_until="networkidle")
        return page, erros

    def test_gasto_170700_sem_overflow_e_com_lista(self):
        for largura in (360, 1280):
            with self.subTest(largura=largura):
                page, erros = self._abrir(largura, "/gastos/170700.html")
                try:
                    self.assertEqual(page.locator(".desc-itens li").count(), 3)
                    self.assertTrue(page.locator(".desc-aviso").is_visible())
                    self.assertTrue(page.locator(".objeto-pncp").is_visible())
                    self.assertEqual(page.locator(".desc-toggle").count(), 0)
                    largura_doc = page.evaluate("document.documentElement.scrollWidth")
                    self.assertLessEqual(largura_doc, largura)
                    self.assertEqual(erros, [])
                finally:
                    page.close()

    def test_pagamento_dinamico_mostra_lista_aviso_e_objeto(self):
        for largura in (360, 1280):
            with self.subTest(largura=largura):
                page, erros = self._abrir(largura, "/pagamento.html?id=170700")
                try:
                    page.locator(".desc-itens li").first.wait_for(timeout=10000)
                    self.assertEqual(page.locator(".desc-itens li").count(), 3)
                    self.assertTrue(page.locator(".desc-aviso").is_visible())
                    self.assertIn("transporte de re…", page.locator(".desc-itens").inner_text())
                    self.assertTrue(page.locator(".objeto-pncp").is_visible())
                    self.assertIn("Objeto completo no contrato (PNCP)", page.locator(".objeto-pncp").inner_text())
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), largura)
                    self.assertEqual(erros, [])
                finally:
                    page.close()


if __name__ == "__main__":
    unittest.main()
