"""Página do fornecedor: segmentos de ano e estado vazio."""
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from testes.apoio import RAIZ

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class EmpresaAno(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(RAIZ), **kwargs)

            def log_message(self, fmt, *args):
                return

        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.porta = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.porta}"
        cls.emp = "54531556000133"

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_anos_municipais_nos_segmentos(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"{self.base}/empresa.html?id={self.emp}", wait_until="networkidle")
        page.locator("#conteudo").wait_for(timeout=15000)
        page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=5000)
        anos = page.locator("#anosSegs .ano-seg").evaluate_all("els => els.map(e => e.dataset.ano)")
        self.assertEqual(anos, sorted(anos))
        self.assertIn("2026", anos)
        self.assertIn("2025", anos)
        self.assertIn("2024", anos)
        self.assertEqual(
            page.locator("#anosSegs .ano-seg[aria-current='true']").inner_text().strip(),
            "2026",
        )
        self.assertEqual(page.locator(".ano-bar, #anoSel").count(), 0)
        self.assertIn("Consórcio Giz&Lápis", page.locator("#nome").inner_text())
        page.close()

    def test_troca_de_ano_atualiza_total(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"{self.base}/empresa.html?id={self.emp}", wait_until="networkidle")
        page.locator("#conteudo").wait_for(timeout=15000)
        v2026 = page.locator("#valor").inner_text()
        page.locator('#anosSegs .ano-seg[data-ano="2025"]').click()
        page.wait_for_url("**ano=2025**", timeout=10000)
        page.locator("#conteudo").wait_for(timeout=15000)
        v2025 = page.locator("#valor").inner_text()
        self.assertNotEqual(v2026, v2025)
        self.assertEqual(
            page.locator("#anosSegs .ano-seg[aria-current='true']").inner_text().strip(),
            "2025",
        )
        page.close()

    def test_ano_sem_pagamento_mostra_vazio(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"{self.base}/empresa.html?id={self.emp}&ano=2024", wait_until="networkidle")
        page.locator("#vazioAno").wait_for(timeout=15000)
        self.assertIn("2024", page.locator("#vazioTitulo").inner_text())
        self.assertTrue(page.locator("#conteudo").is_hidden())
        href = page.locator("#vazioLink").get_attribute("href")
        self.assertTrue(href)
        self.assertIn(self.emp, href)
        self.assertEqual(
            page.locator("#anosSegs .ano-seg[aria-current='true']").inner_text().strip(),
            "2024",
        )
        page.close()
