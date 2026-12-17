"""História "De cada R$ 100": cards dos passos com largura legível e sem rolagem lateral."""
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


MEDIR = """() => ({
  passos: [...document.querySelectorAll('.step')].map(s => {
    const c = s.querySelector('.card');
    return {
      passo: Math.round(s.getBoundingClientRect().width),
      card: c ? Math.round(c.getBoundingClientRect().width) : 0,
    };
  }),
  scroll: document.documentElement.scrollWidth,
  janela: window.innerWidth,
})"""


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class HomeHistoria(unittest.TestCase):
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

    def _abrir(self, largura):
        page = self.browser.new_page(viewport={"width": largura, "height": 900})
        page.goto(f"http://127.0.0.1:{self.port}/home-a-historia.html")
        page.wait_for_selector(".step .card")
        dados = page.evaluate(MEDIR)
        page.close()
        return dados

    def _checar_largura(self, largura):
        dados = self._abrir(largura)
        self.assertGreaterEqual(len(dados["passos"]), 6)
        for i, p in enumerate(dados["passos"], 1):
            # Esmagado, o card media só o padding (34 px). Legível: ocupa a coluna,
            # limitado pelo max-width de 460 px do desenho.
            esperado = min(p["passo"], 460)
            self.assertGreaterEqual(
                p["card"], esperado - 1,
                f"passo {i} em {largura}px: card com {p['card']}px, coluna com {p['passo']}px",
            )
        return dados

    def test_cards_legiveis_em_1280(self):
        self._checar_largura(1280)

    def test_cards_legiveis_e_sem_rolagem_lateral_em_360(self):
        dados = self._checar_largura(360)
        self.assertLessEqual(dados["scroll"], dados["janela"], "rolagem horizontal em 360px")
