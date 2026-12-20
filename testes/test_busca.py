"""Busca do portal: folha, sinônimos, filtro de tipo, vazio e ano."""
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
class BuscaPortal(unittest.TestCase):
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

    def _abrir(self, caminho, largura=1280, altura=800):
        page = self.browser.new_page(viewport={"width": largura, "height": altura})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        page.goto(self.base + caminho, wait_until="networkidle")
        page.locator("#q").wait_for(timeout=15000)
        page.locator("#res .card, #res .vazio-busca").first.wait_for(timeout=15000)
        return page, erros

    def _texto(self, page):
        return page.locator("#res").inner_text()

    def test_folha_salarial_retorna_resultado(self):
        page, erros = self._abrir("/busca.html?q=Folha%20Salarial")
        try:
            txt = self._texto(page)
            self.assertNotIn("Nada encontrado", txt)
            self.assertIn("pagamentos", txt.lower())
            self.assertIn("de cada R$ 100", txt)
            self.assertIn("Folha e pessoal", page.locator("#tipos").inner_text())
            self.assertTrue(
                "Salários dos servidores" in txt or "Folha e pessoal" in txt,
                txt[:400],
            )
            self.assertNotIn("só em pagamentos a empresas", txt)
            self.assertNotIn("FOLHA DUPLA", txt.upper())
            self.assertNotIn("PAPEL HIGI", txt.upper())
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_salarios_e_salario(self):
        for termo in ("Salários", "salário"):
            page, erros = self._abrir("/busca.html?q=" + termo)
            try:
                txt = self._texto(page)
                self.assertNotIn("Nada encontrado", txt, termo)
                self.assertRegex(txt, r"\d")
                self.assertEqual(erros, [])
            finally:
                page.close()

    def test_palavras_fora_de_ordem(self):
        page, erros = self._abrir("/busca.html?q=pessoal%20folha")
        try:
            txt = self._texto(page)
            self.assertNotIn("Nada encontrado", txt)
            self.assertIn("pagamentos", txt.lower())
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_filtro_tipo(self):
        page, erros = self._abrir("/busca.html?q=Folha%20Salarial")
        try:
            page.locator('#tipos .chip[data-tipo="folha"]').click()
            page.wait_for_timeout(200)
            self.assertIn("tipo=folha", page.url)
            txt_folha = self._texto(page)
            self.assertNotIn("Nada encontrado", txt_folha)
            self.assertNotIn("Ver empresa", txt_folha)

            page.locator('#tipos .chip[data-tipo="empresas"]').click()
            page.wait_for_timeout(200)
            self.assertIn("tipo=empresas", page.url)
            txt_emp = self._texto(page)
            # Folha salarial no vocabulário oficial quase não cai em empresa.
            if "Nada encontrado" not in txt_emp:
                self.assertNotIn("Salários dos servidores", txt_emp)

            page.locator('#tipos .chip[data-tipo="todos"]').click()
            page.wait_for_timeout(200)
            self.assertNotIn("tipo=", page.url)
            self.assertNotIn("Nada encontrado", self._texto(page))
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_busca_sem_resultado(self):
        page, erros = self._abrir("/busca.html?q=xyzzyqqqnaoexiste")
        try:
            txt = self._texto(page)
            self.assertIn("Nada encontrado", txt)
            self.assertIn("xyzzyqqqnaoexiste", txt)
            self.assertEqual(page.locator("#res .lista-cards").count(), 0)
            self.assertEqual(page.locator("#meses").count(), 0)
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_mantem_ano_na_url(self):
        page, erros = self._abrir("/busca.html?q=Salários&ano=2025")
        try:
            qs = parse_qs(urlparse(page.url).query)
            self.assertEqual(qs.get("ano"), ["2025"])
            self.assertEqual(qs.get("q"), ["Salários"])
            self.assertNotIn("Nada encontrado", self._texto(page))
            page.locator('#tipos .chip[data-tipo="folha"]').click()
            page.wait_for_timeout(200)
            qs = parse_qs(urlparse(page.url).query)
            self.assertEqual(qs.get("ano"), ["2025"], page.url)
            self.assertEqual(qs.get("tipo"), ["folha"])
            hrefs = page.locator("#res a[href]").evaluate_all("els => els.map(e => e.getAttribute('href'))")
            internos = [h for h in hrefs if h and ".html" in h]
            for h in internos:
                self.assertIn("ano=2025", h, h)
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_pergunta_pronta_e_q_na_url(self):
        page, erros = self._abrir("/busca.html?p=1")
        try:
            self.assertIn("Remédios", self._texto(page))
            self.assertNotIn("Nada encontrado", self._texto(page))
            page.fill("#q", "merenda")
            page.wait_for_timeout(400)
            self.assertIn("q=merenda", page.url)
            self.assertNotIn("Nada encontrado", self._texto(page))
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_aproximacao_asfato_mostra_aviso(self):
        page, erros = self._abrir("/busca.html?q=asfato")
        try:
            txt = self._texto(page)
            self.assertNotIn("Nada encontrado", txt)
            self.assertIn("pagamentos", txt.lower())
            aviso = page.locator("#avisoBusca")
            self.assertEqual(aviso.count(), 1)
            aviso_txt = aviso.inner_text().lower()
            self.assertIn("aproximação", aviso_txt)
            self.assertIn("asfalto", aviso_txt)
            self.assertIn("asfato", aviso_txt)
            self.assertIn("q=asfato", page.url)
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_termo_generico_posto_de_saude(self):
        page, erros = self._abrir("/busca.html?q=posto%20de%20saude")
        try:
            txt = self._texto(page)
            self.assertNotIn("Nada encontrado", txt)
            self.assertIn("pagamentos", txt.lower())
            aviso = page.locator("#avisoBusca")
            self.assertEqual(aviso.count(), 1)
            self.assertIn("posto de saude", aviso.inner_text().lower())
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_sinonimo_remedio_mostra_aviso(self):
        page, erros = self._abrir("/busca.html?q=remedio")
        try:
            txt = self._texto(page)
            self.assertNotIn("Nada encontrado", txt)
            aviso = page.locator("#avisoBusca").inner_text().lower()
            self.assertIn("remedio", aviso)
            self.assertIn("orçamento", aviso)
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_folha_de_papel_nao_vira_salario(self):
        page, erros = self._abrir("/busca.html?q=folha%20de%20papel")
        try:
            txt = self._texto(page)
            self.assertNotIn("Salários dos servidores", txt)
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_url_tipo_e_ano_com_aproximacao(self):
        page, erros = self._abrir("/busca.html?q=asfato&ano=2025&tipo=empresas")
        try:
            qs = parse_qs(urlparse(page.url).query)
            self.assertEqual(qs.get("q"), ["asfato"])
            self.assertEqual(qs.get("ano"), ["2025"])
            self.assertEqual(qs.get("tipo"), ["empresas"])
            self.assertNotIn("Nada encontrado", self._texto(page))
            self.assertEqual(erros, [])
        finally:
            page.close()
