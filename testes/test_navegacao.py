"""Arquitetura de informação e navegação: origem na URL, estado do Explorar, menu e trilhas."""
import functools
import http.server
import re
import socketserver
import threading
import unittest
from urllib.parse import parse_qs, urlparse

from testes.apoio import RAIZ

PAGINAS_RAIZ = [
    "index.html",
    "home-a-historia.html",
    "home-b-mapa.html",
    "home-c-sua-parte.html",
    "area.html",
    "pagamento.html",
    "empresa.html",
    "busca.html",
    "atencao.html",
    "tendencia.html",
]


class _Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class _Servidor(socketserver.TCPServer):
    allow_reuse_address = True


def _nav_ids():
    lib = (RAIZ / "assets" / "lib.js").read_text(encoding="utf-8")
    m = re.search(r"export const NAV\s*=\s*\[(.*?)\];", lib, re.S)
    assert m, "NAV não encontrada em assets/lib.js"
    return set(re.findall(r"\['([a-z]+)'", m.group(1)))


class NavegacaoEstatica(unittest.TestCase):
    def test_todo_boot_literal_existe_em_nav(self):
        nav = _nav_ids()
        for nome in PAGINAS_RAIZ:
            texto = (RAIZ / nome).read_text(encoding="utf-8")
            for literal in re.findall(r"boot\(\s*['\x22]([^'\x22]+)['\x22]", texto):
                self.assertIn(
                    literal,
                    nav,
                    f"{nome} chama boot('{literal}'), que não existe em NAV ({sorted(nav)})",
                )

    def test_rotulos_unificados_nos_html(self):
        home = (RAIZ / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("Ver a história", home)
        self.assertIn("home-b-mapa.html?v=sankey", home)
        historia = (RAIZ / "home-a-historia.html").read_text(encoding="utf-8")
        self.assertIn("<title>Entenda em 1 minuto</title>", historia)
        self.assertNotIn("Ver o mapa completo do dinheiro", historia)


class NavegacaoE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise unittest.SkipTest("Playwright não instalado")
        handler = functools.partial(_Silencioso, directory=str(RAIZ))
        cls.httpd = _Servidor(("127.0.0.1", 0), handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "browser"):
            cls.browser.close()
        if hasattr(cls, "pw"):
            cls.pw.stop()
        if hasattr(cls, "httpd"):
            cls.httpd.shutdown()
            cls.httpd.server_close()

    def _ativos(self, page):
        return page.evaluate(
            """() => ({
              top: [...document.querySelectorAll('nav.topnav a[aria-current="page"]')].map(a => a.textContent.trim()),
              tab: [...document.querySelectorAll('nav.tabbar a[aria-current="page"]')].map(a => a.textContent.trim()),
            })"""
        )

    def _crumbs(self, page):
        return page.evaluate(
            """() => [...document.querySelectorAll('nav.crumbs a, nav.crumbs b')].map(el => ({
              tag: el.tagName.toLowerCase(),
              text: (el.textContent || '').trim(),
              href: el.getAttribute('href') || '',
            }))"""
        )

    def test_comparar_anos_ativo_desktop_e_mobile(self):
        for w, h in [(1280, 800), (360, 800)]:
            page = self.browser.new_page(viewport={"width": w, "height": h})
            erros = []
            page.on("pageerror", lambda e: erros.append(str(e)))
            try:
                page.goto(f"{self.base}/tendencia.html", wait_until="networkidle")
                ativos = self._ativos(page)
                self.assertEqual(ativos["top"], ["Comparar anos"])
                self.assertEqual(ativos["tab"], ["Comparar"])
                if w == 360:
                    # Confere que todos os 5 itens da barra inferior cabem sem estourar em 360 px
                    overflow_tab = page.evaluate(
                        """() => {
                          const nav = document.querySelector('nav.tabbar');
                          return nav.scrollWidth > nav.clientWidth;
                        }"""
                    )
                    self.assertFalse(overflow_tab, "Barra inferior mobile estourou em 360 px")
                self.assertEqual(erros, [])
            finally:
                page.close()

    def test_jornada_explorar_pagamento_e_voltar_preserva_estado(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        try:
            page.goto(f"{self.base}/home-b-mapa.html", wait_until="networkidle")
            page.locator("#list button[data-id]").first.wait_for(timeout=10000)

            # 1. Clica na primeira área
            area_btn = page.locator("#list button[data-id]").first
            area_slug = area_btn.get_attribute("data-id")
            area_btn.click()
            page.wait_for_timeout(150)

            q1 = parse_qs(urlparse(page.url).query)
            self.assertEqual(q1.get("a"), [area_slug])
            link_area = page.locator("#linkArea")
            self.assertTrue(link_area.is_visible())
            self.assertIn(f"area.html?a={area_slug}", link_area.get_attribute("href") or "")
            self.assertIn("de=explorar", link_area.get_attribute("href") or "")

            # 2. Clica no primeiro tipo de serviço
            tipo_btn = page.locator("#list button[data-id]").first
            tipo_id = tipo_btn.get_attribute("data-id")
            tipo_btn.click()
            page.wait_for_timeout(150)

            q2 = parse_qs(urlparse(page.url).query)
            self.assertEqual(q2.get("a"), [area_slug])
            self.assertEqual(q2.get("t"), [tipo_id])
            url_antes_pag = page.url

            # 3. Abre um favorecido no sheet e clica em um pagamento
            page.locator("#list button[data-id]").first.click()
            page.locator("#sheet.open #sheetBody a[href*='pagamento.html']").first.wait_for(timeout=10000)
            pag_link = page.locator("#sheetBody a[href*='pagamento.html']").first
            self.assertIn("de=explorar", pag_link.get_attribute("href") or "")
            page.locator("#sheetBody article.ficha").first.click()
            page.wait_for_load_state("networkidle")
            page.locator("#h1").wait_for(timeout=10000)

            # Menu continua Explorar (não Buscar) e trilha inclui Explorar
            ativos = self._ativos(page)
            self.assertEqual(ativos["top"], ["Explorar"])
            self.assertEqual(ativos["tab"], ["Explorar"])
            crumbs = self._crumbs(page)
            self.assertEqual([c["text"] for c in crumbs[:2]], ["Início", "Explorar"])

            # 4. Voltar do navegador devolve Explorar exatamente na mesma área e tipo
            page.go_back(wait_until="networkidle")
            page.locator("#list button[data-id]").first.wait_for(timeout=10000)
            self.assertEqual(page.url, url_antes_pag)
            self.assertEqual(page.locator("#listTitle").inner_text().strip(), "Quem recebeu")

            # 5. Segundo voltar devolve ao nível da área (popstate)
            page.go_back()
            page.wait_for_timeout(150)
            q_back = parse_qs(urlparse(page.url).query)
            self.assertEqual(q_back.get("a"), [area_slug])
            self.assertIsNone(q_back.get("t"))
            self.assertEqual(page.locator("#listTitle").inner_text().strip(), "Tipo de serviço")
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_jornada_buscar_para_empresa_e_pagamento(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        try:
            page.goto(f"{self.base}/busca.html", wait_until="networkidle")
            page.locator("a[href*='pagamento.html']").first.wait_for(timeout=10000)

            # Pagamento a partir da Busca
            pag_href = page.locator("a[href*='pagamento.html']").first.get_attribute("href")
            self.assertIn("de=buscar", pag_href or "")
            page.locator("a[href*='pagamento.html']").first.click()
            page.wait_for_load_state("networkidle")
            self.assertEqual(self._ativos(page)["top"], ["Buscar"])
            self.assertEqual([c["text"] for c in self._crumbs(page)[:2]], ["Início", "Buscar"])

            # Empresa a partir da Busca
            page.goto(f"{self.base}/busca.html", wait_until="networkidle")
            page.locator("a[href*='empresa.html']").first.wait_for(timeout=10000)
            emp_href = page.locator("a[href*='empresa.html']").first.get_attribute("href")
            self.assertIn("de=buscar", emp_href or "")
            page.locator("a[href*='empresa.html']").first.click()
            page.wait_for_load_state("networkidle")
            self.assertEqual(self._ativos(page)["top"], ["Buscar"])
            self.assertEqual([c["text"] for c in self._crumbs(page)[:2]], ["Início", "Buscar"])
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_jornada_holofote_gasto_para_pagamento_e_empresa(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            page.locator("a[href*='gastos/']").first.wait_for(timeout=10000)
            page.locator("a[href*='gastos/']").first.click()
            page.wait_for_load_state("networkidle")
            gasto_url = page.url

            # Pagamento vindo do gasto no holofote
            pag_link = page.locator("#quem a[href*='pagamento.html']").first
            self.assertIn("de=holofote", pag_link.get_attribute("href") or "")
            pag_link.click()
            page.wait_for_load_state("networkidle")
            self.assertEqual(self._ativos(page)["top"], ["No holofote"])
            self.assertEqual([c["text"] for c in self._crumbs(page)[:2]], ["Início", "No holofote"])

            # Empresa vinda do gasto no holofote
            page.goto(gasto_url, wait_until="networkidle")
            emp_link = page.locator("#quem a[href*='empresa.html']").first
            self.assertIn("de=holofote", emp_link.get_attribute("href") or "")
            emp_link.click()
            page.wait_for_load_state("networkidle")
            self.assertEqual(self._ativos(page)["top"], ["No holofote"])
            self.assertEqual([c["text"] for c in self._crumbs(page)[:2]], ["Início", "No holofote"])
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_acesso_direto_sem_de_tem_menu_neutro_e_trilha_neutra(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        try:
            page.goto(f"{self.base}/pagamento.html?id=170700", wait_until="networkidle")
            ativos = self._ativos(page)
            self.assertEqual(ativos["top"], [])
            self.assertEqual(ativos["tab"], [])
            crumbs = self._crumbs(page)
            self.assertEqual(len(crumbs), 2)
            self.assertEqual(crumbs[0]["text"], "Início")
            self.assertTrue(crumbs[1]["text"].startswith("Pagamento"))
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_trilhas_historia_calculadora_e_cartoes_home(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        try:
            page.goto(f"{self.base}/home-a-historia.html", wait_until="networkidle")
            crumbs_h = self._crumbs(page)
            self.assertEqual([c["text"] for c in crumbs_h], ["Início", "Entenda em 1 minuto"])

            page.goto(f"{self.base}/home-c-sua-parte.html", wait_until="networkidle")
            crumbs_c = self._crumbs(page)
            self.assertEqual([c["text"] for c in crumbs_c], ["Início", "Calculadora"])
            self.assertTrue(page.locator(".acoes a[href*='home-b-mapa.html']").is_visible())

            # Cartão "Empresas, salários e previdência" abre Explorar em v=sankey
            page.goto(f"{self.base}/index.html", wait_until="networkidle")
            page.locator("#card-blocos").click()
            page.wait_for_load_state("networkidle")
            self.assertEqual(parse_qs(urlparse(page.url).query).get("v"), ["sankey"])
            self.assertEqual(
                page.locator(".seg button[data-v='sankey']").get_attribute("aria-pressed"),
                "true",
            )
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_zero_overflow_horizontal_nas_telas_alteradas(self):
        rotas = [
            "/index.html",
            "/home-a-historia.html",
            "/home-b-mapa.html?a=educacao",
            "/home-c-sua-parte.html",
            "/tendencia.html",
            "/pagamento.html?id=170700&de=explorar",
            "/empresa.html?id=54531556000133&de=buscar",
            "/area.html?a=educacao&de=explorar",
        ]
        for w, h in [(360, 800), (768, 1024), (1280, 800)]:
            page = self.browser.new_page(viewport={"width": w, "height": h})
            try:
                for rota in rotas:
                    with self.subTest(rota=rota, largura=w):
                        page.goto(f"{self.base}{rota}", wait_until="networkidle")
                        page.wait_for_timeout(150)
                        estouro = page.evaluate(
                            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
                        )
                        self.assertLessEqual(
                            estouro,
                            1,
                            f"Overflow horizontal de {estouro}px em {rota} ({w}x{h})",
                        )
            finally:
                page.close()


if __name__ == "__main__":
    unittest.main()
