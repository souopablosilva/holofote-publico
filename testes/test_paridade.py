"""Python e JS classificam e normalizam as mesmas entradas."""
import json
import subprocess
import unittest
from pathlib import Path

from pipeline.paginas import titulo_nome
from pipeline.regras import BUCKETS, FAMILIAS, REGRAS
from pipeline.tipogasto import tipo_gasto
from testes.apoio import RAIZ

CASOS_TIPO = [
    ("3.3.90.30.00", "Material de expediente", "Administração"),
    ("3.3.90.39.00", "Show artístico no palco", "Cultura"),
    ("3.3.90.39.00", "Coffee break da reunião", ""),
    ("3.3.90.36.00", "Locação de imóvel da sede", "Administração"),
    ("", "Serviço de limpeza predial", "Urbanismo"),
    ("3.3.90.51.00", "Reforma da escola", "Educação"),
    ("", "", ""),
    ("339030", "Merenda", "Educação"),
    ("3.3.90.39.00", "Transporte escolar rural", "Educação"),
    ("3.3.90.39.00", "Pagamento genérico", "Sem área definida"),
]

CASOS_NOME = [
    ("CISMETRO - CONSORCIO INT. DE SAUDE NA REG. METR.", ""),
    ("CONSORCIO LVF PAULINIA", "Paulínia"),
    ("CONSORCIO GIZ&LAPIS LTDA", ""),
    ("EMPRESA S.A.", ""),
    ("OBRAS SP LTDA", ""),
    ("ESTUDIOS PAULINIAS PRODUCOES CINEMATOGRAFICAS LTDA", "Paulínia"),
    ("", ""),
    ("  BANCO  DO  BRASIL  S A ", ""),
]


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


class ParidadePythonJs(unittest.TestCase):
    def test_tipo_gasto_igual(self):
        py = [tipo_gasto(nat, desc, area) for nat, desc, area in CASOS_TIPO]
        js = _js(
            "import { tipoGasto } from './assets/lib.js';"
            f"const casos = {json.dumps(CASOS_TIPO)};"
            "console.log(JSON.stringify(casos.map(([n,d,a]) => tipoGasto(n,d,a))));"
        )
        self.assertEqual(py, js)

    def test_titulo_nome_igual(self):
        py = [titulo_nome(nome, cidade) for nome, cidade in CASOS_NOME]
        js = _js(
            "import { titulo, definirMunicipio } from './assets/lib.js';"
            f"const casos = {json.dumps(CASOS_NOME)};"
            "const out = casos.map(([n,c]) => { definirMunicipio(c ? {nome:c} : null); return titulo(n); });"
            "console.log(JSON.stringify(out));"
        )
        self.assertEqual(py, js)

    def test_buckets_e_familias_iguais(self):
        js = _js(
            "import { BUCKETS, FAMILIAS } from './assets/lib.js';"
            "console.log(JSON.stringify({BUCKETS, FAMILIAS}));"
        )
        self.assertEqual(js["BUCKETS"], BUCKETS)
        self.assertEqual(js["FAMILIAS"], FAMILIAS)

    def test_flags_padrao_no_json_unico(self):
        self.assertIs(REGRAS["ia"]["habilitada"], False)
        self.assertIs(REGRAS["rotulagem"]["habilitada"], False)
        self.assertIs(REGRAS["titulosIa"]["habilitada"], True)
        from pipeline.ia import PADRAO_IA
        from rotulagem.config import rotulagem_cfg

        self.assertEqual(PADRAO_IA["habilitada"], REGRAS["ia"]["habilitada"])
        self.assertEqual(
            rotulagem_cfg({"exercicio": 2026})["habilitada"],
            REGRAS["rotulagem"]["habilitada"],
        )
