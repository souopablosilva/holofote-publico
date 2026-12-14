"""Cruzamentos com bases públicas: um caso que entra e um que não entra."""
import unittest

from pipeline.cruzamentos import (
    achar_diario,
    casar_doacoes,
    casar_sancoes,
    casar_servidores,
    ler_receitas_tse,
    ler_sancoes_csv,
)

from testes.apoio import pagamento


class Doacao(unittest.TestCase):
    def _mapa(self):
        return {
            "11222333000181": {
                "socios": [{"nome": "Maria Exemplar da Silva", "cpf": "***123456**"}],
                "endereco": "rua das flores, 10, paulinia, sp",
            }
        }

    def test_cnpj_igual_e_confianca_alta(self):
        pags = [pagamento(doc="11222333000181", nome="OFICINA EXEMPLO LTDA", bruto=2_000_000)]
        doacoes = [{
            "nome": "OFICINA EXEMPLO LTDA", "doc": "11.222.333/0001-81", "valor": 80_000,
            "candidato": "Ana Candidata", "cargo": "Prefeito", "partido": "XX", "ano": 2024,
            "municipio": "PAULINIA",
        }]
        achados = casar_doacoes(doacoes, pags, {}, {"min_centavos_doacao": 0, "min_centavos_recebido": 0, "severidade_base": 70}, "Paulínia")
        self.assertEqual(len(achados), 1)
        self.assertEqual(achados[0]["confianca"], "alta")
        self.assertIn("Merece explicação", achados[0]["porque"])
        self.assertIn("Ana Candidata", achados[0]["porque"])
        self.assertNotIn("fraude", achados[0]["porque"].lower())

    def test_nome_sozinho_nao_casa(self):
        pags = [pagamento(bruto=2_000_000)]
        doacoes = [{
            "nome": "Maria Exemplar da Silva", "doc": "", "valor": 80_000,
            "candidato": "Ana Candidata", "cargo": "Vereador", "partido": "XX", "ano": 2024,
            "municipio": "CAMPINAS",
        }]
        achados = casar_doacoes(doacoes, pags, self._mapa(), {"min_centavos_doacao": 0, "min_centavos_recebido": 0}, "Paulínia")
        self.assertEqual(achados, [])

    def test_nome_e_trecho_de_cpf(self):
        pags = [pagamento(bruto=2_000_000)]
        doacoes = [{
            "nome": "Maria Exemplar da Silva", "doc": "11112345699", "valor": 80_000,
            "candidato": "Ana Candidata", "cargo": "Vereador", "partido": "XX", "ano": 2024,
            "municipio": "CAMPINAS",
        }]
        achados = casar_doacoes(doacoes, pags, self._mapa(), {"min_centavos_doacao": 0, "min_centavos_recebido": 0, "severidade_base": 70}, "Paulínia")
        self.assertEqual(len(achados), 1)
        self.assertEqual(achados[0]["confianca"], "alta")
        self.assertIn("trecho de CPF", achados[0]["porque"])

    def test_nome_e_municipio_e_confianca_media(self):
        pags = [pagamento(bruto=2_000_000)]
        doacoes = [{
            "nome": "Maria Exemplar da Silva", "doc": "", "valor": 80_000,
            "candidato": "Ana Candidata", "cargo": "Vereador", "partido": "XX", "ano": 2024,
            "municipio": "Paulínia",
        }]
        achados = casar_doacoes(doacoes, pags, self._mapa(), {"min_centavos_doacao": 0, "min_centavos_recebido": 0, "severidade_base": 70}, "Paulínia")
        self.assertEqual(len(achados), 1)
        self.assertEqual(achados[0]["confianca"], "media")
        self.assertLess(achados[0]["severidade"], 70)


class Servidor(unittest.TestCase):
    def test_nome_completo_e_municipio(self):
        pags = [pagamento(bruto=8_000_000, nome="OFICINA EXEMPLO LTDA")]
        mapa = {"11222333000181": {"socios": ["João Servidor da Silva"], "endereco": "rua a, 1, paulinia, sp"}}
        achados = casar_servidores(
            [{"nome": "João Servidor da Silva", "cargo": "Motorista"}],
            pags, mapa, {"min_centavos": 100, "severidade_base": 66}, "Paulínia",
        )
        self.assertEqual(len(achados), 1)
        self.assertIn("Confiança média", achados[0]["porque"])
        self.assertIn("Merece explicação", achados[0]["porque"])

    def test_empresa_de_outra_cidade_nao_casa(self):
        pags = [pagamento(bruto=8_000_000)]
        mapa = {"11222333000181": {"socios": ["João Servidor da Silva"], "endereco": "rua a, 1, campinas, sp"}}
        achados = casar_servidores(
            [{"nome": "João Servidor da Silva", "cargo": "Motorista"}],
            pags, mapa, {"min_centavos": 100}, "Paulínia",
        )
        self.assertEqual(achados, [])

    def test_so_o_primeiro_nome_nao_casa(self):
        pags = [pagamento(bruto=8_000_000)]
        mapa = {"11222333000181": {"socios": ["João"], "endereco": "rua a, 1, paulinia, sp"}}
        achados = casar_servidores([{"nome": "João", "cargo": ""}], pags, mapa, {"min_centavos": 0}, "Paulínia")
        self.assertEqual(achados, [])


