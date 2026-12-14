"""Regressão da comparação regional. Só roda quando o adaptador tce-sp está no branch."""
import json
import unittest

from testes.apoio import RAIZ

try:
    from pipeline.regiao import AVISO_COMPARACAO, PADRAO, _bate, alerta_exclusivo, eh_consorcio
except ImportError:
    _bate = None
    AVISO_COMPARACAO = ""
    PADRAO = {}
    eh_consorcio = None
    alerta_exclusivo = None


def _padroes(tipo_id):
    cfg = json.loads((RAIZ / "municipios" / "paulinia.json").read_text(encoding="utf-8"))
    tipos = {t["id"]: t["padroes"] for t in (cfg.get("comparacao") or {}).get("tipos") or []}
    if tipo_id not in tipos:
        raise unittest.SkipTest(f"a config não declara o tipo {tipo_id}")
    return tipos[tipo_id]


@unittest.skipUnless(_bate, "comparação regional ainda não está neste branch")
class MatchRegional(unittest.TestCase):
    def test_concentrador_nao_vira_oxigenio_medicinal(self):
        texto = (
            "CONCENTRADOR DE O 110V OU 220V FLUXO DE ATE 5 L MIN "
            "COM VARIACAO DE 87 A 96 DE PUREZA DE OXIGENIO INCLUINDO CILINDRO"
        )
        self.assertIsNone(_bate(texto, _padroes("oxigenio-medicinal")))

    def test_oxigenio_medicinal_entra(self):
        self.assertIsNotNone(_bate("OXIGENIO MEDICINAL CRIOGENICO COM LOCACAO DE TANQUE", _padroes("oxigenio-medicinal")))

    def test_filtro_nao_e_combustivel_da_frota(self):
        self.assertIsNone(_bate("FILTRO DE COMBUSTIVEL FIAT STRADA", _padroes("combustivel")))

    def test_aquisicao_de_combustivel_entra(self):
        self.assertIsNotNone(
            _bate("AQUISICAO DE COMBUSTIVEL PARA ATENDER A FROTA", _padroes("combustivel"))
        )

    def test_restituicao_nao_e_merenda(self):
        texto = "RESTITUICAO DE CONVENIO ESTADUAL REFERENTE A MERENDA ESCOLAR NAO UTILIZADO"
        self.assertIsNone(_bate(texto, _padroes("merenda")))

    def test_merenda_escolar_entra(self):
        self.assertIsNotNone(
            _bate("Aquisicao de generos para a merenda escolar das escolas municipais", _padroes("merenda"))
        )


@unittest.skipUnless(eh_consorcio, "comparação regional ainda não está neste branch")
class ExclusivoConsorcio(unittest.TestCase):
    def test_nome_de_consorcio(self):
        rc = PADRAO["fornecedor_exclusivo"]
        self.assertTrue(eh_consorcio("CONSÓRCIO MOBILIDADE PAULÍNIA", "", rc))

    def test_natureza_juridica_sem_a_palavra_no_nome(self):
        rc = PADRAO["fornecedor_exclusivo"]
        self.assertTrue(eh_consorcio("SPE OBRAS PAULINIA LTDA", "2143 Consórcio de Sociedades", rc))

    def test_empresa_comum(self):
        rc = PADRAO["fornecedor_exclusivo"]
        self.assertFalse(eh_consorcio("ENGEDART PROJETOS E OBRAS LTDA", "2062 Sociedade Empresária Limitada", rc))

    def test_listas_vem_da_config(self):
        rc = {"consorcio_nomes": ["ute"], "consorcio_naturezas": []}
        self.assertTrue(eh_consorcio("UTE ENERGIA LTDA", "", rc))
        self.assertFalse(eh_consorcio("CONSORCIO X", "", rc))

    def test_empresa_exclusiva_pesa_mais_que_consorcio(self):
        rc = PADRAO["fornecedor_exclusivo"]
        sev_emp, texto_emp = alerta_exclusivo("TALUADE OBRAS LTDA", 1200000000, "Região", False, rc)
        sev_con, texto_con = alerta_exclusivo("CONSORCIO DA OBRA", 1200000000, "Região", True, rc)
        self.assertGreater(sev_emp, sev_con)
        self.assertIn("Merece explicação", texto_emp)
        self.assertIn("Não é um consórcio", texto_emp)
        self.assertNotIn("Merece explicação", texto_con)
        self.assertIn("exclusividade é esperada", texto_con)
        self.assertIn("informação", texto_con)

    def test_aviso_fala_de_valor_do_pagamento(self):
        self.assertIn("valor do pagamento", AVISO_COMPARACAO)
        self.assertIn("preço de cada unidade", AVISO_COMPARACAO)
        self.assertIn("tamanhos diferentes", AVISO_COMPARACAO)
