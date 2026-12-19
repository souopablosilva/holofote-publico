"""Módulo único de ano e URL."""
import json
import subprocess
import unittest

from testes.apoio import RAIZ


def _js(script):
    r = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise AssertionError(r.stderr or r.stdout)
    return json.loads(r.stdout)


class EstadoUrl(unittest.TestCase):
    def test_le_valida_e_monta_ano(self):
        out = _js(
            """
            import { lerAnoDaBusca, resolverAnoVista, comAno, hrefDoAno, anoValido } from './assets/estado-url.js';
            const mun = { exercicio: 2026, anos: [{ano:2024},{ano:2025},{ano:2026}] };
            const href = hrefDoAno('2024', '2026', 'http://local/area.html?a=saude&mes=3', {clearMes:true});
            console.log(JSON.stringify({
              lido: lerAnoDaBusca('?ano=2024&mes=2'),
              invalido: lerAnoDaBusca('?ano=abcd'),
              vista: resolverAnoVista('2024', mun, '2026'),
              vistaRuim: resolverAnoVista('1999', mun, '2026'),
              com: comAno('pagamento.html?id=9', '2024', '2026', 'http://local/'),
              atual: comAno('pagamento.html?id=9', '2026', '2026', 'http://local/'),
              href: href.pathname + href.search,
              ok: anoValido('2025'),
            }));
            """
        )
        self.assertEqual(out["lido"], "2024")
        self.assertEqual(out["invalido"], "")
        self.assertEqual(out["vista"], "2024")
        self.assertEqual(out["vistaRuim"], "2026")
        self.assertEqual(out["com"], "pagamento.html?id=9&ano=2024")
        self.assertEqual(out["atual"], "pagamento.html?id=9")
        self.assertIn("ano=2024", out["href"])
        self.assertNotIn("mes=", out["href"])
        self.assertEqual(out["ok"], "2025")

    def test_lib_e_alerta_importam_o_modulo(self):
        lib = (RAIZ / "assets" / "lib.js").read_text(encoding="utf-8")
        alerta = (RAIZ / "assets" / "alerta.js").read_text(encoding="utf-8")
        self.assertIn("./estado-url.js", lib)
        self.assertIn("./estado-url.js", alerta)
        self.assertNotIn("exerc[íi]cio de", alerta)
