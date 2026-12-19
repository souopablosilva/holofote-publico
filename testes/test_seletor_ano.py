"""Seletor de ano: ir e voltar entre anos, inclusive de volta ao exercício atual.

Regressão: depois de abrir um ano anterior (ex.: 2021), clicar no ano atual
(2026, cujo link não leva ?ano=) mantinha a página presa no ano anterior,
porque o ouvinte global que preserva o ano nos links recolocava ?ano=2021.
"""
import json
import re
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from testes.apoio import RAIZ

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

SEQUENCIA = ["2021", "2026", "2025", "2021", "2026"]


class SeletorAnoFonte(unittest.TestCase):
    def test_sem_ouvinte_global_de_clique_que_reescreve_ano(self):
        js = (RAIZ / "assets" / "lib.js").read_text(encoding="utf-8")
        self.assertNotIn("document.addEventListener('click'", js)

    def test_segmento_do_exercicio_atual_nao_leva_ano(self):
        js = (RAIZ / "assets" / "estado-url.js").read_text(encoding="utf-8")
        lib = (RAIZ / "assets" / "lib.js").read_text(encoding="utf-8")
        self.assertIn("if (!alvo || alvo === atual) url.searchParams.delete('ano');", js)
        self.assertIn("hrefDoAno(ano, exercicioAtual, location.href, { clearMes: true })", lib)


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class SeletorAnoE2E(unittest.TestCase):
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
        m = json.loads((RAIZ / "data" / "municipio.json").read_text(encoding="utf-8"))
        cls.atual = str(m["exercicio"])
        ids21 = {e["id"] for e in json.loads((RAIZ / "data" / "anos" / "2021" / "emp.json").read_text(encoding="utf-8"))}
        emp = next(e["id"] for e in json.loads((RAIZ / "data" / "emp.json").read_text(encoding="utf-8")) if e["id"] in ids21)
        cls.paginas = [
            ("home", "index.html"),
            ("holofote", "atencao.html"),
            ("area", "area.html?a=educacao"),
            ("empresa", f"empresa.html?id={emp}"),
            ("buscar", "busca.html"),
            ("explorar", "home-b-mapa.html"),
        ]

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _abrir(self, page, caminho):
        page.goto(f"{self.base}/{caminho}", wait_until="networkidle")
        page.locator("#anosSegs .ano-seg").first.wait_for(timeout=15000)

    def _ativo(self, page):
        return page.locator("#anosSegs .ano-seg[aria-current='true']").all_inner_texts()

    def _ano_url(self, page):
        return parse_qs(urlparse(page.url).query).get("ano", [self.atual])[0]

    def _conteudo(self, page):
        return page.locator("main").inner_text()

    def _ir(self, page, ano):
        antes = page.url
        page.locator(f"#anosSegs .ano-seg[data-ano='{ano}']").click()
        if ano != self._ano_url_de(antes):
            try:
                page.wait_for_url(lambda u: u != antes, timeout=10000)
            except Exception:
                pass  # a asserção seguinte mostra o ano em que a página ficou presa
        page.wait_for_load_state("networkidle")
        page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=15000)

    def _ano_url_de(self, url):
        return parse_qs(urlparse(url).query).get("ano", [self.atual])[0]

    def _sequencia(self, caminho, largura):
        page = self.browser.new_page(viewport={"width": largura, "height": 900})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        self._abrir(page, caminho)
        self.assertEqual(self._ativo(page), [self.atual])
        conteudo = {self.atual: self._conteudo(page)}
        caminho_inicial = urlparse(page.url).path
        for ano in SEQUENCIA:
            self._ir(page, ano)
            self.assertEqual(self._ativo(page), [ano], f"ano ativo depois de clicar em {ano}: {page.url}")
            self.assertEqual(self._ano_url(page), ano, f"URL depois de clicar em {ano}: {page.url}")
            self.assertEqual(urlparse(page.url).path, caminho_inicial)
            texto = self._conteudo(page)
            if ano in conteudo:
                self.assertEqual(texto, conteudo[ano], f"conteúdo de {ano} mudou")
            else:
                for outro, t in conteudo.items():
                    self.assertNotEqual(texto, t, f"conteúdo de {ano} igual ao de {outro}")
                conteudo[ano] = texto
        self.assertEqual(erros, [])
        page.close()

    def test_ida_e_volta_1280(self):
        for nome, caminho in self.paginas:
            with self.subTest(pagina=nome):
                self._sequencia(caminho, 1280)

    def test_ida_e_volta_360(self):
        for nome, caminho in self.paginas:
            with self.subTest(pagina=nome):
                self._sequencia(caminho, 360)

    def test_teclado_volta_ao_ano_atual(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        self._abrir(page, "index.html?ano=2021")
        seg = page.locator(f"#anosSegs .ano-seg[data-ano='{self.atual}']")
        seg.focus()
        seg.press("Enter")
        page.wait_for_load_state("networkidle")
        page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=15000)
        self.assertEqual(self._ativo(page), [self.atual])
        self.assertEqual(self._ano_url(page), self.atual)
        page.close()

    def test_ano_continua_preservado_nos_outros_links(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        self._abrir(page, "index.html?ano=2021")
        page.locator(".topnav a[href^='atencao.html']").click()
        page.wait_for_url("**/atencao.html?**", timeout=10000)
        page.wait_for_load_state("networkidle")
        page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=15000)
        self.assertEqual(self._ano_url(page), "2021")
        self.assertEqual(self._ativo(page), ["2021"])
        page.close()
