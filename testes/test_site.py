"""Smoke do site estático, em 390px e 1440px, sem rede externa."""
import json
import threading
import unittest
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from testes.apoio import RAIZ, ler

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


def _verde(cor):
    """Verde de verdade: matiz entre amarelo-verde e ciano, com saturação."""
    import re

    if not cor or cor in ("transparent", "rgba(0, 0, 0, 0)", "none"):
        return False
    m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", cor)
    if m:
        r, g, b = (int(x) for x in m.groups())
    elif re.match(r"^#[0-9a-fA-F]{6}$", cor):
        r, g, b = int(cor[1:3], 16), int(cor[3:5], 16), int(cor[5:7], 16)
    else:
        return False
    rf, gf, bf = r / 255, g / 255, b / 255
    mx, mn = max(rf, gf, bf), min(rf, gf, bf)
    if mx == mn:
        return False
    d = mx - mn
    l = (mx + mn) / 2
    s = d / (1 - abs(2 * l - 1))
    if mx == rf:
        h = ((gf - bf) / d) % 6
    elif mx == gf:
        h = (bf - rf) / d + 2
    else:
        h = (rf - gf) / d + 4
    h *= 60
    return 80 <= h <= 165 and s >= 0.35 and 0.15 <= l <= 0.85


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class Site(unittest.TestCase):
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
            ("home", "/", "Segurança Pública"),
            ("explorar", "/home-b-mapa.html", "Explore para onde vai o dinheiro"),
            ("area", "/area.html?a=educacao", "Educação"),
            ("empresa", f"/empresa.html?id={self.emp_id}", "Como foi contratada"),
            ("pagamento", f"/pagamento.html?id={self.pag_id}", "Por que foi gasto"),
            ("alertas", "/atencao.html", "Gastos que merecem explicação"),
            ("alerta", "/gastos/163153.html", "Pedir explicação"),
            ("busca", "/busca.html", "Quanto a prefeitura gastou"),
            ("tendencia", "/tendencia.html", "Comparar anos"),
        ]

    def _cores(self, page):
        bruto = page.evaluate(
            """() => {
              const achou = [];
              const vars = getComputedStyle(document.documentElement);
              for (const nome of vars) {
                if (nome.startsWith('--')) achou.push(vars.getPropertyValue(nome).trim());
              }
              for (const folha of document.styleSheets) {
                let regras;
                try { regras = folha.cssRules; } catch (e) { continue; }
                for (const r of regras) achou.push(r.cssText || '');
              }
              document.querySelectorAll('[style]').forEach(el => achou.push(el.getAttribute('style')));
              if (window.echarts) {
                document.querySelectorAll('div').forEach(el => {
                  const c = echarts.getInstanceByDom(el);
                  if (c) achou.push(JSON.stringify(c.getOption()));
                });
              }
              return achou.join('\\n');
            }"""
        )
        import re

        cores = set(re.findall(r"#[0-9a-fA-F]{6}", bruto))
        cores.update(re.findall(r"rgba?\([^)]*\)", bruto))
        return [c for c in cores if _verde(c)]

    def _visita(self, largura, altura):
        page = self.browser.new_page(viewport={"width": largura, "height": altura})
        erros = []
        page.on("pageerror", lambda exc: erros.append(str(exc)))
        page.on("console", lambda msg: erros.append(msg.text) if msg.type == "error" else None)
        base = f"http://127.0.0.1:{self.port}"
        try:
            for nome, caminho, texto in self._paginas():
                with self.subTest(pagina=nome, largura=largura):
                    del erros[:]
                    page.goto(base + caminho, wait_until="networkidle")
                    # Evita o topnav oculto no mobile (ex.: "Comparar anos")
                    # e o breadcrumb atual (display:none em ≤759px).
                    page.locator("main").get_by_text(texto, exact=False).locator("visible=true").first.wait_for(timeout=15000)
                    if nome == "home":
                        page.get_by_text("Holofote Público").first.wait_for(timeout=5000)
                        self.assertIn("Holofote Público · Paulínia", page.title())
                        self.assertTrue(page.locator("a.logo img.marca").is_visible())
                        self.assertIn('content="og.png"', page.content())
                        page.get_by_text("Novos desta semana").first.wait_for(timeout=5000)
                        page.get_by_text("Atualizado em").first.wait_for(timeout=5000)
                        page.locator('#anosSegs .ano-seg[data-ano="2024"]').click()
                        page.wait_for_url("**ano=2024**", timeout=5000)
                        self.assertIn("2024", page.locator("h1").inner_text())
                        self.assertNotIn("Novos desta semana", page.locator("#novosLinha").inner_text())
                        self.assertNotIn("por morador", page.locator("#main").inner_text().lower())
                    if nome == "alertas":
                        page.get_by_text("Gastos que merecem explicação").first.wait_for(timeout=5000)
                        page.get_by_text("Como classificamos").first.wait_for(timeout=5000)
                        page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=5000)
                        if largura < 760:
                            page.locator("#abrirFiltro").click()
                            page.locator("#tipoFiltroMovel").select_option(label="Dívida (1)")
                            page.locator("#nivelFiltroMovel").select_option("media")
                            page.locator("#aplicarFiltro").click()
                        else:
                            page.locator("#chipTipo").click()
                            page.locator("#popTipo button.opt", has_text="Dívida").first.click()
                            page.locator("#chipNivel").click()
                            page.locator("#popNivel button.opt[data-v='media']").click()
                        page.get_by_text("Nenhum gasto com esses filtros").wait_for(timeout=5000)
                        page.locator("#limparVazio").click()
                        page.locator(".ficha a.go", has_text="Ver gasto").first.wait_for(timeout=5000)
                        page.get_by_text("Atualizado em").first.wait_for(timeout=5000)
                        self.assertEqual(page.locator("main").get_by_text("Comparar anos").count(), 0)
                        self.assertEqual(page.locator(".ano-bar, #anoSel, #sumChips").count(), 0)
                        self.assertGreaterEqual(page.locator(".ficha").count(), 1)
                        hrefs = page.locator(".ficha a.go").evaluate_all("els => els.map(e => e.getAttribute('href'))")
                        self.assertEqual(len(hrefs), len(set(hrefs)))
                        al = page.locator(".ficha a.go").first.get_attribute("aria-label") or ""
                        self.assertTrue(al.startswith("Ver gasto: "), al)
                    if nome == "alerta":
                        self.assertIn("3.210.362,70", page.content())
                        self.assertIn("og:title", page.content())
                        self.assertIn("Decoração natalina", page.content())
                        page.get_by_text("Por que merece explicação").first.wait_for(timeout=5000)
                        page.get_by_text("Pedir explicação").first.wait_for(timeout=5000)
                        page.locator("#copiar").click()
                        page.locator("#aviso-copia").wait_for(timeout=5000)
                        page.locator("#compartilhar").click()
                        page.locator("#aviso-link").wait_for(timeout=5000)
                        self.assertIn("12.527", page.locator("#pedido").input_value())
                    if nome == "busca":
                        page.fill("#q", "merenda")
                        page.wait_for_timeout(300)
                    if nome == "tendencia":
                        self.assertEqual(page.locator(".ano-bar, #anoSel").count(), 0)
                        page.get_by_text("Arrecadação e gastos").first.wait_for(timeout=5000)
                        page.get_by_text("Eleição municipal").first.wait_for(timeout=5000)
                        page.get_by_text("Fonte:").first.wait_for(timeout=5000)
                        self.assertNotIn("por morador", page.locator("#main").inner_text().lower())
                    if nome == "area" and ler(RAIZ / "data" / "regiao.json").get("habilitada"):
                        bloco = page.locator("#regiaoTxt")
                        bloco.wait_for(timeout=5000)
                        self.assertIn("valor do pagamento", bloco.inner_text())
                        self.assertIn("preço de cada unidade", bloco.inner_text())
                    self.assertEqual(erros, [], erros)
                    verdes = self._cores(page)
                    self.assertEqual(verdes, [], f"cor verde na paleta: {verdes}")
        finally:
            page.close()

    def test_desktop_1440(self):
        self._visita(1440, 900)

    def test_mobile_390(self):
        self._visita(390, 844)
