"""Layout em todas as páginas alcançáveis a partir da home.

Parte de index.html, segue links internos (incluindo home-a-historia.html,
home-c-sua-parte.html e páginas geradas em gastos/) e confere em 360, 768 e 1280 px:
- nenhum .card visível mais estreito que o mínimo legível (200 px);
- sem rolagem horizontal;
- sem erro de JavaScript (pageerror);
- em 360 px, títulos e blocos de texto principais dentro de <main> ficam
  a pelo menos 12 px das bordas esquerda e direita da viewport.

Justificativa do mínimo de 200 px:
Cada .card tem padding lateral (16 px + 16 px = 32 px) e conteúdo de leitura
(título, valor ou texto corrido). Mesmo no menor viewport (360 px, .wrap = 328 px)
ou em grades multi-coluna (minmax(min(100%, 300px), 1fr)), um card legível ocupa
ao menos 200 px; valores muito abaixo disso (como 34 px quando container-type:
inline-size colapsa um flex item) indicam quebra de layout.

Justificativa da margem lateral de 12 px em 360 px:
.wrap usa padding horizontal de 16 px (--s-4). Títulos e parágrafos principais
dentro de <main> devem respeitar essa faixa; 12 px é o piso da invariante
(entre 12 e 16 px) para não colar o texto em x=0 ou x=360.
"""
from collections import deque
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from testes.apoio import RAIZ

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

LARGURAS = (360, 768, 1280)
MIN_CARD_PX = 200
MIN_MARGEM_PX = 12
LARGURA_MARGEM_PX = 360
SELETOR_TEXTO_PRINCIPAL = (
    "main h1, main h2, main h3, main p, main .eyebrow, main .lead, "
    "main .olho, main .display, main .anc"
)
MAX_AMOSTRAS_POR_ROTA = {
    "/area.html": 1,
    "/empresa.html": 1,
    "/pagamento.html": 1,
    "/busca.html": 1,
    "/gastos/": 2,
}


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(RAIZ), **kwargs)

    def log_message(self, fmt, *args):
        return


def _chave_rota(caminho):
    if caminho.startswith("/gastos/"):
        return "/gastos/"
    return caminho


