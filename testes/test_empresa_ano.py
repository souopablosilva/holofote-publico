"""Página do fornecedor: filtro de ano e estado vazio."""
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

    def test_anos_do_fornecedor_no_select(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"{self.base}/empresa.html?id={self.emp}", wait_until="networkidle")
        page.locator("#conteudo").wait_for(timeout=15000)
        opts = page.locator("#anoSel option").evaluate_all("els => els.map(e => ({v:e.value,t:e.textContent}))")
        self.assertTrue(opts)
        self.assertTrue(all(" · R$" in o["t"] for o in opts))
        anos = [o["v"] for o in opts]
        self.assertEqual(anos, sorted(anos, reverse=True))
        self.assertIn("2026", anos)
        self.assertIn("2025", anos)
        self.assertNotIn("2024", anos)
        self.assertIn("Consórcio Giz&Lápis", page.locator("#nome").inner_text())
        page.close()

    def test_troca_de_ano_atualiza_total(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(f"{self.base}/empresa.html?id={self.emp}", wait_until="networkidle")
        page.locator("#conteudo").wait_for(timeout=15000)
        v2026 = page.locator("#valor").inner_text()
        page.locator("#anoSel").select_option("2025")
        page.wait_for_url("**ano=2025**", timeout=10000)
        page.locator("#conteudo").wait_for(timeout=15000)
        v2025 = page.locator("#valor").inner_text()
        self.assertNotEqual(v2026, v2025)
        self.assertIn("2025", page.locator("#anoSel option:checked").inner_text())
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
        page.close()
