"""Cards: valores sem quebra, linhas iguais e anatomia alinhada."""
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

    def _medir_home(self, page):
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
                '.mini ol a .valor, .mini ol a b, .mini > .preco, .row .v'
              ).forEach(el => {
                if (!(el.textContent || '').includes('R$')) return;
                valores.push(linha(el));
              });
              const listas = [];
              document.querySelectorAll('.mini ol').forEach(lista => {
                const rows = [...lista.querySelectorAll(':scope > li > a')];
                if (rows.length < 2) return;
                const hs = rows.map(r => Math.round(r.getBoundingClientRect().height * 10) / 10);
                listas.push({n: rows.length, hs, iguais: Math.max(...hs) - Math.min(...hs) <= 1});
              });
              const cards = [...document.querySelectorAll('#cards .mini')];
              const cabecas = cards.map(c => {
                const k = c.querySelector('.k');
                const cs = getComputedStyle(k);
                return {text: k.textContent, size: cs.fontSize, color: cs.color, weight: cs.fontWeight};
              });
              const pes = cards.map(c => {
                const pe = c.querySelector('.go');
                const antes = pe.previousElementSibling;
                const cs = getComputedStyle(pe);
                const pad = parseFloat(cs.paddingTop) || 0;
                const gap = pe.getBoundingClientRect().top + pad - antes.getBoundingClientRect().bottom;
                return {
                  text: pe.textContent.trim(),
                  size: cs.fontSize,
                  weight: cs.fontWeight,
                  color: cs.color,
                  top: Math.round(pe.getBoundingClientRect().top + pad),
                  gap: Math.round(gap),
                };
              });
              const quem = [...document.querySelectorAll('#card-quem .nome')].map(n => n.textContent);
              return {valores, listas, cabecas, pes, quem, nCards: cards.length};
            }"""
        )

    def test_anatomia_e_valores_em_tres_larguras(self):
        base = f"http://127.0.0.1:{self.port}"
        for largura in (360, 768, 1280):
            with self.subTest(largura=largura):
                page = self.browser.new_page(viewport={"width": largura, "height": 1100})
                try:
                    page.goto(base + "/", wait_until="networkidle")
                    page.locator("#card-quem").wait_for(timeout=10000)
                    med = self._medir_home(page)
                    self.assertGreaterEqual(med["nCards"], 3)
                    self.assertEqual(len(med["quem"]), 3, "home mostra só as 3 maiores, sem linha inventada")
                    self.assertTrue(all("1,25" not in n and "Internacional de Desenvolvimento" not in n for n in med["quem"]))

                    for v in med["valores"]:
                        self.assertLessEqual(
                            v["h"],
                            v["lh"] * 1.35 + 2,
                            f"valor quebrou em {largura}px: {v!r}",
                        )
                    for lista in med["listas"]:
                        self.assertTrue(lista["iguais"], f"alturas desiguais em {largura}px: {lista['hs']}")

                    tamanhos = {c["size"] for c in med["cabecas"]}
                    self.assertEqual(len(tamanhos), 1, f"cabeçalhos com tamanhos diferentes: {med['cabecas']}")
                    pesos_pe = {p["size"] + "|" + p["weight"] + "|" + p["color"] for p in med["pes"]}
                    self.assertEqual(len(pesos_pe), 1, f"rodapés com estilo diferente: {med['pes']}")
                    for p in med["pes"]:
                        self.assertGreaterEqual(p["gap"], 16, f"vão do rodapé < 16px em {largura}px: {p}")
                    grid = page.evaluate(
                        """() => {
                          const cards = document.getElementById('cards');
                          const cs = getComputedStyle(cards);
                          const overflow = cs.overflowX;
                          const cols = cs.gridTemplateColumns.split(' ').filter(Boolean).length;
                          const scroll = cards.scrollWidth > cards.clientWidth + 1;
                          const hol = document.querySelector('#card-holofote .nome');
                          return {cols, overflow, scroll, titulo: hol && hol.textContent.trim()};
                        }"""
                    )
                    self.assertFalse(grid["scroll"], f"cards com scroll horizontal em {largura}px")
                    if largura < 760:
                        self.assertEqual(grid["cols"], 1)
                    elif largura < 900:
                        self.assertEqual(grid["cols"], 2)
                    else:
                        self.assertEqual(grid["cols"], 4)
                    if grid["titulo"]:
                        self.assertLessEqual(len(grid["titulo"].split()), 6)
                        self.assertNotIn("Contratação de empresa", grid["titulo"])
                    # rodapés alinhados dentro de cada linha do grid
                    if largura >= 760 and len(med["pes"]) >= 2:
                        por_linha = 2 if largura < 900 else 4
                        for i in range(0, len(med["pes"]), por_linha):
                            faixa = med["pes"][i : i + por_linha]
                            if len(faixa) < 2:
                                continue
                            tops = [p["top"] for p in faixa]
                            self.assertLessEqual(
                                max(tops) - min(tops),
                                1,
                                f"rodapés desalinhados na linha em {largura}px: {tops}",
                            )

                    page.goto(base + "/atencao.html", wait_until="networkidle")
                    page.locator("a.ficha").first.wait_for(timeout=15000)
                    hol = page.evaluate(
                        """() => {
                          const cards = [...document.querySelectorAll('#alertas a.ficha')].slice(0, 4);
                          return cards.map(c => {
                            const ir = c.querySelector('.ir');
                            const preco = c.querySelector('.preco');
                            const olho = c.querySelector('.olho');
                            const antes = ir.previousElementSibling;
                            const ics = getComputedStyle(ir);
                            const pad = parseFloat(ics.paddingTop) || 0;
                            const gap = ir.getBoundingClientRect().top + pad - antes.getBoundingClientRect().bottom;
                            const pcs = getComputedStyle(preco);
                            const ocs = getComputedStyle(olho);
                            return {
                              precoH: preco.getBoundingClientRect().height,
                              lh: parseFloat(pcs.lineHeight),
                              wrap: preco.getBoundingClientRect().height > parseFloat(pcs.lineHeight) * 1.35 + 2,
                              gap: Math.round(gap),
                              irSize: ics.fontSize,
                              irWeight: ics.fontWeight,
                              olhoSize: ocs.fontSize,
                              olhoColor: ocs.color,
                              top: Math.round(ir.getBoundingClientRect().top + pad),
                              cardH: Math.round(c.getBoundingClientRect().height),
                            };
                          });
                        }"""
                    )
                    self.assertGreater(len(hol), 0)
                    for h in hol:
                        self.assertFalse(h["wrap"], f"preço quebrou no holofote em {largura}px")
                        self.assertGreaterEqual(h["gap"], 16)
                    if largura >= 760 and len(hol) >= 2:
                        # mesma linha do grid: alturas iguais e rodapés alinhados
                        row = hol[:2]
                        self.assertLessEqual(abs(row[0]["cardH"] - row[1]["cardH"]), 1)
                        self.assertLessEqual(abs(row[0]["top"] - row[1]["top"]), 1)
                finally:
                    page.close()
