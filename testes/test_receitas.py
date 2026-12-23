"""Contrato da arrecadação em serie.json, saldo e a tela Comparar anos."""
import json
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pipeline.receitas import agregar_visao, comparativo_de, erros_receitas
from pipeline.run import executar

from testes.apoio import RAIZ, ler
from testes.test_pipeline import _config_fixture, _csv_fixture

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "receita-analitica-mini.json"
LARGURAS = ((360, 800), (768, 1024), (1280, 800))


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


class AgregaReceita(unittest.TestCase):
    def setUp(self):
        self.cfg = {"exercicio": 2026, "portal": {"nome": "Portal de Teste"}}
        self.valores = json.loads(FIXTURE.read_text(encoding="utf-8"))["Valores"]

    def test_soma_orcamentaria_ignora_extra_e_respeita_estorno(self):
        rec = agregar_visao(self.valores, 2026, self.cfg, corte_gasto=20261210)
        # 1000 + 200 + 50 - 30 + 10 = 1230 reais
        self.assertEqual(rec["arrecadado"], 123000)
        self.assertEqual(rec["previsto"], 580000)
        self.assertEqual(rec["inicio"], 20260102)
        self.assertEqual(rec["fim"], 20261217)
        self.assertTrue(rec["parcial"])
        self.assertEqual(rec["arrecadado_no_corte"], 117000)
        self.assertNotIn("999", str(rec["arrecadado"]))

    def test_saldo_usa_o_mesmo_corte_do_gasto(self):
        rec = agregar_visao(self.valores, 2026, self.cfg, corte_gasto=20261210)
        totais = [{"ano": 2026, "orc": 100000, "fim": 20261210, "parcial": True, "fonte": "gasto"}]
        linha = comparativo_de(totais, [rec])[0]
        self.assertFalse(linha["alinhado"])
        self.assertEqual(linha["arrecadado"], 123000)
        self.assertEqual(linha["arrecadado_no_corte"], 117000)
        self.assertEqual(linha["saldo"], 17000)

    def test_esperado_diferente_falha(self):
        rec = agregar_visao(self.valores, 2026, self.cfg)
        cfg = {"esperado": {"receitas": {"2026": {"arrecadado_centavos": 1}}}}
        erros = erros_receitas([rec], cfg)
        self.assertTrue(any("arrecadado" in e for e in erros))

    def test_csv_sem_receita_publica_estado_ausente(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            executar(_config_fixture(pasta, _csv_fixture(pasta)), pasta)
            serie = json.loads((pasta / "data" / "serie.json").read_text(encoding="utf-8"))
            self.assertTrue(serie["totais"])
            self.assertTrue(serie["receitas"])
            self.assertTrue(all(r.get("disponivel") is False for r in serie["receitas"]))
            self.assertTrue(all(c.get("disponivel") is False for c in serie["comparativo"]))

    def test_smarapd_le_receita_do_cache_sem_rede(self):
        import tempfile
        from pipeline.adaptadores.smarapd import receitas as receitas_smarapd

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            cache = pasta / "cache" / "vila-smar"
            cache.mkdir(parents=True)
            bruto = FIXTURE.read_text(encoding="utf-8")
            (cache / "receitas-2026.json").write_text(bruto, encoding="utf-8")
            cfg = {
                "id": "vila-smar",
                "exercicio": 2026,
                "portal": {"nome": "Portal de Teste"},
                "fonte": {"tipo": "smarapd", "url": "https://exemplo.invalid"},
            }
            saida = receitas_smarapd(cfg, pasta)
            self.assertEqual(len(saida), 1)
            self.assertEqual(saida[0]["arrecadado"], 123000)


class SeriePublicada(unittest.TestCase):
    def test_paulinia_receitas_batem_com_esperado(self):
        cfg = ler(RAIZ / "municipios" / "paulinia.json")
        serie = ler(RAIZ / "data" / "serie.json")
        self.assertEqual([r["ano"] for r in serie["receitas"]], cfg["exercicios"])
        esperado = cfg["esperado"]["receitas"]
        gastos = {t["ano"]: t for t in serie["totais"]}
        erros = erros_receitas(serie["receitas"], cfg)
        self.assertEqual(erros, [], "\n".join(erros))
        for rec in serie["receitas"]:
            bloco = esperado[str(rec["ano"])]
            self.assertTrue(rec["disponivel"])
            self.assertEqual(rec["fonte"], bloco["fonte"])
        linha_2026 = next(c for c in serie["comparativo"] if c["ano"] == 2026)
        self.assertTrue(linha_2026["parcial"])
        self.assertFalse(linha_2026["alinhado"])
        self.assertEqual(linha_2026["corte_gasto"], gastos[2026]["fim"])
        self.assertGreater(linha_2026["corte_receita"], linha_2026["corte_gasto"])
        self.assertEqual(linha_2026["saldo"], linha_2026["arrecadado_no_corte"] - linha_2026["gasto"])
        self.assertLess(linha_2026["arrecadado_no_corte"], linha_2026["arrecadado"])


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class TelaComparativo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.porta = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.porta}"

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _abrir(self, largura, altura, serie_mut=None):
        page = self.browser.new_page(viewport={"width": largura, "height": altura})
        erros = []
        page.on("pageerror", lambda exc: erros.append(str(exc)))
        if serie_mut:
            def _rota(route):
                resposta = route.fetch()
                doc = resposta.json()
                serie_mut(doc)
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps(doc),
                )
            page.route("**/data/serie.json", _rota)
        page.goto(self.base + "/tendencia.html", wait_until="networkidle")
        page.get_by_text("Arrecadação e gastos").first.wait_for(timeout=15000)
        return page, erros

    def test_bloco_e_layout_nas_tres_larguras(self):
        falhas = []
        for largura, altura in LARGURAS:
            page, erros = self._abrir(largura, altura)
            try:
                page.locator("#chartCmp").wait_for(timeout=10000)
                texto = page.locator("#cmp").inner_text()
                self.assertIn("Arrecadado é o dinheiro que entrou", texto)
                self.assertIn("2026", texto)
                self.assertIn("até agora", texto.lower())
                self.assertIn("mesmo dia do último pagamento", texto)
                if largura < 1100:
                    self.assertTrue(page.locator("#cmpCards .cmp-ano").count() >= 6)
                    self.assertFalse(page.locator(".cmp-tabela").is_visible())
                else:
                    self.assertTrue(page.locator(".cmp-tabela").is_visible())
                overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                if overflow > 1:
                    falhas.append(f"{largura}px: rolagem horizontal de {overflow}px")
                margem = page.evaluate(
                    """() => {
                      const main = document.getElementById('main');
                      const cs = getComputedStyle(main);
                      return { left: parseFloat(cs.paddingLeft), right: parseFloat(cs.paddingRight) };
                    }"""
                )
                if margem["left"] < 16 or margem["right"] < 16:
                    falhas.append(f"{largura}px: margem {margem}")
                if erros:
                    falhas.append(f"{largura}px: {erros}")
                caixa = page.locator("#chartCmp").bounding_box()
                if not caixa or caixa["width"] < 200:
                    falhas.append(f"{largura}px: gráfico estreito {caixa}")
                quebrados = page.evaluate(
                    """() => {
                      const ruins = [];
                      document.querySelectorAll('.dinheiro').forEach(el => {
                        const cs = getComputedStyle(el);
                        if (cs.display === 'none' || cs.visibility === 'hidden') return;
                        if (!el.getClientRects().length) return;
                        if (cs.whiteSpace !== 'nowrap') ruins.push(el.textContent + ' sem nowrap');
                        const faixa = document.createRange();
                        faixa.selectNodeContents(el);
                        const topos = new Set([...faixa.getClientRects()].map(r => Math.round(r.top)));
                        if (topos.size > 1) ruins.push(el.textContent + ' em ' + topos.size + ' linhas');
                        if (el.scrollWidth > el.clientWidth + 1) {
                          ruins.push(el.textContent + ' estourou a largura');
                        }
                      });
                      return ruins;
                    }"""
                )
                if quebrados:
                    falhas.append(f"{largura}px: valor monetário quebrado: {quebrados}")
                titulo = page.locator("#cmpTitulo")
                titulo.scroll_into_view_if_needed()
                corte = page.evaluate(
                    """() => {
                      const t = document.getElementById('cmpTitulo').getBoundingClientRect();
                      const topo = document.querySelector('.top').getBoundingClientRect();
                      return { tituloTop: t.top, headerBottom: topo.bottom, tituloBottom: t.bottom };
                    }"""
                )
                if corte["tituloTop"] < corte["headerBottom"] - 1:
                    falhas.append(f"{largura}px: título cortado pelo cabeçalho {corte}")
            finally:
                page.close()
        self.assertFalse(falhas, "\n".join(falhas))

    def test_sem_receitas_mostra_estado_indisponivel(self):
        def _limpar(doc):
            doc.pop("receitas", None)
            doc.pop("comparativo", None)

        page, erros = self._abrir(360, 800, serie_mut=_limpar)
        try:
            page.locator("#cmpAusente").wait_for(timeout=10000)
            texto = page.locator("#cmpAusente").inner_text()
            self.assertIn("Arrecadação indisponível", texto)
            self.assertEqual(page.locator("#chartCmp").count(), 0)
            self.assertEqual(erros, [])
            overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            self.assertLessEqual(overflow, 1)
        finally:
            page.close()


