"""Testes do glossário, popovers contextuais e títulos mais claros."""
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from testes.apoio import RAIZ, ler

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
class GlossarioEPopovers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.port}"

        pag = ler(RAIZ / "data" / "pag.json")
        campos = pag["fields"]
        idx_id = campos.index("id")
        idx_bucket = campos.index("bucket")
        idx_fam = campos.index("fam")
        # Pega um pagamento de fornecedor (que tem modalidade e bloco de justificativa/PNCP)
        linha = next(
            (r for r in pag["rows"] if r[idx_bucket] == "fornecedor" and r[idx_fam] != "nao_se_aplica"),
            pag["rows"][0],
        )
        cls.pag_id = linha[idx_id]

        empresas = ler(RAIZ / "data" / "emp.json")
        cls.emp_id = next(e["id"] for e in empresas if e.get("blocos", {}).get("fornecedor"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_glossario_carrega_trilha_rodape_e_larguras(self):
        for largura in (360, 768, 1280):
            page = self.browser.new_page(viewport={"width": largura, "height": 800})
            erros = []
            page.on("pageerror", lambda e: erros.append(str(e)))
            page.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            try:
                page.goto(f"{self.base}/glossario.html", wait_until="networkidle")
                self.assertEqual(erros, [], f"Erros em {largura}px: {erros}")
                crumbs_txt = page.locator(".crumbs").text_content() or ""
                self.assertIn("Início", crumbs_txt)
                self.assertIn("Glossário", crumbs_txt)
                if largura >= 768:
                    self.assertIn("Glossário", page.locator(".crumbs").inner_text())
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                self.assertFalse(overflow, f"Overflow horizontal em glossario.html @ {largura}px")
                # Rodapé tem link Glossário e menu principal continua com 5 itens
                self.assertEqual(page.locator(".topnav a").count(), 5)
                self.assertGreaterEqual(page.locator("footer a[href*='glossario.html']").count(), 1)
                # Todos os 15 termos carregados
                self.assertGreaterEqual(page.locator(".gloss-card").count(), 15)
            finally:
                page.close()

    def test_glossario_filtros_e_estado_vazio(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        try:
            page.goto(f"{self.base}/glossario.html", wait_until="networkidle")
            total = page.locator(".gloss-card").count()
            self.assertGreaterEqual(total, 15)

            # Filtro por grupo
            page.locator("#chipsGloss button[data-grupo='fontes']").click()
            self.assertEqual(page.locator(".gloss-card").count(), 7)  # 4 originais + Fundeb, CIP e royalties

            # Volta para Todos e busca por PNCP
            page.locator("#chipsGloss button[data-grupo='todos']").click()
            page.fill("#qGloss", "PNCP")
            visiveis = page.locator(".gloss-card").count()
            self.assertGreaterEqual(visiveis, 1)
            self.assertLess(visiveis, total)
            self.assertTrue(page.locator("#pncp").is_visible())

            # Estado vazio
            page.fill("#qGloss", "termoinexistentexyz123")
            self.assertEqual(page.locator(".gloss-card").count(), 0)
            self.assertTrue(page.locator("#vazioGloss").is_visible())

            # Limpar filtro restaura tudo
            page.locator("#limparGloss").click()
            self.assertEqual(page.locator(".gloss-card").count(), total)
            self.assertFalse(page.locator("#vazioGloss").is_visible())
        finally:
            page.close()

    def test_glossario_ancora_destaca_termo(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        try:
            page.goto(f"{self.base}/glossario.html#pncp", wait_until="networkidle")
            alvo = page.locator("#pncp")
            self.assertTrue(alvo.is_visible())
            classes = alvo.get_attribute("class") or ""
            self.assertIn("gloss-alvo", classes)
        finally:
            page.close()

    def test_popover_empresa_desktop_e_mobile(self):
        for largura in (1280, 360):
            page = self.browser.new_page(viewport={"width": largura, "height": 800})
            erros = []
            page.on("pageerror", lambda e: erros.append(str(e)))
            try:
                page.goto(f"{self.base}/empresa.html?id={self.emp_id}", wait_until="networkidle")
                self.assertEqual(erros, [])
                # Título mais claro (camada 3)
                self.assertIn("Contratos no portal nacional (PNCP)", page.locator("#procCard h3").inner_text())

                btn = page.locator("#procCard button.gloss-term[data-gloss='pncp']").first
                btn.scroll_into_view_if_needed()
                btn.click()

                pop = page.locator("#glossPop")
                self.assertTrue(pop.is_visible())
                self.assertEqual(btn.get_attribute("aria-expanded"), "true")

                # Link para o glossário
                link = pop.locator("a.gloss-pop-link")
                self.assertIn("glossario.html", link.get_attribute("href") or "")
                self.assertIn("#pncp", link.get_attribute("href") or "")

                # Dentro dos limites da viewport
                box = pop.bounding_box()
                self.assertIsNotNone(box)
                self.assertGreaterEqual(box["x"], 8, f"Popover vazou à esquerda em {largura}px: {box}")
                self.assertLessEqual(box["x"] + box["width"], largura - 8, f"Popover vazou à direita em {largura}px: {box}")
                self.assertGreaterEqual(box["y"], 8)
                self.assertLessEqual(box["y"] + box["height"], 800 - 8)

                # Fecha com Escape
                page.keyboard.press("Escape")
                self.assertFalse(pop.is_visible())
                self.assertEqual(btn.get_attribute("aria-expanded"), "false")

                # Abre novamente e fecha clicando fora
                btn.click()
                self.assertTrue(pop.is_visible())
                page.mouse.click(5, 5)
                self.assertFalse(pop.is_visible())
            finally:
                page.close()

    def test_popover_pagamento_e_rodape(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        try:
            page.goto(f"{self.base}/pagamento.html?id={self.pag_id}", wait_until="networkidle")
            self.assertEqual(erros, [])
            self.assertGreaterEqual(page.locator("footer a[href*='glossario.html']").count(), 1)
            btn = page.locator("button.gloss-term").first
            self.assertGreaterEqual(page.locator("button.gloss-term").count(), 1)
            btn.scroll_into_view_if_needed()
            btn.click()
            pop = page.locator("#glossPop")
            self.assertTrue(pop.is_visible())
            box = pop.bounding_box()
            self.assertIsNotNone(box)
            self.assertGreaterEqual(box["x"], 8)
            self.assertLessEqual(box["x"] + box["width"], 360 - 8)
            page.keyboard.press("Escape")
            self.assertFalse(pop.is_visible())
        finally:
            page.close()
