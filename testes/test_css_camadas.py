"""CSS em camadas e mobile-first no site publicado."""
import re
import unittest

from testes.apoio import RAIZ

PAGINAS = [
    "index.html",
    "home-a-historia.html",
    "home-b-mapa.html",
    "home-c-sua-parte.html",
    "area.html",
    "pagamento.html",
    "empresa.html",
    "busca.html",
    "atencao.html",
    "tendencia.html",
    "glossario.html",
]


class CssCamadas(unittest.TestCase):
    def test_app_css_declara_layers(self):
        css = (RAIZ / "assets" / "app.css").read_text(encoding="utf-8")
        self.assertIn("@layer reset, tokens, base, components, pages;", css)
        self.assertNotRegex(css, r"@media\s*\(\s*max-width")

    def test_paginas_sem_max_width_media(self):
        for nome in PAGINAS:
            texto = (RAIZ / nome).read_text(encoding="utf-8")
            self.assertNotRegex(
                texto,
                r"@media\s*\(\s*max-width",
                f"{nome} ainda tem @media (max-width)",
            )

    def test_wrap_protege_padding_horizontal(self):
        css = (RAIZ / "assets" / "app.css").read_text(encoding="utf-8")
        self.assertIn(".wrap.hero", css)
        self.assertIn("--gutter:max(16px, var(--s-4))", css)
        historia = (RAIZ / "home-a-historia.html").read_text(encoding="utf-8")
        self.assertIn('class="wrap hero"', historia)
        self.assertNotRegex(historia, r"\.hero\{padding:[^}]*0")
