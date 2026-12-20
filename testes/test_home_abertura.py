"""Abertura da home: texto claro, sem referência de posição, plural correto."""
import json
import re
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from testes.apoio import RAIZ

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

DIRECIONAIS = re.compile(r"\b(abaixo|acima|ao lado|à direita|à esquerda|embaixo|em cima)\b", re.I)


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


def _palavras_por_frase(texto):
    frases = [f for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if f]
    return frases, [len(f.split()) for f in frases]


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class HomeAbertura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _abrir(self, largura, query="", novos=None):
        page = self.browser.new_page(viewport={"width": largura, "height": 900})
        self.addCleanup(page.close)
        if novos is not None:
            corpo = json.dumps({"atualizado_em": "2026-12-15", "rotulo": "15/12/2026", "ids": [f"x-{i}" for i in range(novos)]})
            page.route("**/data/novos.json", lambda rota: rota.fulfill(status=200, content_type="application/json", body=corpo))
        page.goto(f"http://127.0.0.1:{self.port}/index.html{query}", wait_until="networkidle")
        page.locator("#novosLinha").filter(has_text="Atualizado em").or_(page.locator("#novosLinha").filter(has_text="Ano encerrado")).wait_for(timeout=10000)
        return page

    def test_lead_sem_direcao_e_com_frases_curtas(self):
        for largura in (360, 768, 1280):
            with self.subTest(largura=largura):
                page = self._abrir(largura)
                lead = page.locator("#lead").inner_text()
                self.assertIsNone(DIRECIONAIS.search(lead), lead)
                frases, tamanhos = _palavras_por_frase(lead)
                self.assertEqual(len(frases), 2, lead)
                self.assertLessEqual(max(tamanhos), 20, lead)
                self.assertTrue(lead.startswith("De cada R$ 100 gastos, R$ "), lead)
                self.assertIn("Escolha uma área no quadro de R$ 100", lead)

    def test_waffle_sem_direcao_no_texto_alternativo(self):
        page = self._abrir(1280)
        rotulo = page.locator("#waffle").get_attribute("aria-label")
        self.assertIsNone(DIRECIONAIS.search(rotulo), rotulo)
        self.assertIn("A legenda traz os mesmos números.", rotulo)

    def test_home_nao_repete_periodo_em_nota_parcial(self):
        page = self._abrir(1280)
        self.assertEqual(page.locator("#notaParcial").count(), 0)
        self.assertIn("2/1 a 10/12/2026", page.locator("#ey").text_content())

    def test_novos_zero(self):
        linha = self._abrir(1280, novos=0).locator("#novosLinha")
        self.assertEqual(linha.inner_text().strip(), "Atualizado em 15/12/2026\nNenhum gasto novo no holofote esta semana.")
        self.assertEqual(linha.locator("a").count(), 0)

    def test_novos_um(self):
        linha = self._abrir(1280, novos=1).locator("#novosLinha")
        self.assertEqual(linha.inner_text().strip(), "Atualizado em 15/12/2026\n1 gasto novo no holofote esta semana")
        self.assertEqual(linha.locator("a.go").get_attribute("href"), "atencao.html")

    def test_novos_varios(self):
        linha = self._abrir(1280, novos=11).locator("#novosLinha")
        self.assertEqual(linha.inner_text().strip(), "Atualizado em 15/12/2026\n11 gastos novos no holofote esta semana")
        self.assertEqual(linha.locator("a.go").get_attribute("href"), "atencao.html")
        self.assertFalse(linha.inner_text().strip().endswith("."))
        self.assertNotIn("Novos desta semana", linha.inner_text())

    def test_ano_encerrado(self):
        linha = self._abrir(1280, query="?ano=2025").locator("#novosLinha")
        self.assertEqual(linha.inner_text().strip(), "Ano encerrado. Os gastos no holofote usam o histórico completo de 2025.")
        self.assertEqual(linha.locator("a").count(), 0)
        self.assertNotIn("lista de atenção", linha.inner_text())


if __name__ == "__main__":
    unittest.main()
