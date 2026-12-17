"""Mockups de rotulagem: sem scroll horizontal em 360px."""
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from testes.apoio import RAIZ

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TELAS = (
    "entrar.html",
    "fila.html",
    "fila-0.html",
    "gasto.html",
    "gasto-desfazer.html",
    "convidar.html",
    "progresso.html",
    "progresso-vazio.html",
    "vazio.html",
    "erro.html",
)


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class RotulagemMockups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.port}/mockups/rotulagem"

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_sem_scroll_horizontal_em_360(self):
        pasta = RAIZ / "mockups" / "rotulagem"
        for nome in TELAS:
            self.assertTrue((pasta / nome).is_file(), f"falta {nome}")
            page = self.browser.new_page(viewport={"width": 360, "height": 800})
            try:
                page.goto(f"{self.base}/{nome}", wait_until="networkidle")
                med = page.evaluate(
                    """() => ({
                      client: document.documentElement.clientWidth,
                      scroll: document.documentElement.scrollWidth,
                      bodyScroll: document.body.scrollWidth,
                      inner: window.innerWidth,
                    })"""
                )
                self.assertEqual(med["inner"], 360, f"{nome}: viewport != 360 ({med})")
                self.assertLessEqual(
                    med["scroll"],
                    med["client"],
                    f"{nome}: scrollWidth {med['scroll']} > clientWidth {med['client']} ({med})",
                )
                self.assertLessEqual(
                    med["bodyScroll"],
                    med["client"] + 1,
                    f"{nome}: body.scrollWidth {med['bodyScroll']} > clientWidth {med['client']}",
                )
            finally:
                page.close()


if __name__ == "__main__":
    unittest.main()
