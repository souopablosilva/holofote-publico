"""Página de alerta, pedido de LAI e status. Sem rede."""
import json
import shutil
import tempfile
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pipeline.lai import PRAZO, pedido
from pipeline.paginas import gerar, pagamentos_relacionados, render_alerta
from pipeline.run import carregar_config, executar
from pipeline.status_alertas import ler

from testes.apoio import RAIZ, ler as ler_json

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

from testes.test_site import _verde


def _cfg(**extra):
    cfg = {
        "id": "vila",
        "nome": "Vila Teste",
        "exercicio": 2026,
        "portal": {"nome": "Portal de Vila Teste", "url": "https://exemplo.invalid/portal"},
        "lai": {"canal": "e-SIC de Vila Teste", "url": "https://exemplo.invalid/esic"},
    }
    cfg.update(extra)
    return cfg


def _alerta(**troca):
    base = {
        "id": "regra_inventada-9",
        "regra": "regra_inventada",
        "severidade": 80,
        "pagamento_id": 9,
        "pagamentos": [9, 10],
        "valor": 321036270,
        "data": 20260323,
        "doc": "05313061000122",
        "nome": "ESTELAR ILUMINACAO LTDA",
        "descricao": "Decoração natalina de teste",
        "porque": "Merece explicação: a descrição fala de decoração de Natal e o pagamento foi de R$ 3.210.362,70.",
        "camada": "cruzamento",
        "camadas": ["cruzamento", "regra"],
    }
    base.update(troca)
    return base


def _regras():
    return [
        {
            "id": "regra_inventada",
            "titulo": "Regra inventada",
            "explicacao": "Uma regra que a tela não conhece de antemão.",
            "camada": "cruzamento",
        },
        {
            "id": "objeto_chamativo",
            "titulo": "Objeto que chama atenção",
            "explicacao": "A descrição fala de festa, show ou decoração.",
            "camada": "regra",
        },
    ]


class PedidoLai(unittest.TestCase):
    def test_pedido_traz_os_fatos_e_o_prazo(self):
        alerta = _alerta()
        pag = {
            "id": 9,
            "proc": "33267/2025",
            "mod": "Pregão 168/2025",
            "org": "Departamento de Turismo",
            "desc": "Contratação de decoração natalina",
            "empenho": 4521,
        }
        texto = pedido(alerta, pag, _cfg())
        self.assertIn("Lei nº 12.527/2011", texto)
        self.assertIn("20 dias", texto)
        self.assertIn("prorrogáveis por mais 10", texto)
        self.assertIn(PRAZO, texto)
        self.assertIn("R$ 3.210.362,70", texto)
        self.assertIn("23/03/2026", texto)
        self.assertIn("33267/2025", texto)
        self.assertIn("4521", texto)
        self.assertIn("ESTELAR ILUMINACAO LTDA", texto)
        self.assertIn("05.313.061/0001-22", texto)
        self.assertIn("Vila Teste", texto)
        self.assertIn("https://exemplo.invalid/portal", texto)
        self.assertNotIn("fraude", texto.lower())
        self.assertNotIn("por morador", texto.lower())
        self.assertNotIn("e-mail", texto.lower())
        self.assertNotIn("seu cpf", texto.lower())

    def test_sem_empenho_o_pedido_pede_o_numero(self):
        texto = pedido(_alerta(), {"proc": "33267/2025"}, _cfg())
        self.assertIn("número do empenho", texto)
        self.assertIn("33267/2025", texto)
        self.assertNotIn("Empenho:", texto)


