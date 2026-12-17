"""Links internos e preservação/troca explícita de ano.

Verifica a partir de anos anteriores (2021 e 2023):
- Links de navegação interna preservam o ano visto (?ano=XXXX).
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

    def _verificar_links_em_ano(self, caminho, ano):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        sep = "&" if "?" in caminho else "?"
        url_origem = f"{self.base}/{caminho}{sep}ano={ano}"
        page.goto(url_origem, wait_until="networkidle")
        page.wait_for_timeout(200)

        # Coleta todos os links internos visíveis na página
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

        # Deduplica por (raw, isAnoSeg, dataAno) para não clicar 50 vezes na mesma rota
        vistos = set()
        falhas = []
        for item in links:
            chave = (item["raw"], item["isAnoSeg"], item["dataAno"])
            if chave in vistos:
                continue
            vistos.add(chave)

            esperado = item["dataAno"] if item["isAnoSeg"] else ano
            # Confere que o próprio href já declara o ano esperado (ou vai ao ano esperado ao clicar)
            alvo_url = item["href"]
            ano_destino = _ano_de(alvo_url, self.atual)
            if ano_destino != esperado:
                falhas.append(
                    f"{caminho} (ano={ano}) link '{item['text']}' ({item['raw']}): "
                    f"esperava ano {esperado}, href aponta para {ano_destino} ({alvo_url})"
                )

        # Testa clique real em 1 link de navegação + 1 segmento do seletor (para o ano atual)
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
