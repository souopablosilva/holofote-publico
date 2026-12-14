"""Regressão da comparação regional. Só roda quando o adaptador tce-sp está no branch."""
import json
import unittest

from testes.apoio import RAIZ

try:
    from pipeline.regiao import _bate
except ImportError:
    _bate = None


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
