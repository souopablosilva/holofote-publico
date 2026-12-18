"""Estados de erro em pagamento.html e area.html quando o registro não existe.

Confere que:
- pagamento.html com id inexistente, id inválido ou id de outro ano mostra
  estado de erro claro sem pageerror e com caminho de volta.
- area.html com slug inexistente mostra estado de erro claro sem pageerror
  e com caminho de volta preservando o ano visto.
"""
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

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
class EstadosErro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.porta = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.porta}"

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _checar_erro(self, caminho, trecho_esperado, largura=1280, ano_esperado=None):
        page = self.browser.new_page(viewport={"width": largura, "height": 900})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        page.goto(f"{self.base}/{caminho}", wait_until="networkidle")
        erro_box = page.locator("#erro")
        erro_box.wait_for(state="visible", timeout=15000)
        texto = erro_box.inner_text()
        self.assertIn(trecho_esperado, texto)
        self.assertFalse(page.locator("#conteudo").is_visible())
        self.assertEqual(erros, [], f"Erros JS em {caminho}: {erros}")
        overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        self.assertLessEqual(overflow, 1, f"Rolagem horizontal em {caminho} ({largura}px): {overflow}px")
        links = erro_box.locator("a[href]")
        self.assertGreaterEqual(links.count(), 2, "Estado de erro deve oferecer caminhos de volta")
        if ano_esperado:
            href = links.first.get_attribute("href")
            qs = parse_qs(urlparse(href).query)
            self.assertEqual(qs.get("ano"), [ano_esperado], f"Link de volta não preservou ano: {href}")
        page.close()

    def test_pagamento_inexistente_1280_e_360(self):
        for w in (1280, 360):
            with self.subTest(w=w):
                self._checar_erro("pagamento.html?id=999999999", "Não encontrei este pagamento.", w)

    def test_pagamento_id_invalido(self):
        self._checar_erro("pagamento.html?id=abc", "Não encontrei este pagamento.")

    def test_pagamento_de_outro_ano(self):
        self._checar_erro(
            "pagamento.html?id=171996&ano=2021",
            "Não encontrei este pagamento em 2021.",
            ano_esperado="2021",
        )

    def test_area_inexistente_1280_e_360(self):
        for w in (1280, 360):
            with self.subTest(w=w):
                self._checar_erro("area.html?a=area-que-nao-existe", "Não encontrei esta área.", w)

    def test_area_inexistente_preserva_ano(self):
        self._checar_erro(
            "area.html?a=area-que-nao-existe&ano=2021",
            "Não encontrei esta área.",
            ano_esperado="2021",
        )


if __name__ == "__main__":
    unittest.main()
