"""Pagamento com vários itens: contagem, título e eyebrow iguais em Python e JS."""
import json
import subprocess
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pipeline.regerar_titulos import corrigir, linhas_pagamento, objeto_do_pagamento
from pipeline.titulos import (
    carregar,
    n_itens_da_desc,
    olho_com_itens,
    titulo_conjunto,
    titulo_de_objeto,
    titulo_ia_de,
    titulo_limpo,
    titulo_multi_itens,
)
from testes.apoio import RAIZ, ler as ler_json

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

DOC_TECNOLOGIA = "HEADSET PARA ATENDIMENTO, CONFORME CARACTERÍSTICAS MÍNIMAS DESCRITAS NO ANEXO | MONITOR | NOBREAK TIPO III (+26 itens)"
LOC_MINAS = (
    "Locação de Motocicleta adaptado conforme Termo de Referencia | "
    "Locação de Caminhão guindaste adaptado conforme Termo de Referencia | "
    "Locação de Veículo blindado conforme Termo de Referencia (+26 itens)"
)

CASOS_N_ITENS = [
    ("", 0),
    ("Material de expediente", 1),
    ("A | B", 2),
    ("A | B | C", 3),
    (DOC_TECNOLOGIA, 29),
    (LOC_MINAS, 29),
    ("EXAME DE TGO (+264 itens)", 265),
    ("Parcelamento da dívida com o RPPS | FOLHA DE PAGAMENTO", 1),
    ("FOLHA DE PAGAMENTO", 0),
    ("A | | B", 2),
]


def _js(script, entrada):
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / "entrada.json"
        arquivo.write_text(json.dumps(entrada), encoding="utf-8")
        r = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            env={"ENTRADA": str(arquivo), "PATH": "/usr/local/bin:/usr/bin:/bin"},
        )
    if r.returncode != 0:
        raise AssertionError(r.stderr or r.stdout)
    return json.loads(r.stdout)


_LE = "import { readFileSync } from 'node:fs'; const casos = JSON.parse(readFileSync(process.env.ENTRADA, 'utf8'));"


def _descs_multi_2026():
    pag = ler_json(RAIZ / "data" / "anos" / "2026" / "pag.json")
    return pag, sorted({d for _, d in linhas_pagamento(pag) if n_itens_da_desc(d) > 1})


class ContagemDeItens(unittest.TestCase):
    def test_casos_conhecidos(self):
        for desc, esperado in CASOS_N_ITENS:
            with self.subTest(desc=desc[:40]):
                self.assertEqual(n_itens_da_desc(desc), esperado)

    def test_python_e_js_contam_igual(self):
        _, reais = _descs_multi_2026()
        casos = [d for d, _ in CASOS_N_ITENS] + reais
        js = _js(
            "import { nItensDaDesc } from './assets/lib.js';" + _LE +
            "console.log(JSON.stringify(casos.map(nItensDaDesc)));",
            casos,
        )
        self.assertEqual([n_itens_da_desc(d) for d in casos], js)

    def test_olho_python_e_js_iguais(self):
        casos = [["Tecnologia", d] for d, _ in CASOS_N_ITENS]
        js = _js(
            "import { olhoComItens } from './assets/lib.js';" + _LE +
            "console.log(JSON.stringify(casos.map(([o,d]) => olhoComItens(o,d))));",
            casos,
        )
        self.assertEqual([olho_com_itens(o, d) for o, d in casos], js)
        self.assertEqual(olho_com_itens("Tecnologia", DOC_TECNOLOGIA), "Tecnologia · 29 itens")
        self.assertEqual(olho_com_itens("Atenção alta", "A | B | C"), "Atenção alta · 3 itens")
        self.assertEqual(olho_com_itens("Tecnologia", "MONITOR"), "Tecnologia")


