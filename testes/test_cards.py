"""Cards: valores sem quebra e linhas com a mesma altura."""
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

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


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class Cards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _medir(self, page):
        return page.evaluate(
            """() => {
              const linha = (el) => {
                const cs = getComputedStyle(el);
                const lh = parseFloat(cs.lineHeight);
                const h = el.getBoundingClientRect().height;
                return {h, lh: Number.isFinite(lh) ? lh : h, text: (el.textContent || '').trim()};
              };
              const valores = [];
              document.querySelectorAll(
                '.mini ol a .valor, .mini ol a b, .row .v, a.ficha .preco, .leg b, .mrow b'
              ).forEach(el => {
                if (!(el.textContent || '').includes('R$')) return;
                valores.push(linha(el));
              });
              const listas = [];
              document.querySelectorAll('.mini ol, .lista-cards').forEach(lista => {
                const rows = [...lista.querySelectorAll(':scope > li > a, :scope > a.ficha')];
                if (rows.length < 2) return;
                const hs = rows.map(r => Math.round(r.getBoundingClientRect().height * 10) / 10);
                listas.push({n: rows.length, hs, iguais: Math.max(...hs) - Math.min(...hs) <= 1});
              });
              const gapPe = [];
              document.querySelectorAll('.card.mini, a.ficha').forEach(card => {
                const pe = card.querySelector('.go, .ir');
                if (!pe) return;
                const antes = pe.previousElementSibling;
                if (!antes) return;
                const g = pe.getBoundingClientRect().top - antes.getBoundingClientRect().bottom;
                gapPe.push(Math.round(g));
              });
              return {valores, listas, gapPe};
            }"""
        )

    def _injetar_extremo(self, page):
        page.evaluate(
            """() => {
              const card = document.querySelector('#card-quem ol');
              if (!card) return;
              const li = document.createElement('li');
              li.innerHTML =
                '<a href="#" title="Consórcio Internacional de Desenvolvimento Urbano e Serviços de Paulínia" aria-label="extremo">'
                + '<span class="nome">Consórcio Internacional de Desenvolvimento Urbano e Serviços de Paulínia</span>'
                + '<b class="valor">R$\\u00a01,25\\u00a0bi</b></a>';
              card.appendChild(li);
              const ficha = document.querySelector('a.ficha .preco');
              if (ficha) ficha.textContent = 'R$ 1.250.000.000,00';
            }"""
        )

    def test_valores_e_linhas_em_tres_larguras(self):
        base = f"http://127.0.0.1:{self.port}"
        for largura in (360, 768, 1280):
            with self.subTest(largura=largura):
                page = self.browser.new_page(viewport={"width": largura, "height": 900})
                try:
                    page.goto(base + "/", wait_until="networkidle")
                    page.locator("#card-quem").wait_for(timeout=10000)
                    self._injetar_extremo(page)
                    med = self._medir(page)
                    self.assertGreater(len(med["valores"]), 0, "nenhum valor monetário encontrado")
                    for v in med["valores"]:
                        self.assertLessEqual(
                            v["h"],
                            v["lh"] * 1.35 + 2,
                            f"valor quebrou em {largura}px: {v!r}",
                        )
                    for lista in med["listas"]:
                        self.assertTrue(
                            lista["iguais"],
                            f"alturas desiguais em {largura}px: {lista['hs']}",
                        )
                    for g in med["gapPe"]:
                        self.assertLessEqual(
                            g,
                            20,
                            f"vão grande entre corpo e rodapé ({g}px) em {largura}px",
                        )

                    page.goto(base + "/atencao.html", wait_until="networkidle")
                    page.locator("a.ficha").first.wait_for(timeout=15000)
                    med2 = self._medir(page)
                    for v in med2["valores"]:
                        self.assertLessEqual(
                            v["h"],
                            v["lh"] * 1.35 + 2,
                            f"preço quebrou no holofote em {largura}px: {v!r}",
                        )
                    for lista in med2["listas"]:
                        # fichas iguais só na mesma linha do grid — altura do card pode variar
                        # pelo título; conferimos só os preços (já acima) e o vão do rodapé
                        pass
                    for g in med2["gapPe"]:
                        self.assertLessEqual(
                            g,
                            20,
                            f"vão grande no holofote ({g}px) em {largura}px",
                        )
                finally:
                    page.close()
