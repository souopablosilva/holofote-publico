"""Normalizador de nomes de exibição pt-BR."""
import unittest

from pipeline.paginas import titulo_nome


class TituloNome(unittest.TestCase):
    def test_consorcio_saude_e_conectores(self):
        bruto = "CISMETRO - CONSORCIO INT. DE SAUDE NA REG. METR."
        self.assertEqual(
            titulo_nome(bruto),
            "Cismetro - Consórcio Int. de Saúde na Reg. Metr.",
        )

    def test_cidade_vem_da_config(self):
        self.assertEqual(
            titulo_nome("CONSORCIO LVF PAULINIA", "Paulínia"),
            "Consórcio Lvf Paulínia",
        )
        self.assertNotEqual(
            titulo_nome("CONSORCIO LVF PAULINIA", "Campinas"),
            "Consórcio Lvf Paulínia",
        )
        self.assertEqual(
            titulo_nome("CONSORCIO LVF PAULINIA", "Campinas"),
            "Consórcio Lvf Paulinia",
        )

    def test_siglas_e_ampersand(self):
        self.assertEqual(
            titulo_nome("CONSORCIO GIZ&LAPIS LTDA"),
            "Consórcio Giz&Lápis LTDA",
        )
        self.assertEqual(titulo_nome("EMPRESA S.A."), "Empresa S.A.")
        self.assertEqual(titulo_nome("OBRAS SP LTDA"), "Obras SP LTDA")
        self.assertNotEqual(titulo_nome("CONSORCIO INT. DE SAUDE")[-20:], "INT. DE Saúde")
        self.assertIn("Int. de Saúde", titulo_nome("CONSORCIO INT. DE SAUDE"))
        self.assertEqual(
            titulo_nome("SOCIEDADE CAMPINEIRA DE EDUCACAO E INSTRUCAO - PUC"),
            "Sociedade Campineira de Educacao e Instrucao - PUC",
        )

    def test_estudios_e_plural_da_cidade(self):
        self.assertEqual(
            titulo_nome("ESTUDIOS PAULINIAS PRODUCOES CINEMATOGRAFICAS LTDA", "Paulínia"),
            "Estúdios Paulínias Produções Cinematográficas LTDA",
        )

    def test_bruto_nao_e_alterado_pelo_chamador(self):
        bruto = "CONSORCIO GIZ&LAPIS"
        titulo_nome(bruto, "Paulínia")
        self.assertEqual(bruto, "CONSORCIO GIZ&LAPIS")
