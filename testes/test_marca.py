"""Ícone da marca. Sem rede."""
import struct
import unittest
from pathlib import Path

from testes.apoio import RAIZ

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="14" fill="#1D2025"/>'
    '<path d="M22 22 L54 10 L54 54 L22 42 Z" fill="#B7791F" opacity=".9"/>'
    '<rect x="10" y="20" width="14" height="24" rx="4" fill="#F6F4F0"/>'
    "</svg>"
)
FAVICON_VELHO = "fill=%22%2334445A%22"


def _png(path):
    dados = Path(path).read_bytes()
    if dados[:8] != b"\x89PNG\r\n\x1a\n" or dados[12:16] != b"IHDR":
        raise AssertionError(f"não é PNG: {path}")
    return struct.unpack(">II", dados[16:24])


class Icone(unittest.TestCase):
    def test_svg_aprovado(self):
        texto = (RAIZ / "assets" / "icone.svg").read_text(encoding="utf-8").strip()
        self.assertEqual(texto, SVG)

    def test_cabecalho_sem_o_quadrado_de_fundo(self):
        marca = (RAIZ / "assets" / "marca.svg").read_text(encoding="utf-8")
        self.assertNotIn('rx="14"', marca)
        self.assertIn("#B7791F", marca)
        self.assertIn("#1D2025", marca)

    def test_png_de_favicon_e_de_toque(self):
        self.assertEqual(_png(RAIZ / "assets" / "icone-32.png"), (32, 32))
        self.assertEqual(_png(RAIZ / "assets" / "icone-180.png"), (180, 180))
        self.assertEqual(_png(RAIZ / "og.png"), (1200, 630))

    def test_pagina_aponta_para_o_icone_e_o_cartao(self):
        html = (RAIZ / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="assets/icone.svg"', html)
        self.assertIn('href="assets/icone-180.png"', html)
        self.assertIn('content="#1D2025"', html)
        self.assertIn('href="manifest.webmanifest"', html)
        self.assertIn('content="og.png"', html)
        self.assertNotIn(FAVICON_VELHO, html)

    def test_alerta_publicado_usa_o_mesmo_icone(self):
        html = (RAIZ / "alertas" / "objeto_chamativo-163153.html").read_text(encoding="utf-8")
        self.assertIn('href="assets/icone.svg"', html)
        self.assertIn('content="og.png"', html)
        self.assertNotIn(FAVICON_VELHO, html)


class Cartao(unittest.TestCase):
    def test_cidades_diferentes_geram_imagens_diferentes(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow não está instalado")
        from pipeline.marca import LARGURA, ALTURA, cartao

        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            icone = RAIZ / "assets" / "icone-180.png"
            a = cartao("Paulínia", icone, pasta / "a.png")
            b = cartao("Campinas", icone, pasta / "b.png")
            with Image.open(a) as img:
                self.assertEqual(img.size, (LARGURA, ALTURA))
            self.assertNotEqual(a.read_bytes(), b.read_bytes())
            vazio = cartao("", icone, pasta / "v.png")
            self.assertNotEqual(a.read_bytes(), vazio.read_bytes())
