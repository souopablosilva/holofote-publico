"""e2e Direção C: segmentos de ano, chips e Como classificamos."""
import threading
import unittest
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from testes.apoio import RAIZ

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

AXE = RAIZ / "testes" / "vendor" / "axe.min.js"


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class HolofoteDirecaoC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_segmentos_ano_na_url_e_scroll(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            cur = page.locator("#anosSegs .ano-seg[aria-current='true']")
            cur.wait_for(timeout=5000)
            self.assertEqual(cur.inner_text().strip(), "2026")
            # ano ativo visível na viewport do radiogroup
            vis = page.evaluate(
                """() => {
                  const el = document.querySelector('#anosSegs .ano-seg[aria-current="true"]');
                  const r = el.getBoundingClientRect();
                  const box = document.getElementById('anosSegs').getBoundingClientRect();
                  return r.left >= box.left - 2 && r.right <= box.right + 2;
                }"""
            )
            self.assertTrue(vis)
            # troca de ano navega com ?ano=
            page.locator('#anosSegs .ano-seg[data-ano="2024"]').click()
            page.wait_for_url("**ano=2024**", timeout=8000)
            self.assertIn("ano=2024", page.url)
            page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=5000)
            self.assertEqual(
                page.locator("#anosSegs .ano-seg[aria-current='true']").inner_text().strip(),
                "2024",
            )
        finally:
            page.close()

    def test_chip_abre_popover_e_limpar_mantem_ano(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"{self.base}/atencao.html?ano=2025", wait_until="networkidle")
            page.locator("#chipPeriodo").click()
            page.locator("#popPeriodo:not([hidden])").wait_for(timeout=3000)
            page.locator("#popPeriodo button.opt").nth(1).click()
            page.wait_for_timeout(200)
            self.assertIn("mes=", page.url)
            self.assertIn("ano=2025", page.url)
            # Limpar tudo remove mês/tipo/nível, mantém ano
            page.locator("#limparChips").click()
            page.wait_for_timeout(200)
            self.assertNotIn("mes=", page.url)
            self.assertIn("ano=2025", page.url)
            self.assertEqual(
                page.locator("#anosSegs .ano-seg[aria-current='true']").inner_text().strip(),
                "2025",
            )
        finally:
            page.close()

    def test_como_classificamos_sheet(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            page.locator("#abrirComo").click()
            page.locator("#folhaComo:not([hidden])").wait_for(timeout=3000)
            txt = page.locator("#folhaComo .mais").inner_text().lower()
            self.assertIn("o que analisamos", txt)
            self.assertIn("os três níveis", txt)
            self.assertIn("fontes públicas cruzadas", txt)
            self.assertIn("atenção alta", txt)
            self.assertIn("atenção média", txt)
            self.assertIn("atenção baixa", txt)
            self.assertIn("ceis/cnep", txt)
            self.assertIn("tse", txt)
            self.assertIn("receita federal", txt)
            self.assertNotIn("fraude", txt)
            self.assertNotIn("severidade", txt)
            self.assertNotIn("score", txt)
            self.assertNotIn("objeto_chamativo", txt)
            page.locator("#entendiComo").click()
            page.wait_for_function(
                "() => document.getElementById('folhaComo').hasAttribute('hidden')",
                timeout=3000,
            )
            page.locator("#abrirComo").click()
            page.locator("#folhaComo:not([hidden])").wait_for(timeout=3000)
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => document.getElementById('folhaComo').hasAttribute('hidden')",
                timeout=3000,
            )
            self.assertEqual(
                page.evaluate("() => document.activeElement && document.activeElement.id"),
                "abrirComo",
            )
        finally:
            page.close()

    @unittest.skipUnless(AXE.exists(), "axe.min.js ausente")
    def test_axe_holofote_aa(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            page.add_script_tag(path=str(AXE))
            graves = page.evaluate(
                """async () => {
                  const r = await axe.run(document, {
                    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'] },
                    resultTypes: ['violations'],
                  });
                  return r.violations.filter(v => v.impact === 'critical' || v.impact === 'serious')
                    .map(v => ({id: v.id, help: v.help, n: v.nodes.length}));
                }"""
            )
            self.assertEqual(graves, [])
        finally:
            page.close()
