"""E2E Playwright: zero scroll horizontal em 360 nas rotas do serviço (se estiver no ar)."""
from __future__ import annotations

import os
import unittest
import urllib.error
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

    def test_scroll_360_telas_autenticadas(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{BASE}/entrar", wait_until="networkidle")
            page.fill('input[name="email"]', EMAIL)
            page.fill('input[name="senha"]', SENHA)
            page.click('button[type="submit"]')
            page.wait_for_url("**/fila**", timeout=10000)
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
                # anti-bias: sem score/holofote na UI de gasto
                if rota == "/gasto":
                    html = page.content().lower()
                    self.assertNotIn("iforest", html)
                    self.assertNotIn("score do modelo", html)
        finally:
            page.close()


if __name__ == "__main__":
    unittest.main()
