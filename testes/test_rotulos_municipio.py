"""Nomes locais saem da config; o fallback é genérico."""
import unittest

from pipeline.regras import rotulos_municipio
from testes.apoio import RAIZ, ler


class RotulosMunicipio(unittest.TestCase):
    def test_paulinia_traz_iprev_na_config(self):
        cfg = ler(RAIZ / "municipios" / "paulinia.json")
        rotulos = rotulos_municipio(cfg)
        self.assertEqual(rotulos["previdencia"], "Previdência (IPREV)")
        publicado = ler(RAIZ / "data" / "municipio.json")
        self.assertEqual(publicado["rotulos"]["previdencia"], "Previdência (IPREV)")

    def test_fallback_sem_orgao_local(self):
        rotulos = rotulos_municipio({"nome": "Vila Teste"})
        self.assertEqual(rotulos["previdencia"], "Previdência municipal")
        self.assertNotIn("IPREV", rotulos["previdencia"])
        self.assertNotIn("Paulínia", rotulos["previdencia"])

    def test_codigo_compartilhado_sem_rotulo_iprev_fixo(self):
        lib = (RAIZ / "assets" / "lib.js").read_text(encoding="utf-8")
        agregar = (RAIZ / "pipeline" / "agregar.py").read_text(encoding="utf-8")
        self.assertNotIn("Previdência (IPREV)", lib)
        self.assertNotIn("Previdência dos servidores (IPREV)", agregar)