class ReceitaAnoAberto(unittest.TestCase):
    CFG = {
        "exercicio": 2026,
        "esperado": {"receitas": {
            "2025": {"arrecadado_centavos": 1000, "previsto_centavos": 1200, "inicio": 20250101, "fim": 20251231},
            "2026": {"arrecadado_centavos": 800, "previsto_centavos": 1500, "inicio": 20260102, "fim": 20261217},
        }},
    }

    @staticmethod
    def _rec(ano, arrecadado, previsto, inicio, fim):
        return {"ano": ano, "disponivel": True, "arrecadado": arrecadado, "previsto": previsto,
                "inicio": inicio, "fim": fim}

    def _base(self):
        return [self._rec(2025, 1000, 1200, 20250101, 20251231), self._rec(2026, 800, 1500, 20260102, 20261217)]

    def test_aberto_igual_e_crescimento_passam(self):
        self.assertEqual(erros_receitas(self._base(), self.CFG), [])
        cresceu = self._base()
        cresceu[1].update(arrecadado=900, fim=20261223)
        self.assertEqual(erros_receitas(cresceu, self.CFG), [])

    def test_aberto_regressao_falha(self):
        caiu = self._base()
        caiu[1].update(arrecadado=700, fim=20261210)
        erros = erros_receitas(caiu, self.CFG)
        self.assertIn("2026 arrecadado: 700 (mínimo 800)", erros)
        self.assertIn("2026 receita fim: 20261210 (mínimo 20261217)", erros)

    def test_aberto_previsto_continua_exato(self):
        mudou = self._base()
        mudou[1]["previsto"] = 1600
        self.assertEqual(erros_receitas(mudou, self.CFG), ["2026 previsto: 1600 (esperado 1500)"])

    def test_fechado_continua_exato(self):
        mudou = self._base()
        mudou[0]["arrecadado"] = 1100
        self.assertEqual(erros_receitas(mudou, self.CFG), ["2025 arrecadado: 1100 (esperado 1000)"])