class TituloDeConjunto(unittest.TestCase):
    def test_python_e_js_dao_o_mesmo_titulo(self):
        _, reais = _descs_multi_2026()
        casos = [d for d, n in CASOS_N_ITENS if n > 1] + reais
        js = _js(
            "import { tituloConjunto } from './assets/lib.js';" + _LE +
            "console.log(JSON.stringify(casos.map(tituloConjunto)));",
            casos,
        )
        self.assertEqual([titulo_conjunto(d) for d in casos], js)

    def test_js_sem_titulo_gravado_trata_conjunto_como_conjunto(self):
        casos = [LOC_MINAS, DOC_TECNOLOGIA, "MONITOR"]
        js = _js(
            "import { tituloIa } from './assets/lib.js';" + _LE +
            "console.log(JSON.stringify(casos.map(d => tituloIa({}, true, 1, d))));",
            casos,
        )
        self.assertEqual(js[0], "Locação de vários itens")
        self.assertEqual(js[1], "Headset para atendimento e outros itens")
        self.assertEqual(js[2], "Monitor")
        self.assertEqual(js[:2], [titulo_ia_de(d) for d in casos[:2]])

    def test_titulo_nunca_finge_ser_um_item_so(self):
        _, reais = _descs_multi_2026()
        for desc in reais:
            titulo = titulo_conjunto(desc)
            self.assertLessEqual(len(titulo.split()), 6, titulo)
            self.assertRegex(titulo, r"(?:e outros|vários) itens$", desc[:80])

    def test_titulo_limpo_sem_ia_tambem_trata_conjunto(self):
        self.assertEqual(titulo_limpo(LOC_MINAS), "Locação de vários itens")
        self.assertEqual(titulo_limpo("Material de expediente"), "Material de expediente")


class TituloDoObjeto(unittest.TestCase):
    def test_tira_preambulo_de_edital(self):
        casos = {
            "CONTRATAÇÃO DE EMPRESA OU CONSÓRCIO DE EMPRESAS PARA LOCAÇÃO DE EQUIPAMENTOS ESTRUTURANTES DE TECNOLOGIA, ALÉM DA DISPONIBILIZAÇÃO":
                "Locação de equipamentos estruturantes de tecnologia",
            "REGISTRO DE PREÇOS PARA AQUISIÇÃO DE PLAYGROUND": "Aquisição de playground",
            "REGISTRO DE PREÇOS PARA PRESTAÇÃO DE SERVIÇOS DE MANUTENÇÃO E PEQUENOS REPAROS NO SISTEMA DE DRENAGEM URBANA":
                "Manutenção no sistema de drenagem urbana",
            "REGISTRO DE PREÇOS PARA AQUISIÇÃO DE KITS DE MATERIAIS ESCOLARES PARA ALUNOS DA REDE MUNICIPAL DE ENSINO":
                "Kits de materiais escolares para alunos",
            "REGISTRO DE PREÇOS PARA AQUISIÇÃO DE MATERIAIS DE ESCRITÓRIO": "Materiais de escritório",
            "Contratação, por inexigibilidade de licitação, para pagamento das taxas": "",
        }
        for objeto, esperado in casos.items():
            with self.subTest(objeto=objeto[:50]):
                self.assertEqual(titulo_de_objeto(objeto), esperado)

    def test_sem_objeto_usa_o_conjunto(self):
        self.assertEqual(titulo_multi_itens(LOC_MINAS, None), "Locação de vários itens")
        self.assertEqual(titulo_multi_itens(LOC_MINAS, ""), "Locação de vários itens")


