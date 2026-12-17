"""Barra de filtros compartilhada: alinhamento e anatomia dos selects."""
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from testes.apoio import RAIZ

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class BarraFiltros(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_ano_bar_alinha_com_conteudo_e_select_44(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"http://127.0.0.1:{self.port}/index.html", wait_until="networkidle")
            page.locator("#anoSel").wait_for(timeout=5000)
            med = page.evaluate(
                """() => {
                  const label = document.querySelector('.ano-bar .campo-filtro > span, .ano-bar .campo-ano > span');
                  const sel = document.querySelector('.ano-bar select');
                  const h1 = document.querySelector('main h1, #main h1');
                  const wrapBar = document.querySelector('.ano-bar > .wrap');
                  const mainWrap = document.querySelector('main.wrap, #main > .wrap, #main');
                  const cs = getComputedStyle(sel);
                  const pad = getComputedStyle(wrapBar).paddingTop;
                  return {
                    labelL: label.getBoundingClientRect().left,
                    h1L: h1.getBoundingClientRect().left,
                    selH: sel.getBoundingClientRect().height,
                    radius: cs.borderRadius,
                    padTop: pad,
                    gap: getComputedStyle(wrapBar).gap || getComputedStyle(wrapBar).columnGap,
                  };
                }"""
            )
            self.assertAlmostEqual(med["labelL"], med["h1L"], delta=1)
            self.assertAlmostEqual(med["selH"], 44, delta=1)
            self.assertEqual(med["radius"], "8px")
            self.assertEqual(med["padTop"], "12px")
            self.assertIn(med["gap"], ("16px", "normal"))
        finally:
            page.close()

    def test_holofote_usa_mesma_barra(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"http://127.0.0.1:{self.port}/atencao.html", wait_until="networkidle")
            page.locator("#periodoFiltro").wait_for(timeout=5000)
            med = page.evaluate(
                """() => {
                  const bar = document.querySelector('.filtro-bar--holofote');
                  const label = bar.querySelector('.campo-filtro > span');
                  const sels = [...bar.querySelectorAll('select')];
                  const h1 = document.querySelector('main h1');
                  const wrap = bar.querySelector(':scope > .wrap');
                  const hs = sels.map(s => Math.round(s.getBoundingClientRect().height));
                  const rs = sels.map(s => getComputedStyle(s).borderRadius);
                  return {
                    visible: getComputedStyle(bar).display !== 'none',
                    labelL: label.getBoundingClientRect().left,
                    h1L: h1.getBoundingClientRect().left,
                    hs, rs,
                    padTop: getComputedStyle(wrap).paddingTop,
                    gap: getComputedStyle(wrap).gap || getComputedStyle(wrap).columnGap,
                    bg: getComputedStyle(bar).backgroundColor,
                  };
                }"""
            )
            self.assertTrue(med["visible"])
            self.assertAlmostEqual(med["labelL"], med["h1L"], delta=1)
            self.assertTrue(all(h == 44 for h in med["hs"]), med["hs"])
            self.assertTrue(all(r == "8px" for r in med["rs"]), med["rs"])
            self.assertEqual(med["padTop"], "12px")
            self.assertEqual(med["gap"], "16px")
        finally:
            page.close()

    def test_holofote_mobile_mantem_folha(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"http://127.0.0.1:{self.port}/atencao.html", wait_until="networkidle")
            page.locator("#abrirFiltro").wait_for(timeout=5000)
            desk = page.locator("#filtrosLargos")
            self.assertEqual(desk.evaluate("el => getComputedStyle(el).display"), "none")
            page.locator("#abrirFiltro").click()
            page.locator("#folha:not([hidden])").wait_for(timeout=3000)
            self.assertTrue(page.locator("#periodoFiltroMovel").is_visible())
        finally:
            page.close()
