"""Links internos e preservação/troca explícita de ano.

Verifica a partir de anos anteriores (incluindo 2021, 2023 e 2024):
- Links de navegação interna preservam o ano visto (?ano=XXXX) e respondem 200.
- Páginas em gastos/ (com <base href="/">), pagamento.html e empresa.html:
  cliques reais no cabeçalho, na barra inferior (360 px) e nos breadcrumbs
  chegam ao destino com HTTP 200 e mantêm o ano esperado.
- Página de gasto de ano anterior aberta sem ?ano= na URL (ex.: gastos/127053.html)
  preserva o ano do próprio gasto (2024) no menu e nos breadcrumbs.
- Links que prometem trocar de ano (segmentos do seletor e "Ver 2026" no estado
  vazio de empresa.html?id=43375023000193&ano=2021) levam ao ano prometido.
"""
import json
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


def _ano_de(url, atual):
    return parse_qs(urlparse(url).query).get("ano", [atual])[0]


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class AnoLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.porta = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.porta}"
        m = json.loads((RAIZ / "data" / "municipio.json").read_text(encoding="utf-8"))
        cls.atual = str(m["exercicio"])
        cls.pag_por_ano = {}
        cls.emp_por_ano = {}
        for ano in ("2021", "2024"):
            pags = json.loads((RAIZ / "data" / "anos" / ano / "pag.json").read_text(encoding="utf-8"))
            emps = json.loads((RAIZ / "data" / "anos" / ano / "emp.json").read_text(encoding="utf-8"))
            cls.pag_por_ano[ano] = pags["rows"][0][0]
            cls.emp_por_ano[ano] = emps[0]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_ver_ano_atual_no_estado_vazio_de_empresa(self):
        """empresa.html?id=43375023000193&ano=2021: clicar em 'Ver 2026' deve ir para 2026."""
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        page.goto(f"{self.base}/empresa.html?id=43375023000193&ano=2021", wait_until="networkidle")
        link = page.locator("#vazioLink")
        link.wait_for(state="visible", timeout=15000)
        self.assertIn(self.atual, link.inner_text())
        link.click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(200)
        self.assertEqual(_ano_de(page.url, self.atual), self.atual, f"Ficou preso em: {page.url}")
        self.assertTrue(page.locator("#conteudo").is_visible(), "Conteúdo da empresa em 2026 não apareceu")
        self.assertEqual(erros, [])
        page.close()

    def _clicar_e_conferir(self, url_origem, seletor, ano_esperado, largura=1280):
        page = self.browser.new_page(viewport={"width": largura, "height": 900})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        resp0 = page.goto(url_origem, wait_until="networkidle")
        self.assertEqual(resp0.status, 200, f"Origem falhou: {url_origem}")
        page.wait_for_timeout(150)

        total = page.locator(seletor).count()
        falhas = []
        for idx in range(total):
            if idx > 0:
                page.goto(url_origem, wait_until="networkidle")
                page.wait_for_timeout(100)
            loc = page.locator(seletor).nth(idx)
            if not loc.is_visible():
                continue
            raw = loc.get_attribute("href") or ""
            if not raw or raw.startswith("#") or raw.startswith(("http://", "https://", "mailto:", "tel:")):
                continue
            rotulo = (loc.inner_text() or raw).strip()
            with page.expect_response(lambda r: r.request.is_navigation_request()) as resp_info:
                loc.click()
            resp = resp_info.value
            page.wait_for_load_state("networkidle")
            if resp.status != 200:
                falhas.append(f"{url_origem} -> clique em '{rotulo}' ({raw}): HTTP {resp.status} em {page.url}")
            elif _ano_de(page.url, self.atual) != ano_esperado:
                falhas.append(
                    f"{url_origem} -> clique em '{rotulo}' ({raw}): esperava ano {ano_esperado}, chegou em {page.url}"
                )

        page.close()
        self.assertEqual(erros, [], f"Erros JS a partir de {url_origem}: {erros}")
        self.assertFalse(falhas, "\n".join(falhas))

    def test_cliques_reais_cabecalho_tabbar_e_breadcrumbs(self):
        """Cliques reais em gastos/ (2024 e 2021), pagamento.html e empresa.html respondem 200 e mantêm o ano."""
        cenarios = [
            ("gastos/127053.html?ano=2024", "2024"),
            ("gastos/127053.html", "2024"),
            ("gastos/48507.html?ano=2021", "2021"),
            (f"pagamento.html?id={self.pag_por_ano['2024']}&ano=2024", "2024"),
            (f"pagamento.html?id={self.pag_por_ano['2021']}&ano=2021", "2021"),
            (f"empresa.html?id={self.emp_por_ano['2024']}&ano=2024", "2024"),
            (f"empresa.html?id={self.emp_por_ano['2021']}&ano=2021", "2021"),
        ]
        for caminho, ano in cenarios:
            url = f"{self.base}/{caminho}"
            with self.subTest(caminho=caminho, area="cabecalho"):
                self._clicar_e_conferir(url, "header.top a[href]", ano, largura=1280)
            with self.subTest(caminho=caminho, area="breadcrumbs"):
                self._clicar_e_conferir(url, "nav.crumbs a[href]", ano, largura=1280)
            with self.subTest(caminho=caminho, area="tabbar"):
                self._clicar_e_conferir(url, "nav.tabbar a[href]", ano, largura=360)

    def test_formulario_busca_home_preserva_ano(self):
        """Enviar o formulário de busca na home em ?ano=2021 leva para busca.html com ano=2021."""
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        page.goto(f"{self.base}/index.html?ano=2021", wait_until="networkidle")
        campo = page.locator("form[action='busca.html'] input[name='q']")
        campo.fill("merenda")
        with page.expect_response(lambda r: r.request.is_navigation_request()) as resp_info:
            campo.press("Enter")
        self.assertEqual(resp_info.value.status, 200)
        page.wait_for_load_state("networkidle")
        self.assertEqual(_ano_de(page.url, self.atual), "2021", f"Busca perdeu o ano: {page.url}")
        self.assertEqual(erros, [])
        page.close()

    def _verificar_links_em_ano(self, caminho, ano):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        sep = "&" if "?" in caminho else "?"
        url_origem = f"{self.base}/{caminho}{sep}ano={ano}"
        page.goto(url_origem, wait_until="networkidle")
        page.wait_for_timeout(200)

        links = page.evaluate(
            """() => {
              const out = [];
              document.querySelectorAll('a[href]').forEach((a, idx) => {
                const raw = a.getAttribute('href') || '';
                if (!raw || raw.startsWith('#') || /^(mailto:|tel:|https?:)/.test(raw)) return;
                const r = a.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) return;
                const u = new URL(a.href);
                if (u.origin !== location.origin) return;
                if (!u.pathname.endsWith('.html')) return;
                out.push({
                  idx,
                  raw,
                  href: a.href,
                  text: (a.textContent || '').trim().slice(0, 50),
                  isAnoSeg: a.classList.contains('ano-seg'),
                  dataAno: a.dataset.ano || '',
                });
              });
              return out;
            }"""
        )

        vistos = set()
        falhas = []
        for item in links:
            chave = (item["raw"], item["isAnoSeg"], item["dataAno"])
            if chave in vistos:
                continue
            vistos.add(chave)

            esperado = item["dataAno"] if item["isAnoSeg"] else ano
            alvo_url = item["href"]
            ano_destino = _ano_de(alvo_url, self.atual)
            if ano_destino != esperado:
                falhas.append(
                    f"{caminho} (ano={ano}) link '{item['text']}' ({item['raw']}): "
                    f"esperava ano {esperado}, href aponta para {ano_destino} ({alvo_url})"
                )

        nav_link = page.locator("header.top .topnav a[href*='home-b-mapa.html']").first
        if nav_link.count() and nav_link.is_visible():
            nav_link.click()
            page.wait_for_load_state("networkidle")
            if _ano_de(page.url, self.atual) != ano:
                falhas.append(f"{caminho} (ano={ano}): clique em Explorar foi para {page.url}")

        page.close()
        self.assertEqual(erros, [], f"Erros JS em {url_origem}: {erros}")
        self.assertFalse(falhas, "\n".join(falhas))

    def test_links_preservam_ano_2021_e_2023(self):
        for ano in ("2021", "2023"):
            for caminho in (
                "index.html",
                "home-a-historia.html",
                "home-b-mapa.html",
                "home-c-sua-parte.html",
                "area.html?a=educacao",
                "busca.html",
                "atencao.html",
            ):
                with self.subTest(caminho=caminho, ano=ano):
                    self._verificar_links_em_ano(caminho, ano)


if __name__ == "__main__":
    unittest.main()