class CasosReais2026(unittest.TestCase):
    """Os pagamentos que o Pablo apontou, no arquivo que o site lê."""

    @classmethod
    def setUpClass(cls):
        cls.mapa = carregar(RAIZ / "data" / "titulos_ia.json")["por_pagamento"]
        cls.pag = ler_json(RAIZ / "data" / "anos" / "2026" / "pag.json")
        cls.proc = ler_json(RAIZ / "data" / "proc.json")
        cls.desc = dict(linhas_pagamento(cls.pag))

    def test_doc_tecnologia_nao_vira_headset(self):
        self.assertEqual(n_itens_da_desc(self.desc[160845]), 29)
        self.assertEqual(self.mapa["160845"], "Locação de equipamentos estruturantes de tecnologia")

    def test_consorcio_lvf_nao_vira_cemiterio(self):
        self.assertEqual(n_itens_da_desc(self.desc[170700]), 3)
        self.assertEqual(self.mapa["170700"], "Serviços essenciais de limpeza urbana")

    def test_cerezzo_nao_vira_gira_carrossel(self):
        self.assertEqual(n_itens_da_desc(self.desc[180691]), 8)
        self.assertEqual(self.mapa["180691"], "Aquisição de playground")

    def test_engedrart_nao_vira_rodape(self):
        self.assertEqual(n_itens_da_desc(self.desc[180700]), 641)
        self.assertEqual(self.mapa["180700"], "Manutenção nos imóveis da educação")

    def test_talude_e_tr2(self):
        self.assertEqual(self.mapa["180807"], "Manutenção no sistema de drenagem urbana")
        self.assertEqual(self.mapa["176826"], "Manutenção no sistema de drenagem urbana")
        self.assertEqual(self.mapa["169128"], "Kits de materiais escolares para alunos")

    def test_loc_minas_sem_pncp_diz_que_sao_varios_itens(self):
        self.assertIsNone(objeto_do_pagamento(self.proc, 179288))
        self.assertEqual(n_itens_da_desc(self.desc[179288]), 29)
        self.assertEqual(self.mapa["179288"], "Locação de vários itens")

    def test_todo_pagamento_de_varios_itens_tem_titulo_do_conjunto(self):
        multi = [(pid, d) for pid, d in self.desc.items() if n_itens_da_desc(d) > 1]
        self.assertGreater(len(multi), 5000)
        for pid, desc in multi:
            titulo = self.mapa[str(pid)]
            self.assertLessEqual(len(titulo.split()), 6, titulo)
            primeiro = titulo_ia_de(desc.split(" | ")[0])
            if titulo == primeiro:
                self.assertTrue(
                    titulo_de_objeto(objeto_do_pagamento(self.proc, pid) or ""),
                    f"{pid}: título é só o primeiro item: {titulo}",
                )

    def test_arquivo_gravado_e_o_que_o_gerador_produz(self):
        novo, multi = corrigir(self.mapa, self.pag, self.proc)
        self.assertEqual(novo, self.mapa)
        self.assertGreater(multi, 5000)

    def test_pagamento_de_um_item_mantem_o_titulo_gravado(self):
        um = [pid for pid, d in self.desc.items() if n_itens_da_desc(d) == 1][:2000]
        self.assertTrue(all(str(pid) in self.mapa for pid in um))


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


class PaginaEstatica(unittest.TestCase):
    def test_gasto_estatico_mostra_n_itens_e_titulo_do_conjunto(self):
        html = (RAIZ / "gastos" / "170700.html").read_text(encoding="utf-8")
        self.assertIn('<p class="olho">Obras · 3 itens</p>', html)
        self.assertIn('<h1 class="display">Serviços essenciais de limpeza urbana</h1>', html)
        self.assertNotIn("Conservação de cemitérios</h1>", html)


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class NoNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}/"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _abrir(self, largura, caminho, espera):
        page = self.browser.new_page(viewport={"width": largura, "height": 800})
        self.addCleanup(page.close)
        page.goto(self.base + caminho)
        page.locator(espera).first.wait_for(timeout=15000)
        return page

    def test_card_largo_mostra_n_itens_no_olho(self):
        page = self._abrir(1280, "empresa.html?id=05373051000182", "#pags .ficha")
        card = page.locator("#pags .ficha").first
        self.assertEqual(card.locator(".olho").inner_text(), "Tecnologia · 29 itens")
        self.assertEqual(
            card.locator(".nome").inner_text(),
            "Locação de equipamentos estruturantes de tecnologia",
        )
        self.assertNotIn("headset", card.inner_text().lower())

    def test_card_estreito_mantem_n_itens_visivel(self):
        page = self._abrir(360, "empresa.html?id=05373051000182", "#pags .ficha")
        card = page.locator("#pags .ficha").first
        self.assertFalse(card.locator(".olho").is_visible())
        self.assertTrue(card.locator(".itens-compacto").is_visible())
        self.assertEqual(card.locator(".itens-compacto").inner_text(), "29 itens")
        self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_pagamento_fala_do_conjunto_e_nao_do_primeiro_item(self):
        page = self._abrir(1280, "pagamento.html?id=160845", "#h1 b")
        h1 = page.locator("#h1").inner_text()
        self.assertIn("locação de equipamentos estruturantes de tecnologia (29 itens)", h1)
        self.assertNotIn("headset", h1.lower())
        lista = page.locator("#porque").inner_text()
        self.assertIn("e mais 26 itens", lista)
        self.assertNotIn("(+26 itens)", lista)

    def test_pagamento_de_um_item_continua_igual(self):
        pag = ler_json(RAIZ / "data" / "anos" / "2026" / "pag.json")
        um = next(pid for pid, d in linhas_pagamento(pag) if n_itens_da_desc(d) == 1 and d.strip() and not d.startswith("FOLHA"))
        page = self._abrir(1280, f"pagamento.html?id={um}", "#h1")
        self.assertNotRegex(page.locator("#h1").inner_text(), r"\(\d+ itens\)")


if __name__ == "__main__":
    unittest.main()