class StatusArquivo(unittest.TestCase):
    def test_status_desconhecido_falha(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "status-alertas.json"
            caminho.write_text(json.dumps({
                "versao": 1,
                "itens": [{"id": "regra-1", "status": "absolvido"}],
            }), encoding="utf-8")
            with self.assertRaises(ValueError):
                ler(caminho)

    def test_prefeitura_explicou_exige_fonte(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "status-alertas.json"
            caminho.write_text(json.dumps({
                "versao": 1,
                "itens": [{
                    "id": "regra-1",
                    "status": "prefeitura_explicou",
                    "data": "2026-12-14",
                    "nota": "Resposta publicada.",
                }],
            }), encoding="utf-8")
            with self.assertRaises(ValueError):
                ler(caminho)

    def test_em_aberto_e_o_padrao(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(ler(Path(tmp) / "nao-existe.json"), {})


class PaginaEstatica(unittest.TestCase):
    def _html(self, **status):
        alerta = _alerta()
        ctx = {
            "cfg": _cfg(),
            "regras": _regras(),
            "camadas": [{"id": "cruzamento", "titulo": "Cruzamento"}, {"id": "regra", "titulo": "Regra"}],
            "pag": {"id": 9, "proc": "33267/2025", "mod": "Pregão 168/2025", "desc": "Decoração natalina", "fav": alerta["nome"], "docId": alerta["doc"]},
            "irmaos": [],
            "status": {"status": "em_aberto", "data": "", "nota": "", "fonte": "", **status},
            "pedido": pedido(alerta, {"proc": "33267/2025"}, _cfg()),
        }
        return render_alerta(alerta, ctx)

    def test_regra_nova_entra_sem_modelo_proprio(self):
        html = self._html()
        self.assertIn("No holofote", html)
        self.assertIn("Este gasto", html)
        self.assertIn("Por que merece explicação", html)
        self.assertNotIn("pagamentos-ligados", html)
        self.assertIn('property="og:title"', html)
        self.assertIn('property="og:description"', html)
        self.assertIn('name="twitter:title"', html)
        self.assertIn('data-pagamento="9"', html)
        self.assertNotIn("data-alerta", html)
        self.assertNotIn("regra_inventada", html)
        self.assertNotIn("Página estável", html)
        self.assertNotIn("Camadas que dispararam", html)
        self.assertNotIn("fraude", html.lower())
        self.assertNotIn("por morador", html.lower())
        self.assertNotIn('type="email"', html)
        self.assertNotIn('type="password"', html)

    def test_selo_e_canal(self):
        html = self._html(status="descartado", data="2026-12-01", nota="Caso encerrado na origem.", fonte="")
        self.assertIn("Fora da lista", html)
        self.assertIn("Caso encerrado na origem.", html)
        self.assertIn("https://exemplo.invalid/esic", html)
        self.assertIn("e-SIC de Vila Teste", html)
        self.assertIn("20 dias", html)

    def test_sem_canal_ainda_gera_o_texto(self):
        alerta = _alerta()
        ctx = {
            "cfg": _cfg(lai={}),
            "regras": _regras(),
            "camadas": [],
            "pag": {},
            "irmaos": [],
            "status": {"status": "em_aberto"},
            "pedido": "pedido de teste",
        }
        html = render_alerta(alerta, ctx)
        self.assertIn("não está na configuração", html)
        self.assertIn("pedido de teste", html)
        self.assertNotIn("exemplo.invalid/esic", html)


class PagamentosLigados(unittest.TestCase):
    def _pag(self, **troca):
        base = {
            "id": 9,
            "data": 20260323,
            "desc": "Decoração natalina",
            "fav": "ESTELAR ILUMINACAO LTDA",
            "docId": "05313061000122",
            "bruto": 100000,
            "nat": "3.3.90.39.00",
            "area": "Cultura",
            "empenho": 4521,
            "proc": "33267/2025",
        }
        base.update(troca)
        return base

    def _ctx(self, pag, por_pagamento, **extra):
        alerta = _alerta(pagamento_id=pag["id"], pagamentos=[pag["id"]], valor=pag["bruto"])
        ctx = {
            "cfg": _cfg(),
            "regras": _regras(),
            "camadas": [],
            "pag": pag,
            "irmaos": [],
            "grupo": [alerta],
            "status": {"status": "em_aberto", "data": "", "nota": "", "fonte": ""},
            "pedido": "pedido",
            "por_pagamento": por_pagamento,
            "titulo_gasto": "Decoração natalina",
        }
        ctx.update(extra)
        return alerta, ctx

    def test_bloco_so_com_chave_compartilhada_de_contrato(self):
        atual = self._pag()
        irmao = self._pag(
            id=10, data=20260401, bruto=50000, empenho=4521, proc="33267/2025",
        )
        outro_alerta = self._pag(
            id=99, data=20260501, bruto=80000, docId="99999999000199",
            empenho=9999, proc="1/2020", desc="Outra coisa",
        )
        por = {p["id"]: p for p in (atual, irmao, outro_alerta)}
        rel = pagamentos_relacionados(atual, por)
        self.assertEqual(rel["modo"], "contrato")
        self.assertEqual([p["id"] for p in rel["outros"]], [10])
        self.assertEqual(rel["total_n"], 2)
        self.assertEqual(rel["total_bruto"], 150000)

        alerta, ctx = self._ctx(atual, por)
        html = render_alerta(alerta, ctx)
        self.assertIn("Outros pagamentos deste contrato", html)
        self.assertIn("Mesmo contrato: 2 pagamentos, R$ 1.500,00 no total.", html)
        self.assertIn('article class="ficha"', html)
        self.assertIn('class="go"', html)
        self.assertIn('class="seta"', html)
        self.assertIn("Ver pagamento", html)
        self.assertIn('aria-label="Ver pagamento:', html)
        self.assertIn('<span class="meta-emp">Estelar Iluminação LTDA</span>', html)
        self.assertIn('<span class="meta-data">01/04/2026</span>', html)
        self.assertNotIn("meta-sep", html)
        self.assertNotIn("pagamento 10", html)
        self.assertNotIn("pagamento 99", html)
        self.assertIn('href="pagamento.html?id=10&amp;de=holofote"', html)
        self.assertNotIn('href="pagamento.html?id=99', html)
        self.assertNotIn('class="ir"', html)
        self.assertNotIn("empenho", html.lower().split("pagamentos-ligados", 1)[-1][:400])

    def test_rotulo_empresa_quando_so_objeto_em_comum(self):
        atual = self._pag(empenho=1, proc="A/2026")
        irmao = self._pag(
            id=11, data=20260410, bruto=20000, empenho=2, proc="B/2026",
            desc="Decoração natalina",
        )
        por = {p["id"]: p for p in (atual, irmao)}
        rel = pagamentos_relacionados(atual, por)
        self.assertEqual(rel["modo"], "empresa")
        self.assertEqual([p["id"] for p in rel["outros"]], [11])

        alerta, ctx = self._ctx(atual, por)
        html = render_alerta(alerta, ctx)
        self.assertIn("Outros pagamentos desta empresa", html)
        self.assertIn("Mesma empresa e objeto: 2 pagamentos, R$ 1.200,00 no total.", html)
        self.assertNotIn("Outros pagamentos deste contrato", html)

    def test_bloco_oculto_sem_vinculo(self):
        atual = self._pag()
        estranho = self._pag(
            id=12, docId="11111111000111", empenho=9, proc="Z/2020",
            desc="Material de limpeza",
        )
        por = {p["id"]: p for p in (atual, estranho)}
        self.assertIsNone(pagamentos_relacionados(atual, por))
        alerta, ctx = self._ctx(atual, por)
        # Lista do alerta não basta: sem chave real o bloco some.
        alerta["pagamentos"] = [9, 12]
        ctx["grupo"] = [alerta]
        html = render_alerta(alerta, ctx)
        self.assertNotIn("pagamentos-ligados", html)
        self.assertNotIn("Outros pagamentos deste contrato", html)
        self.assertNotIn("Outros pagamentos desta empresa", html)
        self.assertNotIn("Pagamentos ligados", html)


class GeracaoNoDisco(unittest.TestCase):
    def test_grava_pagina_e_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "data").mkdir()
            (raiz / "municipios" / "vila").mkdir(parents=True)
            (raiz / "municipios" / "vila" / "status-alertas.json").write_text(json.dumps({
                "versao": 1,
                "itens": [{
                    "id": "regra_inventada-9",
                    "status": "confirmado",
                    "data": "2026-12-14",
                    "nota": "A nota pública confirma o problema.",
                }],
            }), encoding="utf-8")
            doc = {
                "faixas": {"alta": 70, "media": 45},
                "regras": _regras(),
                "camadas": [{"id": "cruzamento", "titulo": "Cruzamento"}],
                "itens": [_alerta()],
            }
            (raiz / "data" / "alertas.json").write_text(json.dumps(doc), encoding="utf-8")
            (raiz / "data" / "pag.json").write_text(json.dumps({
                "fields": ["id", "data", "desc", "proc", "fav", "docId"],
                "dicts": {
                    "desc": ["Decoração natalina"],
                    "proc": ["33267/2025"],
                    "fav": ["ESTELAR ILUMINACAO LTDA"],
                    "docId": ["05313061000122"],
                },
                "rows": [[9, 20260323, 0, 0, 0, 0]],
            }), encoding="utf-8")
            n = gerar(raiz, _cfg())
            self.assertEqual(n, 1)
            html = (raiz / "gastos" / "9.html").read_text(encoding="utf-8")
            self.assertIn('data-ano="2026"', html)
            self.assertIn("Explicação insuficiente", html)
            self.assertIn("33267/2025", html)
            self.assertIn("No holofote", html)
            self.assertNotIn("regra_inventada", html)
            redir = (raiz / "alertas" / "regra_inventada-9.html").read_text(encoding="utf-8")
            self.assertIn("gastos/9.html", redir)
            self.assertNotIn("regra_inventada", redir)
            status = ler_json(raiz / "data" / "status-alertas.json")
            self.assertEqual(status["itens"]["regra_inventada-9"]["status"], "confirmado")
            self.assertIn("Pedido em aberto", json.dumps(status["legenda"], ensure_ascii=False))
            (raiz / "alertas" / "velho.html").write_text("x", encoding="utf-8")
            (raiz / "gastos" / "velho.html").write_text("x", encoding="utf-8")
            gerar(raiz, _cfg())
            self.assertFalse((raiz / "alertas" / "velho.html").exists())
            self.assertFalse((raiz / "gastos" / "velho.html").exists())


class PaginaPublicada(unittest.TestCase):
    def test_decoracao_de_natal(self):
        html = (RAIZ / "gastos" / "163153.html").read_text(encoding="utf-8")
        self.assertIn('property="og:title"', html)
        self.assertIn('property="og:description"', html)
        self.assertIn("Decoração natalina", html)
        self.assertIn("R$ 3.210.362,70", html)
        self.assertIn("23 de março de 2026", html)
        self.assertIn("33267/2025", html)
        self.assertIn("163153", html)
        self.assertIn("Estelar Iluminação LTDA", html)
        self.assertIn("ESTELAR ILUMINACAO LTDA", html)
        self.assertIn("05.313.061/0001-22", html)
        self.assertIn("12.527", html)
        self.assertIn("20 dias", html)
        self.assertIn("prorrogáveis por mais 10", html)
        self.assertIn("https://www.paulinia.sp.gov.br/portal/sic", html)
        self.assertIn("Pedir explicação", html)
        self.assertIn("não pede nem guarda", html)
        self.assertIn("Por que merece explicação", html)
        self.assertNotIn("pagamentos-ligados", html)
        self.assertIn("análise da ia", html.lower())
        self.assertIn("tem por objeto", html.lower())
        self.assertIn("prefeitura pode esclarecer", html.lower())
        self.assertIn("DERIVAÇÃO DA REDE ELÉTRICA", html)
        self.assertIn("Ver descrição completa", html)
        self.assertIn("desc-toggle", html)
        self.assertIn("desc-texto", html)
        self.assertIn('data-pagamento="163153"', html)
        self.assertNotIn("<details>", html)
        self.assertNotIn("enfeite", html.lower())
        self.assertNotIn("não é uma conclusão", html.lower())
        self.assertNotIn("Camadas que dispararam", html)
        self.assertNotIn("severidade", html.lower())
        self.assertNotIn("por morador", html.lower())
        self.assertNotIn("fraude", html.lower())
        self.assertNotIn("irregularidade", html.lower())
        self.assertNotIn("Página estável", html)
        self.assertNotIn("objeto_chamativo", html)
        self.assertNotIn("ia_objeto", html)
        self.assertNotIn('type="email"', html)
        redir = (RAIZ / "alertas" / "objeto_chamativo-163153.html").read_text(encoding="utf-8")
        self.assertIn("gastos/163153.html", redir)
        self.assertNotIn("objeto_chamativo", redir)

    def test_lista_nao_grava_regra_no_html(self):
        tela = (RAIZ / "atencao.html").read_text(encoding="utf-8")
        self.assertIn("status-alertas.json", tela)
        self.assertIn("titulos_ia.json", tela)
        self.assertIn("gastos/", tela)
        self.assertNotIn("objeto_chamativo", tela)
        self.assertNotIn("id=\"camadas\"", tela)

    def test_html_gasto_sem_nome_interno_de_regra(self):
        from pipeline.alertas import CAMADA, REGRAS_TEXTO

        nomes = sorted(set(CAMADA) | set(REGRAS_TEXTO))
        pasta = RAIZ / "gastos"
        self.assertTrue(pasta.is_dir())
        for path in sorted(pasta.glob("*.html")):
            html = path.read_text(encoding="utf-8")
            with self.subTest(arquivo=path.name):
                self.assertNotIn("Página estável", html)
                self.assertNotIn("data-alerta", html)
                for nome in nomes:
                    self.assertNotIn(nome, html, f"{path.name} expõe a regra {nome}")

    def test_pagina_publicada_bate_com_o_gerador(self):
        cfg = carregar_config(RAIZ / "municipios" / "paulinia.json")
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "data").mkdir()
            for nome in ("alertas.json", "pag.json", "titulos_ia.json"):
                shutil.copy(RAIZ / "data" / nome, raiz / "data" / nome)
            mun = raiz / "municipios" / "paulinia"
            mun.mkdir(parents=True)
            shutil.copy(RAIZ / "municipios" / "paulinia" / "status-alertas.json", mun / "status-alertas.json")
            shutil.copy(RAIZ / "municipios" / "paulinia" / "pncp.json", mun / "pncp.json")
            gerar(raiz, cfg)
            gerado = (raiz / "gastos" / "163153.html").read_text(encoding="utf-8")
            publicado = (RAIZ / "gastos" / "163153.html").read_text(encoding="utf-8")
            self.assertEqual(publicado, gerado)
            redir_g = (raiz / "alertas" / "objeto_chamativo-163153.html").read_text(encoding="utf-8")
            redir_p = (RAIZ / "alertas" / "objeto_chamativo-163153.html").read_text(encoding="utf-8")
            self.assertEqual(redir_p, redir_g)


def _municipio_minimo():
    return {
        "id": "vila",
        "nome": "Vila Teste",
        "exercicio": 2026,
        "portal": {"nome": "Portal de Vila Teste", "url": "https://exemplo.invalid/portal"},
        "textos": {
            "titulo": "Holofote Público · Vila Teste",
            "marca": "Holofote Público",
            "marcaSufixo": "Vila Teste 2026",
            "disclaimer": "Projeto independente, não oficial",
            "rodape": "Dados de teste.",
        },
    }


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class TelaGenerica(unittest.TestCase):
    def test_regra_nova_e_status_nos_dois_viewports(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "data").mkdir()
            (raiz / "municipios" / "vila").mkdir(parents=True)
            (raiz / "municipios" / "vila" / "status-alertas.json").write_text(json.dumps({
                "versao": 1,
                "itens": [{
                    "id": "regra_inventada-9",
                    "status": "descartado",
                    "data": "2026-12-10",
                    "nota": "A pergunta foi respondida.",
                }],
            }), encoding="utf-8")
            (raiz / "data" / "novos.json").write_text(
                json.dumps({"atualizado_em": "2026-12-14", "rotulo": "14/12/2026", "ids": []}),
                encoding="utf-8",
            )
            (raiz / "data" / "titulos_ia.json").write_text(
                json.dumps({"habilitada": True, "por_pagamento": {"9": "Decoração natalina"}}),
                encoding="utf-8",
            )
            mun = _municipio_minimo()
            mun["ia"] = {"habilitada": True, "titulos": "data/titulos_ia.json"}
            (raiz / "data" / "municipio.json").write_text(json.dumps(mun), encoding="utf-8")
            (raiz / "data" / "alertas.json").write_text(json.dumps({
                "faixas": {"alta": 70, "media": 45},
                "regras": _regras(),
                "camadas": [{"id": "cruzamento", "titulo": "Cruzamento"}],
                "itens": [_alerta()],
            }), encoding="utf-8")
            (raiz / "data" / "pag.json").write_text(json.dumps({
                "fields": ["id", "data", "desc", "proc", "fav", "docId"],
                "dicts": {
                    "desc": ["Decoração natalina"],
                    "proc": ["99/2026"],
                    "fav": ["EMPRESA NOVA LTDA"],
                    "docId": ["11222333000181"],
                },
                "rows": [[9, 20260323, 0, 0, 0, 0]],
            }), encoding="utf-8")
            # o nome no alerta é o que a página mostra; o pagamento só completa processo
            gerar(raiz, _cfg())
            shutil.copy(RAIZ / "atencao.html", raiz / "atencao.html")
            shutil.copytree(RAIZ / "assets", raiz / "assets")

            class Handler(SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=str(raiz), **kwargs)

                def log_message(self, fmt, *args):
                    return

            httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            porta = httpd.server_address[1]
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            play = sync_playwright().start()
            browser = play.chromium.launch(headless=True)
            try:
                for largura in (390, 1440):
                    page = browser.new_page(viewport={"width": largura, "height": 844})
                    erros = []
                    page.on("pageerror", lambda exc: erros.append(str(exc)))
                    page.on("console", lambda msg: erros.append(msg.text) if msg.type == "error" else None)
                    base = f"http://127.0.0.1:{porta}"
                    page.goto(base + "/atencao.html", wait_until="networkidle")
                    page.locator("h1.display", has_text="No holofote").wait_for(timeout=10000)
                    page.get_by_text("Gastos que merecem explicação").first.wait_for(timeout=5000)
                    page.get_by_text("Estelar Iluminação LTDA").first.wait_for(timeout=5000)
                    page.get_by_text("Fora da lista").first.wait_for(timeout=5000)
                    # No fixture só há atenção alta; nível média zera a lista.
                    if largura < 760:
                        page.locator("#abrirFiltro").click()
                        page.locator("#nivelFiltroMovel").select_option("media")
                        page.locator("#aplicarFiltro").click()
                    else:
                        page.locator("#chipNivel").click()
                        page.locator("#popNivel button.opt[data-v='media']").click()
                    page.get_by_text("Nenhum gasto com esses filtros").wait_for(timeout=5000)
                    page.locator("#limparVazio").click()
                    page.get_by_text("Estelar Iluminação LTDA").first.wait_for(timeout=5000)
                    page.goto(base + "/gastos/9.html", wait_until="networkidle")
                    page.get_by_text("Pedir explicação").first.wait_for(timeout=10000)
                    page.get_by_text("Por que merece explicação").first.wait_for(timeout=5000)
                    self.assertIn("99/2026", page.locator("#pedido").input_value())
                    page.locator("#copiar").click()
                    page.locator("#aviso-copia").wait_for(timeout=5000)
                    page.locator("#compartilhar").click()
                    page.locator("#aviso-link").wait_for(timeout=5000)
                    self.assertEqual(erros, [], erros)
                    verdes = page.evaluate(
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
                          return achou.join('\\n');
                        }"""
                    )
                    import re
                    cores = set(re.findall(r"#[0-9a-fA-F]{6}", verdes))
                    cores.update(re.findall(r"rgba?\([^)]*\)", verdes))
                    self.assertEqual([c for c in cores if _verde(c)], [])
                    page.close()
            finally:
                browser.close()
                play.stop()
                httpd.shutdown()
                httpd.server_close()


class PipelineGeraStatus(unittest.TestCase):
    def test_fixture_nao_quebra(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            csv = pasta / "pagamentos.csv"
            csv.write_text(
                "id,data,valor,descontos,liquido,documento,nome,descricao,funcao,subfuncao,orgao,natureza,elemento,fonte,modalidade,processo,empenho,exercicio,programa,acao,tipo,banco\n"
                "1,2026-01-15,1000.00,0,1000.00,11222333000181,Mercearia,Merenda,Educação,Alimentação,Secretaria,339030,,01,Pregão,1/2026,10,2026,Ensino,Merenda,orcamentaria,\n",
                encoding="utf-8",
            )
            cfg = {
                "id": "vila",
                "nome": "Vila Teste",
                "uf": "SP",
                "exercicio": 2026,
                "populacao": 1000,
                "documentos": {"prefeitura": "00000000000191", "folha": ["00000000000191"], "previdencia": []},
                "portal": {"nome": "Portal", "url": "https://exemplo.invalid"},
                "fonte": {"tipo": "csv", "arquivo": str(csv)},
                "cnpj": {"habilitado": False},
                "ia": {"habilitada": False},
                "textos": {"marca": "Holofote Público", "marca_sufixo": "Vila", "disclaimer": "Teste", "rodape": "Teste de {nome}."},
            }
            executar(cfg, pasta)
            self.assertTrue((pasta / "data" / "status-alertas.json").is_file())


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class DescricaoCompletaToggle(unittest.TestCase):
    """'Ver descrição completa' só aparece quando há texto escondido, e abre/fecha."""

    @classmethod
    def setUpClass(cls):
        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(RAIZ), **kwargs)

            def log_message(self, fmt, *args):
                return

        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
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

    def _abrir(self, pid, largura):
        page = self.browser.new_page(viewport={"width": largura, "height": 800})
        page.goto(f"{self.base}/gastos/{pid}.html", wait_until="networkidle")
        page.locator(".desc-texto").wait_for(timeout=15000)
        page.evaluate("document.fonts.ready")
        return page

    @staticmethod
    def _medida(page):
        return page.evaluate(
            """() => { const t = document.querySelector('.desc-texto');
                 const b = document.querySelector('.desc-toggle');
                 return {altura: t.getBoundingClientRect().height,
                         cortado: t.scrollHeight > t.clientHeight + 1,
                         botaoVisivel: !!b && !b.hidden && b.getBoundingClientRect().height > 0,
                         expandido: b && b.getAttribute('aria-expanded'),
                         rotulo: b && b.textContent.trim()}; }"""
        )

    def _ciclo(self, page):
        antes = self._medida(page)
        self.assertTrue(antes["botaoVisivel"])
        self.assertTrue(antes["cortado"], "a prévia deveria esconder parte do texto")
        self.assertEqual(antes["expandido"], "false")
        self.assertEqual(antes["rotulo"], "Ver descrição completa")

        page.click(".desc-toggle")
        aberto = self._medida(page)
        self.assertGreater(aberto["altura"], antes["altura"] + 1, "o texto não expandiu")
        self.assertFalse(aberto["cortado"], "ainda há texto escondido depois de abrir")
        self.assertEqual(aberto["expandido"], "true")
        self.assertEqual(aberto["rotulo"], "Ver menos")
        fim = page.locator(".desc-texto").text_content().strip()[-20:]
        self.assertTrue(page.locator(".desc-texto").is_visible())
        self.assertTrue(fim)

        page.click(".desc-toggle")
        fechado = self._medida(page)
        self.assertAlmostEqual(fechado["altura"], antes["altura"], delta=1)
        self.assertTrue(fechado["cortado"])
        self.assertEqual(fechado["expandido"], "false")
        self.assertEqual(fechado["rotulo"], "Ver descrição completa")

    def test_descricao_longa_abre_e_fecha_no_desktop(self):
        page = self._abrir("160851", 1280)
        try:
            self._ciclo(page)
        finally:
            page.close()

    def test_descricao_longa_abre_e_fecha_no_celular(self):
        page = self._abrir("188518", 360)
        try:
            self._ciclo(page)
        finally:
            page.close()

    def test_botao_some_quando_texto_inteiro_ja_aparece(self):
        # Texto único de ~230 caracteres: em 1280 px cabe nas 3 linhas da prévia.
        page = self._abrir("188518", 1280)
        try:
            m = self._medida(page)
            self.assertFalse(m["cortado"])
            self.assertFalse(m["botaoVisivel"], "botão enganoso: não há texto além do visível")
        finally:
            page.close()

    def test_botao_acompanha_a_largura_da_tela(self):
        page = self._abrir("188518", 1280)
        try:
            self.assertFalse(self._medida(page)["botaoVisivel"])
            page.set_viewport_size({"width": 360, "height": 800})
            page.wait_for_function(
                "() => { const b = document.querySelector('.desc-toggle'); return b && !b.hidden; }",
                timeout=5000,
            )
            self._ciclo(page)
        finally:
            page.close()
