"""Segmentos de ano (Direção C) e chips do No holofote."""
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

    def test_home_segmentos_fit_content_desktop(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"http://127.0.0.1:{self.port}/index.html", wait_until="networkidle")
            page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=5000)
            med = page.evaluate(
                """() => {
                  const segs = document.getElementById('anosSegs');
                  const cs = getComputedStyle(segs);
                  const h1 = document.querySelector('main h1');
                  const navCmp = [...document.querySelectorAll('.topnav a')].some(a => /Comparar/.test(a.textContent || ''));
                  return {
                    display: cs.display,
                    width: cs.width,
                    segsW: segs.getBoundingClientRect().width,
                    parentW: segs.parentElement.getBoundingClientRect().width,
                    nAnos: segs.querySelectorAll('.ano-seg').length,
                    anoBar: !!document.querySelector('.ano-bar, #anoSel'),
                    compararNoNav: navCmp,
                    h1: (h1 && h1.textContent || '').includes('prefeitura'),
                  };
                }"""
            )
            self.assertIn(med["display"], ("inline-flex", "flex"))
            self.assertGreaterEqual(med["nAnos"], 2)
            self.assertLess(med["segsW"] + 40, med["parentW"])
            self.assertFalse(med["anoBar"])
            self.assertTrue(med["compararNoNav"])
            self.assertTrue(med["h1"])
        finally:
            page.close()

    def test_empresa_segmentos_sem_barra_antiga(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(
                f"http://127.0.0.1:{self.port}/empresa.html?id=54531556000133",
                wait_until="networkidle",
            )
            page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=10000)
            med = page.evaluate(
                """() => {
                  const segs = document.getElementById('anosSegs');
                  const cs = getComputedStyle(segs);
                  return {
                    nAnos: segs.querySelectorAll('.ano-seg').length,
                    segsW: segs.getBoundingClientRect().width,
                    parentW: segs.parentElement.getBoundingClientRect().width,
                    display: cs.display,
                    anoBar: !!document.querySelector('.ano-bar, #anoSel'),
                  };
                }"""
            )
            self.assertGreaterEqual(med["nAnos"], 2)
            self.assertLess(med["segsW"] + 40, med["parentW"])
            self.assertFalse(med["anoBar"])
            self.assertIn(med["display"], ("inline-flex", "flex"))
        finally:
            page.close()

    def test_area_segmentos_mobile_largura_total(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(
                f"http://127.0.0.1:{self.port}/area.html?a=educacao",
                wait_until="networkidle",
            )
            page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=10000)
            med = page.evaluate(
                """() => {
                  const segs = document.getElementById('anosSegs');
                  const cs = getComputedStyle(segs);
                  const wrap = document.querySelector('main.wrap, #main.wrap, main .wrap');
                  const parent = segs.closest('.anos-bloco') || segs.parentElement;
                  return {
                    width: cs.width,
                    segsW: Math.round(segs.getBoundingClientRect().width),
                    parentW: Math.round(parent.getBoundingClientRect().width),
                    anoBar: !!document.querySelector('.ano-bar, #anoSel'),
                    temParcial: !!(document.getElementById('notaParcial') && !document.getElementById('notaParcial').hidden),
                  };
                }"""
            )
            self.assertFalse(med["anoBar"])
            self.assertAlmostEqual(med["segsW"], med["parentW"], delta=4)
            self.assertTrue(med["temParcial"])
        finally:
            page.close()

    def test_holofote_chips_e_anos_desktop(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"http://127.0.0.1:{self.port}/atencao.html", wait_until="networkidle")
            page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=5000)
            page.locator("#chipPeriodo").wait_for(timeout=5000)
            med = page.evaluate(
                """() => {
                  const segs = document.getElementById('anosSegs');
                  const chips = document.getElementById('filtrosChips');
                  const movel = document.querySelector('.barra-movel');
                  const h1 = document.querySelector('main h1');
                  const sum = document.getElementById('sumChips');
                  return {
                    segs: !!segs,
                    nAnos: segs.querySelectorAll('.ano-seg').length,
                    chipsDisplay: getComputedStyle(chips).display,
                    movelDisplay: getComputedStyle(movel).display,
                    chipH: Math.round(document.getElementById('chipPeriodo').getBoundingClientRect().height),
                    h1: (h1 && h1.textContent || '').trim(),
                    sumChips: !!sum,
                    segsW: segs.getBoundingClientRect().width,
                    parentW: segs.parentElement.getBoundingClientRect().width,
                  };
                }"""
            )
            self.assertTrue(med["segs"])
            self.assertGreaterEqual(med["nAnos"], 2)
            self.assertEqual(med["chipsDisplay"], "flex")
            self.assertEqual(med["movelDisplay"], "none")
            self.assertEqual(med["chipH"], 40)
            self.assertEqual(med["h1"], "No holofote")
            self.assertFalse(med["sumChips"])
            self.assertLess(med["segsW"] + 40, med["parentW"])
            page.locator("#chipTipo").click()
            page.locator("#popTipo:not([hidden])").wait_for(timeout=3000)
            page.locator("#popTipo button.opt").first.click()
        finally:
            page.close()

    def test_holofote_mobile_mantem_folha(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"http://127.0.0.1:{self.port}/atencao.html", wait_until="networkidle")
            page.locator("#abrirFiltro").wait_for(timeout=5000)
            chips = page.locator("#filtrosChips")
            self.assertEqual(chips.evaluate("el => getComputedStyle(el).display"), "none")
            page.locator("#abrirFiltro").click()
            page.locator("#folha:not([hidden])").wait_for(timeout=3000)
            self.assertTrue(page.locator("#periodoFiltroMovel").is_visible())
            sel = page.locator("#periodoFiltroMovel")
            box = sel.bounding_box()
            self.assertAlmostEqual(box["height"], 44, delta=1)
            self.assertEqual(sel.evaluate("el => getComputedStyle(el).borderRadius"), "8px")
        finally:
            page.close()
