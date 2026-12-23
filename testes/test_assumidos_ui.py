"""Gastos assumidos no navegador: tamanhos, toggle, filtros, estados e links."""
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from testes.apoio import RAIZ, ler

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

TELAS = ((360, 800), (768, 1024), (1280, 800))


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class GastosAssumidosUi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.porta = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.porta}"
        cls.doc = ler(RAIZ / "data" / "assumidos.json")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def abrir(self, w, h, caminho="assumidos.html", antes=None):
        page = self.browser.new_page(viewport={"width": w, "height": h})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        if antes:
            antes(page)
        page.goto(self.base + "/" + caminho)
        return page, erros

    def pronto(self, page):
        page.wait_for_selector("#gaConteudo:not([hidden])", timeout=15000)

    def visiveis(self, page):
        return page.evaluate(
            "() => [...document.querySelectorAll('#gaLista > li.ga-item:not(.total), #gaCorpo > tr')].filter(e => e.offsetParent !== null).length"
        )

    def test_tamanhos_sem_rolagem_horizontal_e_margens(self):
        for w, h in TELAS:
            page, erros = self.abrir(w, h)
            self.pronto(page)
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"), 0, w)
            self.assertEqual(erros, [], w)
            if w == 360:
                caixas = page.evaluate(
                    "() => [...document.querySelectorAll('main h1, main h2, main p')].filter(e => e.offsetParent !== null && !e.closest('.skip') && !e.classList.contains('skip'))"
                    ".map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right]; })"
                )
                for esq, dir_ in caixas:
                    self.assertGreaterEqual(esq, 12)
                    self.assertLessEqual(dir_, 360 - 12)
            self.assertEqual(page.inner_text("#gaCem").strip(), "R$ 48,9")
            page.close()

    def test_toggle_muda_de_cada_r100_e_fica_na_url(self):
        for w, h in TELAS:
            page, erros = self.abrir(w, h)
            self.pronto(page)
            self.assertEqual(page.get_attribute("#gaOpcao", "aria-pressed"), "false")
            page.click("#gaOpcao")
            self.assertEqual(page.get_attribute("#gaOpcao", "aria-pressed"), "true")
            self.assertEqual(page.inner_text("#gaCem").strip(), "R$ 53,0")
            self.assertEqual(parse_qs(urlparse(page.url).query).get("incluir"), ["1"])
            page.reload()
            self.pronto(page)
            self.assertEqual(page.inner_text("#gaCem").strip(), "R$ 53,0")
            page.focus("#gaOpcao")
            page.keyboard.press("Enter")
            self.assertEqual(page.inner_text("#gaCem").strip(), "R$ 48,9")
            self.assertNotIn("incluir", page.url)
            self.assertEqual(erros, [])
            page.close()

    def test_filtros_e_ordenacao(self):
        for w, h in TELAS:
            page, erros = self.abrir(w, h)
            self.pronto(page)
            total = len(self.doc["naturezas"])
            self.assertEqual(self.visiveis(page), total)
            esperado = {
                "obrigatorio": sum(1 for n in self.doc["naturezas"] if n["faixa"] == "obrigatorio"),
                "opcionais": sum(1 for n in self.doc["naturezas"] if n["opcional"]),
                "servicos": sum(1 for n in self.doc["naturezas"] if n["faixa"] == "servicos"),
                "investimentos": sum(1 for n in self.doc["naturezas"] if n["faixa"] == "investimentos"),
            }
            for fid, n in esperado.items():
                page.click(f"#gaFiltros [data-filtro='{fid}']")
                self.assertEqual(self.visiveis(page), n, (w, fid))
                self.assertEqual(page.get_attribute(f"#gaFiltros [data-filtro='{fid}']", "aria-pressed"), "true")
                if fid != "todas":
                    self.assertEqual(parse_qs(urlparse(page.url).query).get("faixa"), [fid])
            page.click("#gaFiltros [data-filtro='todas']")
            self.assertEqual(self.visiveis(page), total)
            page.select_option("#gaOrdem", "nome")
            nomes = page.evaluate(
                "() => [...document.querySelectorAll('#gaLista > li.ga-item:not(.total), #gaCorpo > tr')].filter(e => e.offsetParent !== null)"
                ".map(e => e.textContent.trim())"
            )
            self.assertEqual(len(nomes), total)
            self.assertEqual(erros, [])
            page.close()

    def test_estado_de_erro_e_tentar_de_novo(self):
        falhar = {"sim": True}

        def antes(page):
            page.route("**/data/assumidos.json*", lambda r: r.abort() if falhar["sim"] else r.continue_())

        page, _ = self.abrir(360, 800, antes=antes)
        page.wait_for_selector("#gaErro:not([hidden])", timeout=15000)
        self.assertTrue(page.is_hidden("#gaConteudo"))
        self.assertIn("Tentar de novo", page.inner_text("#gaErro"))
        falhar["sim"] = False
        page.click("#gaTentar")
        self.pronto(page)
        self.assertTrue(page.is_hidden("#gaErro"))
        page.close()

    def test_estado_vazio_quando_nao_ha_arquivo(self):
        page, _ = self.abrir(360, 800, antes=lambda p: p.route("**/data/assumidos.json*", lambda r: r.fulfill(status=404, body="")))
        page.wait_for_selector("#gaVazio:not([hidden])", timeout=15000)
        self.assertTrue(page.is_hidden("#gaConteudo"))
        page.close()

    def test_estado_carregando_antes_dos_dados(self):
        espera = []
        page, _ = self.abrir(360, 800, antes=lambda p: p.route("**/data/assumidos.json*", lambda r: espera.append(r)))
        page.wait_for_selector("#gaCarregando:not([hidden])", timeout=15000)
        self.assertEqual(page.get_attribute("#gaCarregando", "role"), "status")
        for _ in range(50):
            if espera:
                break
            page.wait_for_timeout(100)
        espera[0].continue_()
        self.pronto(page)
        self.assertTrue(page.is_hidden("#gaCarregando"))
        page.close()

    def test_ano_anterior_e_atalhos(self):
        page, erros = self.abrir(360, 800, "assumidos.html?ano=2024")
        self.pronto(page)
        doc = ler(RAIZ / "data" / "anos" / "2024" / "assumidos.json")
        self.assertEqual(self.visiveis(page), len(doc["naturezas"]))
        page.close()
        for origem, url in (("inicio", "index.html"), ("explorar", "home-b-mapa.html")):
            page, erros = self.abrir(360, 800, url)
            link = page.wait_for_selector("#atalhoAssumidos a", timeout=15000)
            self.assertIn(f"de={origem}", link.get_attribute("href"))
            link.click()
            self.pronto(page)
            self.assertIn("assumidos.html", page.url)
            self.assertEqual(erros, [])
            page.close()

    def test_alvos_de_toque_no_celular(self):
        page, _ = self.abrir(360, 800)
        self.pronto(page)
        alturas = page.evaluate(
            "() => [...document.querySelectorAll('#gaOpcao, #gaFiltros button, #gaOrdem')].map(e => e.getBoundingClientRect().height)"
        )
        self.assertTrue(alturas)
        for a in alturas:
            self.assertGreaterEqual(a, 44)
        page.close()
