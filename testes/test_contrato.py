"""O comando de contrato falha no adaptador quebrado e passa em SMARAPD e CSV."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from testes.apoio import RAIZ


def _rodar(*args):
    return subprocess.run(
        [sys.executable, "-m", "pipeline", *args],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )


class Contrato(unittest.TestCase):
    def test_adaptador_quebrado_acusa_o_campo(self):
        r = _rodar(
            "contrato",
            "municipios/paulinia.json",
            "--modulo",
            "testes/adaptador_quebrado.py",
        )
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("bruto", r.stdout + r.stderr)

    def test_csv_passa(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            csv_path = pasta / "pagamentos.csv"
            csv_path.write_text(
                "id,data,valor,descontos,liquido,documento,nome,descricao,funcao,subfuncao,orgao,natureza,elemento,fonte,modalidade,processo,empenho,exercicio,programa,acao,tipo,banco\n"
                "1,2026-01-15,10.00,0,10.00,11222333000181,Mercado,Arroz,Educação,Alimentação,Secretaria,339030,,01,Pregão,1/2026,1,2026,Ensino,Merenda,orcamentaria,\n",
                encoding="utf-8",
            )
            cfg = {
                "id": "vila-contrato",
                "nome": "Vila Contrato",
                "exercicio": 2026,
                "fonte": {"tipo": "csv", "arquivo": str(csv_path)},
                "esperado": {
                    "pagamentos": 1,
                    "orcamentario_centavos": 1000,
                    "extraorcamentario_centavos": 0,
                    "inicio": 20260115,
                    "fim": 20260115,
                },
            }
            caminho = pasta / "vila.json"
            caminho.write_text(json.dumps(cfg), encoding="utf-8")
            r = _rodar("contrato", str(caminho))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Contrato ok", r.stdout)

    def test_smarapd_passa_com_o_cache(self):
        cfg = json.loads((RAIZ / "municipios" / "paulinia.json").read_text(encoding="utf-8"))
        anos = cfg.get("exercicios") or [cfg["exercicio"]]
        for ano in anos:
            cache = RAIZ / "cache" / "paulinia" / f"pagamentos-{ano}.json"
            if not cache.is_file():
                self.skipTest("cache de Paulínia ausente; o teste não baixa da rede")
        r = _rodar("contrato", "municipios/paulinia.json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        esp = cfg["esperado"]
        n = esp["pagamentos"] + sum(bloco["pagamentos"] for bloco in (esp.get("anos") or {}).values())
        self.assertIn(f"Contrato ok: {n} pagamentos.", r.stdout)