class Sancao(unittest.TestCase):
    def test_vigente_na_data_do_pagamento(self):
        pags = [pagamento(data=20260601, bruto=500_000, nome="OFICINA EXEMPLO LTDA")]
        sancoes = [{"doc": "11222333000181", "cadastro": "CEIS", "codigo": "1", "categoria": "Impedimento", "orgao": "CGU", "inicio": 20260101, "fim": 20261231}]
        achados = casar_sancoes(pags, sancoes, {"min_centavos": 0, "severidade_base": 76})
        self.assertEqual(len(achados), 1)
        self.assertIn("CEIS", achados[0]["porque"])
        self.assertIn("Merece explicação", achados[0]["porque"])

    def test_sancao_encerrada_nao_dispara(self):
        pags = [pagamento(data=20260601, bruto=500_000)]
        sancoes = [{"doc": "11222333000181", "cadastro": "CNEP", "codigo": "2", "categoria": "Multa", "orgao": "CGU", "inicio": 20200101, "fim": 20201231}]
        self.assertEqual(casar_sancoes(pags, sancoes, {"min_centavos": 0}), [])


class Diario(unittest.TestCase):
    def test_processo_no_trecho(self):
        mencoes = [{"data": "2026-07-28", "url": "https://exemplo.invalid/edicao", "trecho": "EXTRATO DE DISPENSA protocolo 21540/2026"}]
        achado = achar_diario("21540/2026", mencoes)
        self.assertEqual(achado["url"], "https://exemplo.invalid/edicao")

    def test_outro_processo_nao_entra(self):
        mencoes = [{"data": "2026-07-28", "url": "https://exemplo.invalid/edicao", "trecho": "protocolo 21540/2026"}]
        self.assertIsNone(achar_diario("999/2026", mencoes))


class Leitura(unittest.TestCase):
    def test_csv_de_sancao_ignora_pessoa_fisica(self):
        texto = (
            '"CPF OU CNPJ DO SANCIONADO";"RAZÃO SOCIAL - CADASTRO RECEITA";"NOME DO SANCIONADO";'
            '"CÓDIGO DA SANÇÃO";"CATEGORIA DA SANÇÃO";"ÓRGÃO SANCIONADOR";"DATA INÍCIO SANÇÃO";"DATA FINAL SANÇÃO"\n'
            '"123.456.789-00";"FULANO";"FULANO";"1";"X";"CGU";"01/01/2026";"31/12/2026"\n'
            '"11.222.333/0001-81";"OFICINA EXEMPLO";"OFICINA";"2";"Impedimento";"CGU";"01/01/2026";""\n'
        )
        saida = ler_sancoes_csv(texto, "CEIS")
        self.assertEqual(len(saida), 1)
        self.assertEqual(saida[0]["doc"], "11222333000181")
        self.assertEqual(saida[0]["inicio"], 20260101)

    def test_receita_tse_filtra_cidade_e_cargo(self):
        texto = (
            "SG_UF;NM_UE;DS_CARGO;NM_CANDIDATO;SG_PARTIDO;NM_DOADOR_RFB;NR_CPF_CNPJ_DOADOR;NM_MUNICIPIO_DOADOR;VR_RECEITA\n"
            "SP;PAULINIA;PREFEITO;ANA;XX;OFICINA;11222333000181;PAULINIA;1.000,00\n"
            "SP;CAMPINAS;PREFEITO;OUTRA;YY;OFICINA;11222333000181;CAMPINAS;9.000,00\n"
            "SP;PAULINIA;DEPUTADO;JOAO;ZZ;OFICINA;11222333000181;PAULINIA;50,00\n"
        )
        saida = ler_receitas_tse(texto, "Paulínia", "SP", ["prefeito", "vereador"], 2024)
        self.assertEqual(len(saida), 1)
        self.assertEqual(saida[0]["candidato"], "ANA")
        self.assertEqual(saida[0]["valor"], 100000)
