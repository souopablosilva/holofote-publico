"""E2E Playwright: nav em 360 + zero scroll horizontal (se o serviço estiver no ar)."""
from __future__ import annotations

import os
import unittest
import urllib.request

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

BASE = os.environ.get("ROTULAGEM_E2E_URL", "http://127.0.0.1:8090")
EMAIL = os.environ.get("ROTULAGEM_E2E_EMAIL", "admin@paulinia.local")
SENHA = os.environ.get("ROTULAGEM_E2E_SENHA", "AdminTeste!2026")

ROTAS_POS_LOGIN = (
    "/fila",
    "/gasto",
    "/admin/progresso",
    "/admin/convidar",
)


def _vivo() -> bool:
    try:
        with urllib.request.urlopen(f"{BASE}/saude", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


@unittest.skipUnless(sync_playwright, "playwright não instalado")
@unittest.skipUnless(_vivo(), "serviço de rotulagem não está em 8090")
class RotulagemE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()

    def _login(self, page):
        page.goto(f"{BASE}/entrar", wait_until="networkidle")
        page.fill('input[name="email"]', EMAIL)
        page.fill('input[name="senha"]', SENHA)
        page.click('button[type="submit"]')
        page.wait_for_url("**/fila**", timeout=10000)

    def test_scroll_360_e_navegacao_visivel(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            self._login(page)
            for rota in ROTAS_POS_LOGIN:
                page.goto(f"{BASE}{rota}", wait_until="networkidle")
                med = page.evaluate(
                    """() => ({
                      client: document.documentElement.clientWidth,
                      scroll: document.documentElement.scrollWidth,
                      inner: window.innerWidth,
                    })"""
                )
                self.assertEqual(med["inner"], 360, rota)
                self.assertLessEqual(med["scroll"], med["client"], f"{rota}: {med}")

                nav = page.locator("nav.topnav")
                self.assertTrue(nav.is_visible(), f"{rota}: topnav invisível")
                for texto in ("Fila", "Progresso", "Equipe", "Sair"):
                    link = nav.get_by_text(texto, exact=True)
                    self.assertTrue(link.is_visible(), f"{rota}: falta {texto} visível")
                    box = link.bounding_box()
                    self.assertIsNotNone(box, f"{rota}: {texto} sem box")
                    self.assertGreater(box["width"], 0)
                    self.assertLessEqual(box["x"] + box["width"], 360 + 1, f"{rota}: {texto} fora da tela")

                if rota == "/gasto":
                    html = page.content().lower()
                    self.assertNotIn("iforest", html)
                    self.assertNotIn("score do modelo", html)
        finally:
            page.close()

    def test_progresso_plural_e_grid_1280(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            self._login(page)
            page.goto(f"{BASE}/admin/progresso", wait_until="networkidle")
            html = page.content()
            self.assertNotIn("1 feitos", html)
            # se houver exatamente 1 feito, deve aparecer "1 feito"
            if ">1<" in html or " 1 feito" in html or ">1 feito" in html:
                self.assertIn("1 feito", html)

            # 3 KPIs na mesma linha (tops alinhados)
            tops = page.evaluate(
                """() => [...document.querySelectorAll('.kpis .kpi')].map(el => {
                  const r = el.getBoundingClientRect();
                  return {top: Math.round(r.top), left: Math.round(r.left), w: Math.round(r.width)};
                })"""
            )
            self.assertEqual(len(tops), 3)
            self.assertEqual(tops[0]["top"], tops[1]["top"])
            self.assertEqual(tops[1]["top"], tops[2]["top"])
            self.assertLess(tops[0]["left"], tops[1]["left"])
            self.assertLess(tops[1]["left"], tops[2]["left"])

            # "Você é admin" no mesmo eixo vertical que os links
            al = page.evaluate(
                """() => {
                  const nav = document.querySelector('.topnav');
                  const a = nav.querySelector('a');
                  const v = nav.querySelector('.voce');
                  const s = nav.querySelector('.link-sair');
                  const ra = a.getBoundingClientRect(), rv = v.getBoundingClientRect(), rs = s.getBoundingClientRect();
                  const mid = el => el.top + el.height / 2;
                  return {
                    a: mid(ra), v: mid(rv), s: mid(rs),
                  };
                }"""
            )
            self.assertLess(abs(al["a"] - al["v"]), 3, al)
            self.assertLess(abs(al["a"] - al["s"]), 3, al)
        finally:
            page.close()


if __name__ == "__main__":
    unittest.main()
