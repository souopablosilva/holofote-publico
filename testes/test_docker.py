"""Contexto Docker: o que o site referencia entra na imagem."""
import re
import unittest
from pathlib import Path

from testes.apoio import RAIZ

IGNORADOS = {
    ".git",
    ".github",
    ".cursor",
    "node_modules",
    "pipeline",
    "testes",
    "cache",
    "municipios",
    "tools",
    "shots",
    "exemplos",
    "__pycache__",
}


def _ler_dockerignore():
    caminho = RAIZ / ".dockerignore"
    if not caminho.is_file():
        return set()
    saida = set()
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        saida.add(linha.rstrip("/"))
    return saida


def _contexto_inclui(rel: str, ignore: set) -> bool:
    partes = Path(rel).parts
    if not partes:
        return False
    if partes[0] in ignore:
        return False
    nome = Path(rel).name
    if nome in ignore:
        return False
    # padrões simples do .dockerignore (*.md, *.log)
    for padrao in ignore:
        if padrao.startswith("*.") and nome.endswith(padrao[1:]):
            return False
    return True


def _refs_estaticas():
    """HTML/CSS/JS/manifest/png/svg referenciados a partir do site."""
    refs = set()
    htmls = list(RAIZ.glob("*.html"))
    htmls += list((RAIZ / "gastos").glob("*.html")) if (RAIZ / "gastos").is_dir() else []
    htmls += list((RAIZ / "alertas").glob("*.html")) if (RAIZ / "alertas").is_dir() else []
    for path in htmls:
        texto = path.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(
            r"""(?:href|src)=["']([^"'?#]+)""",
            texto,
            flags=re.I,
        ):
            alvo = m.group(1).strip()
            if not alvo or alvo.startswith(("http://", "https://", "mailto:", "data:", "/")):
                continue
            if alvo.startswith("#"):
                continue
            refs.add(alvo.split("?")[0])
    # assets e vendor referenciados no JS da pasta assets
    for path in (RAIZ / "assets").glob("*.js"):
        texto = path.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"""["']((?:assets|data|vendor)/[^"'?#]+)""", texto):
            refs.add(m.group(1).split("?")[0])
    # peças fixas do site
    for fixo in (
        "manifest.webmanifest",
        "og.png",
        "assets/app.css",
        "assets/lib.js",
        "data/municipio.json",
        "data/base.json",
        "vendor/echarts.min.js",
    ):
        refs.add(fixo)
    return refs


class DockerContexto(unittest.TestCase):
    def test_dockerignore_exclui_pipeline_e_testes(self):
        ignore = _ler_dockerignore()
        for pasta in ("pipeline", "testes", "cache", "municipios"):
            self.assertIn(pasta, ignore)

    def test_dockerfile_copia_o_site_inteiro(self):
        df = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("COPY . /usr/share/nginx/html/", df)
        self.assertNotIn("COPY index.html home-a-historia.html", df)
        self.assertIn("build-id.txt", df)
        self.assertIn("assets/lib.js?v=", df)
        self.assertIn("gastos", "\n".join(sorted(p.name for p in RAIZ.iterdir())))

    def test_nginx_revalida_assets_e_data(self):
        conf = (RAIZ / "nginx.conf").read_text(encoding="utf-8")
        self.assertIn('Cache-Control "no-cache, must-revalidate"', conf)
        self.assertNotIn("max-age=86400", conf)
        self.assertNotIn("max-age=3600", conf)
        self.assertIn("location /vendor/", conf)
        self.assertIn("max-age=604800", conf)

    def test_refs_existem_e_entram_no_contexto(self):
        ignore = _ler_dockerignore()
        faltando = []
        fora = []
        for ref in sorted(_refs_estaticas()):
            caminho = RAIZ / ref
            if not caminho.exists():
                # pastas dinâmicas (gastos/123.html) já existem; links com query ok
                if ref.endswith(".html") or "/" in ref:
                    faltando.append(ref)
                continue
            if not _contexto_inclui(ref, ignore):
                fora.append(ref)
        self.assertEqual(faltando, [], f"referências sem arquivo: {faltando[:20]}")
        self.assertEqual(fora, [], f"referências excluídas do contexto Docker: {fora[:20]}")

    def test_gastos_entram_no_contexto(self):
        ignore = _ler_dockerignore()
        self.assertTrue((RAIZ / "gastos").is_dir())
        amostra = next((RAIZ / "gastos").glob("*.html"))
        rel = str(amostra.relative_to(RAIZ))
        self.assertTrue(_contexto_inclui(rel, ignore), rel)

    def test_sem_service_worker(self):
        for path in list(RAIZ.glob("*.js")) + list((RAIZ / "assets").glob("*.js")) + list(RAIZ.glob("*.html")):
            texto = path.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("serviceWorker", texto, path.name)
            self.assertNotIn("service-worker", texto, path.name)
