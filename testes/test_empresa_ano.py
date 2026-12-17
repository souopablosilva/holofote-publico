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

    def test_facts_valores_cabem_no_card_360(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{self.base}/empresa.html?id={self.emp}", wait_until="networkidle")
            page.locator("#conteudo").wait_for(timeout=15000)
            page.locator(".facts .fact-v").first.wait_for(timeout=5000)
            estouros = page.evaluate(
                """() => [...document.querySelectorAll('.facts .fact-v')].map(el => {
                  const card = el.closest('.card');
                  const range = document.createRange();
                  range.selectNodeContents(el);
                  const tr = range.getBoundingClientRect();
                  const cr = card.getBoundingClientRect();
                  const cs = getComputedStyle(card);
                  const padR = parseFloat(cs.paddingRight) || 0;
                  const padL = parseFloat(cs.paddingLeft) || 0;
                  const foraDir = tr.right > cr.right - padR + 0.5;
                  const foraEsq = tr.left < cr.left + padL - 0.5;
                  const cortado = el.scrollWidth > el.clientWidth + 1;
                  return {
                    text: (el.textContent || '').trim(),
                    fora: foraDir || foraEsq || cortado,
                    slack: Math.round((cr.right - padR - tr.right) * 10) / 10,
                    padR,
                    scrollW: el.scrollWidth,
                    clientW: el.clientWidth,
                  };
                }).filter(x => x.fora)"""
            )
            self.assertEqual(estouros, [], estouros)
            # breadcrumb sem o nome atual (já está no H1)
            crumbs = page.locator(".crumbs").inner_text()
            self.assertNotIn("Consórcio Giz&Lápis", crumbs)
            self.assertIn("Início", crumbs)
            self.assertIn("Quem mais recebeu", crumbs)
            self.assertEqual(
                page.locator(".crumbs > b:last-child").evaluate(
                    "el => getComputedStyle(el).display"
                ),
                "none",
            )
        finally:
            page.close()

    def test_area_breadcrumb_sem_atual_em_360(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{self.base}/area.html?a=educacao", wait_until="networkidle")
            page.locator("#nome").wait_for(timeout=10000)
            nome = page.locator("#nome").inner_text().strip()
            crumbs = page.locator(".crumbs").inner_text()
            self.assertNotIn(nome, crumbs)
            self.assertIn("Início", crumbs)
            self.assertIn("Explorar", crumbs)
        finally:
            page.close()
