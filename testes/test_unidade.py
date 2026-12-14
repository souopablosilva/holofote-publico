"""Preço por unidade. Sem rede. Ano não entra na conta."""
import json
import unittest

from pipeline.unidade import (
    aceita_confianca,
    chave_texto,
    extrair,
    faixa_unidade,
    medida,
    preco_efetivo,
)


class Extracao(unittest.TestCase):
    def test_taxa_com_espaco_no_lugar_da_virgula(self):
        info = extrair("DESPESA COM TRANSPORTE ESCOLAR ROTA 8 (R$14 20/KM)")
        self.assertEqual(info["unidade"], "km")
        self.assertEqual(info["preco"], 1420)
        self.assertEqual(info["confianca"], "alta")

    def test_taxa_com_virgula(self):
        info = extrair("transporte escolar a R$ 14,20/km")
        self.assertEqual(info["preco"], 1420)
        self.assertEqual(info["unidade"], "km")

    def test_metros_quadrados(self):
        info = extrair("execução de 3.336,10 m2 de pavimento")
        self.assertEqual(info["unidade"], "m2")
        self.assertEqual(info["quantidade"], 3336.10)
        self.assertIsNone(info["preco"])

    def test_rota_nao_vira_preco(self):
        info = extrair("transporte escolar rota 09 km 16,70")
        self.assertEqual(info["unidade"], "km")
        self.assertEqual(info["quantidade"], 16.70)
        self.assertIsNone(info["preco"])

    def test_rodovia_nao_e_quilometragem(self):
        self.assertIsNone(extrair("ENERGIA ELETRICA RODOVIA SP 340 KM 144"))

    def test_horas_semanais_nao_entram(self):
        self.assertIsNone(extrair("contrato de 44 horas semanais"))

    def test_unidades_consumidoras_nao_entram(self):
        self.assertIsNone(extrair("07 unidades consumidoras de energia"))

    def test_tanque_nao_entra(self):
        self.assertIsNone(extrair("gerador com capacidade do tanque 48 litros"))

    def test_arquivo_quando_a_regex_nao_le(self):
        texto = "fornecimento de refeições para 420 estudantes no mês"
        self.assertIsNone(extrair(texto))
        rotulos = {
            chave_texto(texto): {
                "chave": chave_texto(texto),
                "unidade": "aluno",
                "quantidade": 420,
                "confianca": "media",
            }
        }
        info = medida(texto, rotulos)
        self.assertEqual(info["unidade"], "aluno")
        self.assertEqual(info["origem"], "arquivo")
        self.assertEqual(preco_efetivo(info, 4200000), 10000)

    def test_confianca_baixa_nao_passa_do_minimo(self):
        self.assertFalse(aceita_confianca("baixa", "media"))
        self.assertTrue(aceita_confianca("alta", "media"))


class Faixa(unittest.TestCase):
    def _item(self, cidade, preco, local=False, conf="alta"):
        return {"cidade": cidade, "preco": preco, "local": local, "confianca": conf}

    def test_tres_cidades_e_preco_acima(self):
        rc = {"min_cidades": 3, "multiplicador": 2.5, "confianca_minima": "media"}
        itens = [
            self._item("A", 1000),
            self._item("B", 1200),
            self._item("C", 1100),
            self._item("Aqui", 4000, local=True),
        ]
        faixa = faixa_unidade(itens, rc)
        self.assertTrue(faixa["acima"])
        self.assertEqual(faixa["cidades"], 3)
        self.assertGreater(faixa["local"], faixa["max"])

    def test_duas_cidades_nao_alertam(self):
        rc = {"min_cidades": 3, "multiplicador": 2.5, "confianca_minima": "media"}
        itens = [
            self._item("A", 1000),
            self._item("B", 1200),
            self._item("Aqui", 9000, local=True),
        ]
        faixa = faixa_unidade(itens, rc)
        self.assertFalse(faixa["acima"])
        self.assertIsNone(faixa["mediana"])
        self.assertEqual(faixa["local"], 9000)
        self.assertEqual(faixa["cidades"], 2)

    def test_confianca_baixa_fica_de_fora(self):
        rc = {"min_cidades": 3, "multiplicador": 2.5, "confianca_minima": "alta"}
        itens = [
            self._item("A", 1000, conf="baixa"),
            self._item("B", 1000, conf="baixa"),
            self._item("C", 1000, conf="baixa"),
            self._item("Aqui", 9000, local=True, conf="alta"),
        ]
        faixa = faixa_unidade(itens, rc)
        self.assertEqual(faixa["cidades"], 0)
        self.assertFalse(faixa["acima"])

    def test_limiar_vem_da_config(self):
        rc = {"min_cidades": 1, "multiplicador": 10, "confianca_minima": "media"}
        itens = [
            self._item("A", 1000),
            self._item("Aqui", 3000, local=True),
        ]
        self.assertFalse(faixa_unidade(itens, rc)["acima"])


class ConfigDaCidade(unittest.TestCase):
    def test_regra_esta_na_config_de_exemplo(self):
        from pathlib import Path
        from testes.apoio import RAIZ
        cfg = json.loads((RAIZ / "municipios" / "paulinia.json").read_text(encoding="utf-8"))
        regra = cfg["comparacao"]["regras"]["preco_unitario_regiao"]
        self.assertIn("multiplicador", regra)
        self.assertIn("confianca_minima", regra)
        self.assertTrue((RAIZ / cfg["comparacao"]["unidades"]["rotulos"]).is_file())