@unittest.skipUnless(sync_playwright, "playwright não instalado")
class LayoutPaginasAlcancaveis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.porta = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch(headless=True)
        cls.base = f"http://127.0.0.1:{cls.porta}"
        cls.paginas = cls._descobrir_paginas()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    @classmethod
    def _descobrir_paginas(cls):
        page = cls.browser.new_page(viewport={"width": 1280, "height": 900})
        fila = deque(["/index.html"])
        visitados = set()
        contagem_rota = {}
        descobertas = []

        while fila:
            alvo = fila.popleft()
            if alvo in visitados:
                continue
            p = urlparse(alvo)
            chave = _chave_rota(p.path)
            limite = MAX_AMOSTRAS_POR_ROTA.get(chave)
            if limite is not None and contagem_rota.get(chave, 0) >= limite:
                continue
            visitados.add(alvo)
            contagem_rota[chave] = contagem_rota.get(chave, 0) + 1
            descobertas.append(alvo)

            resp = page.goto(cls.base + alvo, wait_until="networkidle")
            if not resp or resp.status >= 400:
                continue
            page.wait_for_timeout(120)
            links = page.evaluate(
                """() => [...document.querySelectorAll('a[href]')].map(a => a.href)"""
            )
            for full in links:
                u = urlparse(full)
                if u.netloc != urlparse(cls.base).netloc:
                    continue
                if not u.path.endswith(".html"):
                    continue
                if u.path.startswith("/mockups/") or u.path.startswith("/docs/"):
                    continue
                # Mantém crawl no ano atual para foco em cobertura de rotas distintas
                if "ano=" in u.query:
                    continue
                rel = u.path + (f"?{u.query}" if u.query else "")
                if rel not in visitados:
                    fila.append(rel)

        page.close()
        return descobertas

    def test_descobriu_paginas_esquecidas_e_gastos(self):
        caminhos = {urlparse(u).path for u in self.paginas}
        self.assertIn("/index.html", caminhos)
        self.assertIn("/home-a-historia.html", caminhos)
        self.assertIn("/home-c-sua-parte.html", caminhos)
        self.assertTrue(
            any(c.startswith("/gastos/") for c in caminhos),
            f"Nenhuma página de gastos/ foi alcançada a partir da home: {sorted(caminhos)}",
        )

    def test_layout_todas_paginas_alcancaveis(self):
        falhas = []
        for largura in LARGURAS:
            page = self.browser.new_page(viewport={"width": largura, "height": 900})
            for alvo in self.paginas:
                erros = []
                on_err = lambda e, acc=erros: acc.append(str(e))
                page.on("pageerror", on_err)
                try:
                    resp = page.goto(self.base + alvo, wait_until="networkidle")
                    page.wait_for_timeout(150)
                    if not resp or resp.status != 200:
                        falhas.append(f"[{largura}px] {alvo}: HTTP {resp.status if resp else 'sem resposta'}")
                        continue
                    if erros:
                        falhas.append(f"[{largura}px] {alvo}: pageerror: {erros}")

                    medicao = page.evaluate(
                        """() => {
                          const overflow = document.documentElement.scrollWidth - window.innerWidth;
                          const cardsEstreitos = [];
                          document.querySelectorAll('.card').forEach(el => {
                            const cs = getComputedStyle(el);
                            if (cs.display === 'none' || cs.visibility === 'hidden') return;
                            const r = el.getBoundingClientRect();
                            if (r.width === 0 && r.height === 0) return;
                            if (r.width < """ + str(MIN_CARD_PX) + """) {
                              cardsEstreitos.push({
                                w: Math.round(r.width),
                                h: Math.round(r.height),
                                cls: el.className,
                                id: el.id || '',
                                txt: (el.textContent || '').trim().slice(0, 60),
                              });
                            }
                          });
                          return { overflow, cardsEstreitos };
                        }"""
                    )
                    if medicao["overflow"] > 1:
                        falhas.append(
                            f"[{largura}px] {alvo}: rolagem horizontal de {medicao['overflow']}px"
                        )
                    if medicao["cardsEstreitos"]:
                        falhas.append(
                            f"[{largura}px] {alvo}: .card visível < {MIN_CARD_PX}px: {medicao['cardsEstreitos']}"
                        )
                finally:
                    page.remove_listener("pageerror", on_err)
            page.close()

        self.assertFalse(falhas, "Falhas de layout nas páginas alcançáveis:\n" + "\n".join(falhas))

    def test_margem_lateral_textos_principais_360(self):
        falhas = []
        page = self.browser.new_page(
            viewport={"width": LARGURA_MARGEM_PX, "height": 900}
        )
        try:
            for alvo in self.paginas:
                resp = page.goto(self.base + alvo, wait_until="networkidle")
                page.wait_for_timeout(150)
                if not resp or resp.status != 200:
                    falhas.append(
                        f"[{LARGURA_MARGEM_PX}px] {alvo}: HTTP {resp.status if resp else 'sem resposta'}"
                    )
                    continue
                apertados = page.evaluate(
                    """({minMargem, seletor}) => {
                      const vw = window.innerWidth;
                      const saida = [];
                      document.querySelectorAll(seletor).forEach(el => {
                        if (el.closest('[hidden]')) return;
                        const cs = getComputedStyle(el);
                        if (cs.display === 'none' || cs.visibility === 'hidden') return;
                        const txt = (el.textContent || '').trim();
                        if (!txt) return;
                        const r = el.getBoundingClientRect();
                        if (r.width < 1 || r.height < 1) return;
                        const esquerda = r.left;
                        const direita = vw - r.right;
                        if (esquerda < minMargem || direita < minMargem || r.left <= 0 || r.right >= vw) {
                          saida.push({
                            tag: el.tagName.toLowerCase(),
                            cls: el.className || '',
                            id: el.id || '',
                            left: Math.round(r.left * 10) / 10,
                            right: Math.round(r.right * 10) / 10,
                            txt: txt.slice(0, 60),
                          });
                        }
                      });
                      return saida;
                    }""",
                    {"minMargem": MIN_MARGEM_PX, "seletor": SELETOR_TEXTO_PRINCIPAL},
                )
                if apertados:
                    falhas.append(
                        f"[{LARGURA_MARGEM_PX}px] {alvo}: texto principal a menos de {MIN_MARGEM_PX}px da borda: {apertados}"
                    )
        finally:
            page.close()

        self.assertFalse(
            falhas,
            "Margem lateral insuficiente nas páginas alcançáveis:\n" + "\n".join(falhas),
        )


if __name__ == "__main__":
    unittest.main()
