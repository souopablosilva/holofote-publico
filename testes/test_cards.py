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
                    page.locator(".ficha").first.wait_for(timeout=15000)
                    hol = page.evaluate(
                        """() => {
                          const cards = [...document.querySelectorAll('#alertas .ficha')].slice(0, 4);
                          const gapEntre = (a, b) => Math.round(b.getBoundingClientRect().top - a.getBoundingClientRect().bottom);
                          return cards.map(c => {
                            const go = c.querySelector('a.go');
                            const preco = c.querySelector('.preco');
                            const olho = c.querySelector('.olho');
                            const nome = c.querySelector('.nome');
                            const meta = c.querySelector('.meta');
                            const gcs = getComputedStyle(go);
                            const pcs = getComputedStyle(preco);
                            const ocs = getComputedStyle(olho);
                            return {
                              wrap: preco.getBoundingClientRect().height > parseFloat(pcs.lineHeight) * 1.35 + 2,
                              olhoNome: gapEntre(olho, nome),
                              nomePreco: gapEntre(nome, preco),
                              precoMeta: gapEntre(preco, meta),
                              metaGo: gapEntre(meta, go),
                              goSize: gcs.fontSize,
                              goWeight: gcs.fontWeight,
                              goColor: gcs.color,
                              seta: !!go.querySelector('svg.seta'),
                              links: c.querySelectorAll('a').length,
                              aria: go.getAttribute('aria-label') || '',
                              olhoSize: ocs.fontSize,
                              olhoColor: ocs.color,
                              metaTxt: (meta && meta.textContent) || '',
                              olhoTxt: (olho && olho.textContent) || '',
                              cardMode: getComputedStyle(c).display,
                            };
                          });
                        }"""
                    )
                    self.assertGreater(len(hol), 0)
                    for h in hol:
                        if h["cardMode"] == "grid":
                            continue  # anatomia de linha (contêiner estreito)
                        self.assertFalse(h["wrap"], f"preço quebrou no holofote em {largura}px")
                        self.assertEqual(h["olhoNome"], 8, f"olho→nome ≠ 8px: {h}")
                        # 1 col: 8px título→valor; 2+ cols: 12px (com reserva de 2 linhas).
                        esperado_nome_preco = 8 if largura < 616 else 12
                        self.assertEqual(
                            h["nomePreco"],
                            esperado_nome_preco,
                            f"nome→preço ≠ {esperado_nome_preco}px em {largura}px: {h}",
                        )
                        self.assertEqual(h["precoMeta"], 4, f"preço→meta ≠ 4px: {h}")
                        # Corpo flex:1 empurra o rodapé; o vão mínimo é 16px e cresce para alinhar a linha.
                        self.assertGreaterEqual(h["metaGo"], 16, f"meta→go < 16px: {h}")
                        self.assertEqual(h["goSize"], "16px")
                        self.assertIn(h["goWeight"], ("600", "bold"))
                        self.assertTrue(h["seta"], "faltou a seta SVG no rodapé")
                        self.assertEqual(h["links"], 1, "card deve ter um único link")
                        self.assertTrue(h["aria"].startswith("Ver gasto: "), h["aria"])
                        self.assertNotIn("atenção", (h.get("metaTxt") or "").lower())
                        self.assertIn("atenção", (h.get("olhoTxt") or "").lower())
                        # Meta empilhada: empresa e data, sem · solto no texto.
                        meta_txt = h.get("metaTxt") or ""
                        self.assertNotRegex(meta_txt, r"·\s*\d{2}/\d{2}")
                        self.assertNotIn("·", meta_txt)
                    if largura >= 760 and hol:
                        flex = [h for h in hol if h["cardMode"] != "grid"]
                        if flex:
                            # Card mais alto da amostra: vão meta→go ≈ 16px (não 60+).
                            self.assertLessEqual(
                                min(h["metaGo"] for h in flex),
                                20,
                                f"vão do card mais cheio ainda grande em {largura}px: {flex}",
                            )
                finally:
                    page.close()

    def test_rodape_alinhado_por_linha_em_todas_as_grades(self):
        """Em cada linha visual, mesmos y do link e mesma altura dos cards (±1px)."""
        paginas = [
            ("/atencao.html", "#alertas .ficha"),
            ("/index.html", "#cards .mini, #cards .card.mini"),
            ("/area.html?a=saude", "#pags .ficha"),
            ("/empresa.html?id=54531556000133", "#pags .ficha, #holofote .ficha"),
            ("/busca.html?q=merenda", ".lista-cards .ficha"),
            ("/gastos/100902.html", ".lista-cards .ficha"),
        ]
        for largura in (360, 768, 1280):
            page = self.browser.new_page(viewport={"width": largura, "height": 900})
            try:
                for path, sel in paginas:
                    page.goto(f"http://127.0.0.1:{self.port}{path}", wait_until="networkidle")
                    if page.locator(sel).count() == 0:
                        continue
                    page.locator(sel).first.wait_for(timeout=15000)
                    linhas = page.evaluate(
                        """(sel) => {
                          const cards = [...document.querySelectorAll(sel)];
                          if (cards.length < 2) return [];
                          const rows = [];
                          for (const c of cards) {
                            const go = c.querySelector('a.go, .go');
                            if (!go) continue;
                            const r = c.getBoundingClientRect();
                            const g = go.getBoundingClientRect();
                            const top = Math.round(r.top);
                            let row = rows.find(x => Math.abs(x.top - top) <= 2);
                            if (!row) { row = { top, items: [] }; rows.push(row); }
                            row.items.push({
                              h: Math.round(r.height),
                              goY: Math.round(g.top),
                              meta: (c.querySelector('.meta') || {}).textContent || '',
                            });
                          }
                          return rows.filter(r => r.items.length >= 2);
                        }""",
                        sel,
                    )
                    for row in linhas:
                        ys = [i["goY"] for i in row["items"]]
                        hs = [i["h"] for i in row["items"]]
                        self.assertLessEqual(
                            max(ys) - min(ys),
                            1,
                            f"{path} {largura}px rodapés: {ys}",
                        )
                        self.assertLessEqual(
                            max(hs) - min(hs),
                            1,
                            f"{path} {largura}px alturas: {hs}",
                        )
            finally:
                page.close()

    def test_sem_overflow_e_titulo_ia_nas_grades(self):
        """Nada estoura a caixa; título sem reticências; título vem de titulos_ia."""
        import json

        mapa = json.loads((RAIZ / "data" / "titulos_ia.json").read_text(encoding="utf-8"))
        mapa = mapa.get("por_pagamento") or mapa
        paginas = [
            ("/atencao.html", "#alertas .ficha"),
            ("/area.html?a=saude", "#pags .ficha"),
            ("/area.html?a=educacao", "#pags .ficha"),
            ("/empresa.html?id=54531556000133", "#pags .ficha"),
            ("/busca.html?q=merenda", ".lista-cards .ficha"),
            ("/gastos/100902.html", ".lista-cards .ficha"),
        ]
        for largura in (360, 768, 1280):
            page = self.browser.new_page(viewport={"width": largura, "height": 900})
            try:
                for path, sel in paginas:
                    page.goto(f"http://127.0.0.1:{self.port}{path}", wait_until="networkidle")
                    if page.locator(sel).count() == 0:
                        continue
                    page.locator(sel).first.wait_for(timeout=15000)
                    med = page.evaluate(
                        """(sel) => {
                          const cards = [...document.querySelectorAll(sel)];
                          return cards.slice(0, 12).map(c => {
                            const preco = c.querySelector('.preco');
                            const nome = c.querySelector('.nome');
                            const metaData = c.querySelector('.meta-data');
                            const mode = getComputedStyle(c).display;
                            const nomeCs = nome ? getComputedStyle(nome) : null;
                            const ellipsisNome = !!(nome && (
                              nome.scrollWidth > nome.clientWidth + 1 ||
                              (nomeCs && nomeCs.textOverflow === 'ellipsis' && nomeCs.overflow !== 'visible')
                            ));
                            const overflowCard = c.scrollWidth > c.clientWidth + 1;
                            const overflowPreco = preco && preco.scrollWidth > preco.clientWidth + 1;
                            const wrap = preco
                              ? (preco.getClientRects().length > 1 ||
                                 getComputedStyle(preco).whiteSpace !== 'nowrap')
                              : false;
                            const href = (c.querySelector('a.go') || {}).getAttribute?.('href') || '';
                            const m = href.match(/(?:id=|gastos\\/|pagamento\\.html\\?id=)(\\d+)/);
                            return {
                              overflow: !!(overflowCard || overflowPreco),
                              ellipsisNome,
                              wrap,
                              titulo: (nome && nome.textContent || '').trim(),
                              dataTxt: (metaData && metaData.textContent || '').trim(),
                              pid: m ? m[1] : null,
                              mode,
                            };
                          });
                        }""",
                        sel,
                    )
                    for h in med:
                        self.assertFalse(
                            h["overflow"],
                            f"{path} {largura}px overflow: {h}",
                        )
                        self.assertFalse(
                            h["ellipsisNome"],
                            f"{path} {largura}px título com reticências: {h}",
                        )
                        self.assertNotIn("…", h["titulo"])
                        self.assertNotIn("...", h["titulo"])
                        if h["mode"] == "flex":
                            self.assertFalse(
                                h["wrap"],
                                f"{path} {largura}px valor quebrou: {h}",
                            )
                        if h["pid"] and h["pid"] in mapa:
                            self.assertEqual(
                                h["titulo"],
                                mapa[h["pid"]],
                                f"{path} {largura}px título ≠ titulos_ia: {h}",
                            )
                        self.assertFalse(
                            h["titulo"].lower().startswith("contrato de rateio"),
                            f"{path} prefixo administrativo: {h['titulo']}",
                        )
                        self.assertLessEqual(
                            len(h["titulo"].split()),
                            6,
                            f"{path} título > 6 palavras: {h['titulo']}",
                        )
                        self.assertNotRegex(
                            h["titulo"],
                            r"[–—-]\s*(?:\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{1,2}/\d{4})\s*$",
                            f"{path} data no título (deve ficar só na meta): {h['titulo']}",
                        )
                    if path.startswith("/area.html") and largura >= 1100:
                        chips = page.evaluate(
                            """() => [...document.querySelectorAll('#subs .chip')].slice(0, 4).map(c => ({
                              txt: c.childNodes[0] && c.childNodes[0].textContent.trim(),
                              valor: (c.querySelector('.chip-valor') || {}).textContent || '',
                            }))"""
                        )
                        for ch in chips:
                            if not ch["txt"] or ch["txt"] == "Tudo":
                                continue
                            self.assertNotEqual(
                                ch["txt"],
                                ch["txt"].upper(),
                                f"chip ainda em caixa alta: {ch}",
                            )
                            self.assertTrue(ch["valor"].startswith("R$"), ch)
            finally:
                page.close()

    def test_sticky_nao_cobre_cabecalhos_de_secao(self):
        """Após scroll até o h2, elementFromPoint no centro é o h2 (ou filho)."""
        for largura in (360, 768, 1280):
            page = self.browser.new_page(viewport={"width": largura, "height": 800})
            try:
                page.goto(
                    f"http://127.0.0.1:{self.port}/area.html?a=saude",
                    wait_until="networkidle",
                )
                page.locator(".secao h2").first.wait_for(timeout=15000)
                resultado = page.evaluate(
                    """() => {
                      const hs = [...document.querySelectorAll('.secao h2')];
                      const out = [];
                      for (const h2 of hs) {
                        h2.scrollIntoView({block: 'center'});
                        const r = h2.getBoundingClientRect();
                        const x = Math.round(r.left + r.width / 2);
                        const y = Math.round(r.top + r.height / 2);
                        const el = document.elementFromPoint(x, y);
                        const ok = !!(el && (el === h2 || h2.contains(el)));
                        out.push({
                          texto: h2.textContent.trim().slice(0, 40),
                          ok,
                          hit: el && (el.className || el.tagName),
                        });
                      }
                      return out;
                    }"""
                )
                for item in resultado:
                    self.assertTrue(
                        item["ok"],
                        f"{largura}px sticky cobre h2: {item}",
                    )
            finally:
                page.close()
