"""e2e Direção C: segmentos de ano, chips e Como classificamos."""
import threading
import unittest
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

from testes.apoio import RAIZ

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
class HolofoteDirecaoC(unittest.TestCase):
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

    def test_segmentos_ano_na_url_e_scroll(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            cur = page.locator("#anosSegs .ano-seg[aria-current='true']")
            cur.wait_for(timeout=5000)
            self.assertEqual(cur.inner_text().strip(), "2026")
            # ano ativo visível na viewport do radiogroup
            vis = page.evaluate(
                """() => {
                  const el = document.querySelector('#anosSegs .ano-seg[aria-current="true"]');
                  const r = el.getBoundingClientRect();
                  const box = document.getElementById('anosSegs').getBoundingClientRect();
                  return r.left >= box.left - 2 && r.right <= box.right + 2;
                }"""
            )
            self.assertTrue(vis)
            # troca de ano navega com ?ano=
            page.locator('#anosSegs .ano-seg[data-ano="2024"]').click()
            page.wait_for_url("**ano=2024**", timeout=8000)
            self.assertIn("ano=2024", page.url)
            page.locator("#anosSegs .ano-seg[aria-current='true']").wait_for(timeout=5000)
            self.assertEqual(
                page.locator("#anosSegs .ano-seg[aria-current='true']").inner_text().strip(),
                "2024",
            )
        finally:
            page.close()

    def test_chip_abre_popover_e_limpar_mantem_ano(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"{self.base}/atencao.html?ano=2025", wait_until="networkidle")
            page.locator("#chipPeriodo").click()
            page.locator("#popPeriodo:not([hidden])").wait_for(timeout=3000)
            page.locator("#popPeriodo button.opt").nth(1).click()
            page.wait_for_timeout(200)
            self.assertIn("mes=", page.url)
            self.assertIn("ano=2025", page.url)
            # Limpar tudo remove mês/tipo/nível, mantém ano
            page.locator("#limparChips").click()
            page.wait_for_timeout(200)
            self.assertNotIn("mes=", page.url)
            self.assertIn("ano=2025", page.url)
            self.assertEqual(
                page.locator("#anosSegs .ano-seg[aria-current='true']").inner_text().strip(),
                "2025",
            )
        finally:
            page.close()

    def test_como_classificamos_sheet(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            page.locator("#abrirComo").click()
            page.locator("#folhaComo:not([hidden])").wait_for(timeout=3000)
            txt = page.locator("#folhaComo .mais").inner_text().lower()
            self.assertIn("o que analisamos", txt)
            self.assertIn("os três níveis", txt)
            self.assertIn("fontes públicas cruzadas", txt)
            self.assertIn("atenção alta", txt)
            self.assertIn("atenção média", txt)
            self.assertIn("atenção baixa", txt)
            self.assertIn("ceis/cnep", txt)
            self.assertIn("tse", txt)
            self.assertIn("receita federal", txt)
            self.assertNotIn("fraude", txt)
            self.assertNotIn("severidade", txt)
            self.assertNotIn("score", txt)
            self.assertNotIn("objeto_chamativo", txt)
            page.locator("#entendiComo").click()
            page.wait_for_function(
                "() => document.getElementById('folhaComo').hasAttribute('hidden')",
                timeout=3000,
            )
            page.locator("#abrirComo").click()
            page.locator("#folhaComo:not([hidden])").wait_for(timeout=3000)
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => document.getElementById('folhaComo').hasAttribute('hidden')",
                timeout=3000,
            )
            self.assertEqual(
                page.evaluate("() => document.activeElement && document.activeElement.id"),
                "abrirComo",
            )
        finally:
            page.close()

    def _picker_select(self, page, select_id):
        """Mede a lista aberta de um <select> (fica no shadow root do navegador) via CDP."""
        cdp = page.context.new_cdp_session(page)
        doc = cdp.send("DOM.getDocument", {"depth": -1, "pierce": True})
        alvo = []

        def walk(n, dentro):
            dentro = dentro or (
                n.get("nodeName") == "SELECT"
                and "id" in n.get("attributes", [])
                and n["attributes"][n["attributes"].index("id") + 1] == select_id
            )
            if dentro and "picker(select)" in n.get("attributes", []):
                alvo.append(n["nodeId"])
            for k in ("children", "shadowRoots", "pseudoElements"):
                for c in n.get(k, []) or []:
                    walk(c, dentro)

        walk(doc["root"], False)
        if not alvo:
            return None
        obj = cdp.send("DOM.resolveNode", {"nodeId": alvo[0]})["object"]["objectId"]
        return cdp.send(
            "Runtime.callFunctionOn",
            {
                "objectId": obj,
                "functionDeclaration": """function(){
                  const r = this.getBoundingClientRect();
                  return {altura: r.height, scrollHeight: this.scrollHeight,
                          clientHeight: this.clientHeight, scrollTop: this.scrollTop};
                }""",
                "returnByValue": True,
            },
        )["result"].get("value")

    def test_combobox_periodo_altura_contida_com_rolagem_desktop(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            page.locator("#chipPeriodo").click()
            page.locator("#popPeriodo:not([hidden])").wait_for(timeout=3000)
            pop = page.locator("#popPeriodo").bounding_box()
            self.assertLessEqual(pop["height"], 420)
            lista = page.locator("#popPeriodo .pop-lista")
            medida = lista.evaluate("e => [e.scrollHeight, e.clientHeight, e.scrollWidth, e.clientWidth]")
            self.assertGreater(medida[0], medida[1], "a lista de meses deve rolar")
            self.assertLessEqual(medida[2], medida[3], "sem rolagem horizontal")
            self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
            # Título fica fixo enquanto a lista rola
            tit_antes = page.locator("#popPeriodo .pop-tit").bounding_box()["y"]
            jan = page.locator("#popPeriodo button.opt", has_text="jan")
            jan.scroll_into_view_if_needed()
            self.assertGreater(lista.evaluate("e => e.scrollTop"), 0)
            self.assertAlmostEqual(page.locator("#popPeriodo .pop-tit").bounding_box()["y"], tit_antes, delta=1)
            jan.click()
            page.wait_for_timeout(200)
            self.assertIn("mes=1", page.url)
        finally:
            page.close()

    def test_combobox_periodo_altura_contida_com_rolagem_celular(self):
        page = self.browser.new_page(viewport={"width": 360, "height": 800})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            page.locator("#abrirFiltro").click()
            page.locator("#folha:not([hidden])").wait_for(timeout=3000)
            if not page.evaluate("CSS.supports('appearance', 'base-select')"):
                self.skipTest("navegador não estiliza a lista aberta do select")
            page.locator("#periodoFiltroMovel").click()
            page.wait_for_timeout(300)
            self.assertTrue(page.eval_on_selector("#periodoFiltroMovel", "e => e.matches(':open')"))
            m = self._picker_select(page, "periodoFiltroMovel")
            self.assertIsNotNone(m)
            self.assertLessEqual(m["altura"], 420)
            self.assertGreater(m["scrollHeight"], m["clientHeight"], "a lista de meses deve rolar")
            self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
            jan = page.locator("#periodoFiltroMovel option", has_text="jan")
            jan.scroll_into_view_if_needed()
            depois = self._picker_select(page, "periodoFiltroMovel")
            self.assertGreater(depois["scrollTop"], 0)
            jan.click()
            page.wait_for_timeout(200)
            self.assertEqual(page.eval_on_selector("#periodoFiltroMovel", "e => e.value"), "1")
            page.locator("#aplicarFiltro").click()
            page.wait_for_timeout(200)
            self.assertIn("mes=1", page.url)
        finally:
            page.close()

    def test_combobox_reabre_mostrando_opcao_atual(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800})
        try:
            page.goto(f"{self.base}/atencao.html?mes=1", wait_until="networkidle")
            page.locator("#chipPeriodo").click()
            page.locator("#popPeriodo:not([hidden])").wait_for(timeout=3000)
            self.assertEqual(page.evaluate("document.activeElement.textContent.trim()"), "jan")
            visivel = page.evaluate(
                """() => {
                  const l = document.querySelector('#popPeriodo .pop-lista').getBoundingClientRect();
                  const o = document.querySelector('#popPeriodo button.opt[aria-current="true"]').getBoundingClientRect();
                  return o.top >= l.top - 1 && o.bottom <= l.bottom + 1;
                }"""
            )
            self.assertTrue(visivel, "a opção atual deve aparecer dentro da lista")
        finally:
            page.close()

    @unittest.skipUnless(AXE.exists(), "axe.min.js ausente")
    def test_axe_holofote_aa(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(f"{self.base}/atencao.html", wait_until="networkidle")
            page.add_script_tag(path=str(AXE))
            graves = page.evaluate(
                """async () => {
                  const r = await axe.run(document, {
                    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'] },
                    resultTypes: ['violations'],
                  });
                  return r.violations.filter(v => v.impact === 'critical' || v.impact === 'serious')
                    .map(v => ({id: v.id, help: v.help, n: v.nodes.length}));
                }"""
            )
            self.assertEqual(graves, [])
        finally:
            page.close()
