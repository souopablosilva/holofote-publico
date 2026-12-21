"""Acessibilidade WCAG 2.2 AA com axe-core (offline, vendored)."""
import json
import threading
import unittest
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from testes.apoio import RAIZ, ler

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
@unittest.skipUnless(AXE.exists(), "axe.min.js ausente em testes/vendor/")
class AxeWcagAa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        pag = ler(RAIZ / "data" / "pag.json")
        campos = pag["fields"]
        linha = pag["rows"][0]
        cls.pag_id = linha[campos.index("id")]
        empresas = ler(RAIZ / "data" / "emp.json")
        cls.emp_id = next(e["id"] for e in empresas if e.get("blocos", {}).get("fornecedor"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _paginas(self):
        return [
            ("/", "home"),
            ("/home-b-mapa.html", "explorar"),
            ("/area.html?a=educacao", "area"),
            (f"/empresa.html?id={self.emp_id}", "empresa"),
            (f"/pagamento.html?id={self.pag_id}", "pagamento"),
            ("/atencao.html", "holofote"),
            ("/gastos/163153.html", "gasto"),
            ("/busca.html", "busca"),
            ("/tendencia.html", "tendencia"),
            ("/glossario.html", "glossario"),
        ]

    def _rodar_axe(self, page):
        page.add_script_tag(path=str(AXE))
        return page.evaluate(
            """async () => {
              const r = await axe.run(document, {
                runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] },
                resultTypes: ['violations'],
              });
              return r.violations.map(v => ({
                id: v.id,
                impact: v.impact,
                help: v.help,
                nodes: v.nodes.length,
              }));
            }"""
        )

    def test_paginas_principais_sem_violacao_aa(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        base = f"http://127.0.0.1:{self.port}"
        falhas = []
        try:
            for caminho, nome in self._paginas():
                page.goto(base + caminho, wait_until="networkidle")
                viol = self._rodar_axe(page)
                # Só serious/critical bloqueiam; moderate/minor ficam no relatório se houver.
                graves = [v for v in viol if v.get("impact") in ("critical", "serious")]
                if graves:
                    falhas.append(f"{nome}: {json.dumps(graves, ensure_ascii=False)}")
            self.assertEqual(falhas, [], "\n".join(falhas))
        finally:
            page.close()

    def test_mobile_holofote_e_area(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        base = f"http://127.0.0.1:{self.port}"
        falhas = []
        try:
            for caminho, nome in (("/atencao.html", "holofote"), ("/area.html?a=educacao", "area")):
                page.goto(base + caminho, wait_until="networkidle")
                graves = [v for v in self._rodar_axe(page) if v.get("impact") in ("critical", "serious")]
                if graves:
                    falhas.append(f"{nome}@360: {json.dumps(graves, ensure_ascii=False)}")
            self.assertEqual(falhas, [], "\n".join(falhas))
        finally:
            page.close()
