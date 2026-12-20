"""Ordenação dos pagamentos da busca por valor: motor (sem rede) e tela (Playwright)."""
import re
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from testes.apoio import RAIZ
from testes.test_busca import _Handler
from testes.test_busca_motor import _rodar

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

CARDS = 'h2:text-is("%s") + .lista-cards .preco'


def centavos(txt):
    m = re.search(r"R\$\s*(-?)([\d.]+),(\d{2})", txt)
    valor = int(m.group(2).replace(".", "")) * 100 + int(m.group(3))
    return -valor if m.group(1) else valor


class OrdenarPorValor(unittest.TestCase):
    def test_maior_e_menor_com_desempate_estavel(self):
        r = _rodar(
            """
            import { ordenarPorValor, ORDENS } from './assets/busca.js';
            const L = [
              { id: 5, data: 20260101, bruto: 100 },
              { id: 2, data: 20260301, bruto: 500 },
              { id: 9, data: 20260301, bruto: 500 },
              { id: 1, data: 20260201, bruto: 500 },
              { id: 7, data: 20260101, bruto: 100 },
              { id: 3, data: 20260101, bruto: 300 },
            ];
            const copia = L.map(p => p.id);
            const ids = (o) => ordenarPorValor(L, o).map(p => p.id);
            console.log(JSON.stringify({ ORDENS, maior: ids('maior'), menor: ids('menor'), padrao: ids(undefined), entrada: L.map(p => p.id), copia }));
            """
        )
        self.assertEqual(r["ORDENS"], ["maior", "menor"])
        self.assertEqual(r["maior"], [2, 9, 1, 3, 5, 7])
        self.assertEqual(r["menor"], [5, 7, 3, 2, 9, 1])
        self.assertEqual(r["padrao"], r["maior"])
        self.assertEqual(r["entrada"], r["copia"], "não pode mexer na lista de entrada")

    def test_ordem_nao_muda_quem_entra_na_busca(self):
        r = _rodar(
            """
            import { readFileSync } from 'node:fs';
            import { indexar, orcamentarios, buscarLista, ordenarPorValor } from './assets/busca.js';
            const pag = JSON.parse(readFileSync('data/pag.json', 'utf8'));
            const campos = pag.fields, dics = pag.dicts;
            const buckets = ['fornecedor', 'folha', 'iprev', 'extra'];
            const pags = pag.rows.map((row) => {
              const o = {};
              campos.forEach((k, i) => { o[k] = dics[k] && k !== 'id' && k !== 'data' ? dics[k][row[i]] : row[i]; });
              o.bucket = buckets[row[campos.indexOf('bucket')]];
              o.area = dics.area[row[campos.indexOf('areaSlug')]];
              return o;
            });
            const R0 = indexar(orcamentarios(pags));
            const L = buscarLista(R0, { consulta: 'merenda', tipo: 'todos' });
            const maior = ordenarPorValor(L, 'maior'), menor = ordenarPorValor(L, 'menor');
            const dec = maior.every((p, i) => i === 0 || maior[i - 1].bruto >= p.bruto);
            const cre = menor.every((p, i) => i === 0 || menor[i - 1].bruto <= p.bruto);
            console.log(JSON.stringify({ n: L.length, nMaior: maior.length, nMenor: menor.length, dec, cre, somaIgual: L.reduce((s, p) => s + p.bruto, 0) === menor.reduce((s, p) => s + p.bruto, 0) }));
            """
        )
        self.assertGreater(r["n"], 0)
        self.assertEqual((r["nMaior"], r["nMenor"]), (r["n"], r["n"]))
        self.assertTrue(r["dec"] and r["cre"] and r["somaIgual"], r)


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class OrdenarPorValorTela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _abrir(self, caminho, largura=1280, altura=800):
        page = self.browser.new_page(viewport={"width": largura, "height": altura})
        erros = []
        page.on("pageerror", lambda e: erros.append(str(e)))
        page.goto(self.base + caminho, wait_until="networkidle")
        page.locator("#res .card, #res .vazio-busca").first.wait_for(timeout=15000)
        return page, erros

    def _valores(self, page, titulo):
        loc = page.locator(CARDS % titulo)
        self.assertGreaterEqual(loc.count(), 2, titulo)
        return [centavos(t) for t in loc.all_inner_texts()]

    def _ativo(self, page):
        return page.locator('#ordens .chip[aria-pressed="true"]').evaluate_all("els => els.map(e => e.dataset.ordem)")

    def _query(self, page):
        return parse_qs(urlparse(page.url).query)

    def test_padrao_maior_valor_decrescente(self):
        page, erros = self._abrir("/busca.html?p=0")
        try:
            self.assertEqual(self._ativo(page), ["maior"])
            self.assertEqual(page.locator('#ordens .chip[data-ordem="maior"]').inner_text(), "Maior valor")
            self.assertEqual(page.locator("#ordemRot").inner_text(), "Ordenar pagamentos")
            self.assertEqual(page.locator('h2:text-is("Menores pagamentos")').count(), 0)
            v = self._valores(page, "Maiores pagamentos")
            self.assertEqual(v, sorted(v, reverse=True))
            self.assertNotIn("ordem", self._query(page))
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_troca_para_menor_e_volta_para_maior(self):
        page, erros = self._abrir("/busca.html?p=0")
        try:
            maiores = self._valores(page, "Maiores pagamentos")
            resumo = page.locator("#res .card .big").inner_text()
            quem = page.locator('h2:text-is("Quem recebeu") + .lista-cards').inner_text()

            page.locator('#ordens .chip[data-ordem="menor"]').click()
            page.locator('h2:text-is("Menores pagamentos")').wait_for()
            self.assertEqual(self._ativo(page), ["menor"])
            self.assertEqual(self._query(page).get("ordem"), ["menor"])
            self.assertEqual(self._query(page).get("p"), ["0"])
            menores = self._valores(page, "Menores pagamentos")
            self.assertEqual(menores, sorted(menores))
            self.assertLessEqual(menores[0], maiores[-1])
            self.assertEqual(page.locator('h2:text-is("Maiores pagamentos")').count(), 0)
            self.assertEqual(page.locator("#res .card .big").inner_text(), resumo)
            self.assertEqual(page.locator('h2:text-is("Quem recebeu") + .lista-cards').inner_text(), quem)

            page.locator('#ordens .chip[data-ordem="maior"]').click()
            page.locator('h2:text-is("Maiores pagamentos")').wait_for()
            self.assertEqual(self._ativo(page), ["maior"])
            self.assertNotIn("ordem", self._query(page))
            self.assertEqual(self._valores(page, "Maiores pagamentos"), maiores)
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_recarregar_com_ordem_menor_restaura_estado(self):
        for caminho in ("/busca.html?p=0&ordem=menor", "/busca.html?q=merenda&ordem=menor"):
            page, erros = self._abrir(caminho)
            try:
                self.assertEqual(self._ativo(page), ["menor"], caminho)
                v = self._valores(page, "Menores pagamentos")
                self.assertEqual(v, sorted(v), caminho)
                self.assertEqual(self._query(page).get("ordem"), ["menor"], caminho)
                self.assertEqual(erros, [])
            finally:
                page.close()

    def test_ordem_invalida_cai_no_padrao(self):
        page, erros = self._abrir("/busca.html?p=0&ordem=xpto")
        try:
            self.assertEqual(self._ativo(page), ["maior"])
            self.assertNotIn("ordem", self._query(page))
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_ordem_sobrevive_a_tipo_pergunta_pronta_e_ano(self):
        page, erros = self._abrir("/busca.html?p=0&ordem=menor")
        try:
            page.locator('#tipos .chip[data-tipo="empresas"]').click()
            page.locator('#tipos .chip[aria-pressed="true"][data-tipo="empresas"]').wait_for()
            self.assertEqual(self._query(page).get("ordem"), ["menor"])
            self.assertEqual(self._query(page).get("tipo"), ["empresas"])
            self.assertEqual(self._ativo(page), ["menor"])

            page.locator('#prontas .chip[data-i="1"]').click()
            page.locator('#prontas .chip[data-i="1"][aria-pressed="true"]').wait_for()
            q = self._query(page)
            self.assertEqual((q.get("p"), q.get("ordem")), (["1"], ["menor"]))
            v = self._valores(page, "Menores pagamentos")
            self.assertEqual(v, sorted(v))

            outro = page.locator('.ano-seg:not([aria-current="true"])').first
            ano = outro.get_attribute("data-ano")
            outro.click()
            page.wait_for_url(re.compile("ano=" + ano))
            page.locator("#res .card, #res .vazio-busca").first.wait_for(timeout=15000)
            q = self._query(page)
            self.assertEqual(q.get("ordem"), ["menor"], page.url)
            self.assertEqual(self._ativo(page), ["menor"])
            self.assertEqual(erros, [])
        finally:
            page.close()

    def test_mobile_360_empilha_sem_overflow_e_desktop_lado_a_lado(self):
        page, erros = self._abrir("/busca.html?p=0&ordem=menor", largura=360, altura=800)
        try:
            self.assertFalse(page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"))
            tipos = page.locator("#tipos").bounding_box()
            ordens = page.locator("#ordens").bounding_box()
            self.assertGreater(ordens["y"], tipos["y"] + tipos["height"] - 1)
            self.assertLessEqual(ordens["x"] + ordens["width"], 360)
            for chip in page.locator("#ordens .chip").all():
                self.assertGreaterEqual(chip.bounding_box()["height"], 44)
            page.set_viewport_size({"width": 1280, "height": 800})
            tipos = page.locator("#tipos").bounding_box()
            ordens = page.locator("#ordens").bounding_box()
            self.assertGreater(ordens["x"], tipos["x"] + tipos["width"])
            self.assertAlmostEqual(ordens["y"], tipos["y"], delta=2)
            self.assertEqual(erros, [])
        finally:
            page.close()
