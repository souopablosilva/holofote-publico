"""Ícone e cartão Open Graph da marca.

O SVG aprovado fica em assets/icone.svg. Os PNG (32, 180 e o cartão 1200×630)
são gerados aqui e versionados, para o site estático não depender de biblioteca
na hora de servir. O nome da cidade do cartão vem da config do município.
"""
import shutil
import subprocess
from pathlib import Path

LARGURA = 1200
ALTURA = 630
FUNDO = (246, 244, 240)
TINTA = (29, 32, 37)
CIDADE = (52, 68, 90)
MARCA = "Holofote Público"

_FONTES = (
    "/usr/share/fonts/truetype/macos/Inter-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)
_FONTES_TEXTO = (
    "/usr/share/fonts/truetype/macos/Inter-Medium.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)


def _fonte(candidatos, tamanho):
    from PIL import ImageFont

    for caminho in candidatos:
        if Path(caminho).is_file():
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def raster_svg(svg, destino, tamanho):
    """Renderiza o SVG aprovado. Precisa do rsvg-convert na máquina que gera."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["rsvg-convert", "-w", str(tamanho), "-h", str(tamanho), "-o", str(destino), str(svg)],
        check=True,
    )
    return destino


def gerar_pngs(raiz):
    raiz = Path(raiz)
    svg = raiz / "assets" / "icone.svg"
    raster_svg(svg, raiz / "assets" / "icone-32.png", 32)
    raster_svg(svg, raiz / "assets" / "icone-180.png", 180)
    return svg


def cartao(nome, icone_png, destino):
    """1200×630, fundo creme, ícone e o nome da cidade que veio da config."""
    from PIL import Image, ImageDraw

    nome = (nome or "").strip()
    icone = Image.open(icone_png).convert("RGBA")
    lado = 280
    icone = icone.resize((lado, lado), Image.Resampling.LANCZOS)
    img = Image.new("RGB", (LARGURA, ALTURA), FUNDO)
    y = (ALTURA - lado) // 2
    draw = ImageDraw.Draw(img)
    fonte = _fonte(_FONTES, 64)
    fonte_cidade = _fonte(_FONTES_TEXTO, 40)
    marca_caixa = draw.textbbox((0, 0), MARCA, font=fonte)
    largura_marca = marca_caixa[2] - marca_caixa[0]
    altura_marca = marca_caixa[3] - marca_caixa[1]
    largura_cidade = 0
    altura_cidade = 0
    if nome:
        cidade_caixa = draw.textbbox((0, 0), nome, font=fonte_cidade)
        largura_cidade = cidade_caixa[2] - cidade_caixa[0]
        altura_cidade = cidade_caixa[3] - cidade_caixa[1]
    grupo = lado + 48 + max(largura_marca, largura_cidade)
    x_icone = max(48, (LARGURA - grupo) // 2)
    img.paste(icone, (x_icone, y), icone)
    x = x_icone + lado + 48
    if nome:
        bloco = altura_marca + 16 + altura_cidade
        topo = (ALTURA - bloco) // 2
        draw.text((x, topo), MARCA, font=fonte, fill=TINTA)
        draw.text((x, topo + altura_marca + 16), nome, font=fonte_cidade, fill=CIDADE)
    else:
        topo = (ALTURA - altura_marca) // 2
        draw.text((x, topo), MARCA, font=fonte, fill=TINTA)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, "PNG")
    return destino


def gerar(raiz, nome):
    """Atualiza os PNG a partir do SVG e grava og.png com o nome da cidade."""
    import tempfile

    raiz = Path(raiz)
    if not (raiz / "assets" / "icone.svg").is_file() or not shutil.which("rsvg-convert"):
        return None
    gerar_pngs(raiz)
    with tempfile.TemporaryDirectory() as tmp:
        grande = Path(tmp) / "icone.png"
        raster_svg(raiz / "assets" / "icone.svg", grande, 512)
        return cartao(nome, grande, raiz / "og.png")
