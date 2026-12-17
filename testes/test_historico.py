"""Vários exercícios: partição, fonte, eleição e a semana que só rebusca o ano atual."""
import json
import os
import unittest
from pathlib import Path

from pipeline.funcoes import classificar_funcao, texto_da_funcao
from pipeline.historico import (
    anos_para_buscar,
    comparar_eleicao,
    emp_anos_de,
    erros_do_ano,
    fonte_do_ano,
    fornecedores_que_cresceram,
    gravar_emp_anos,
    partir,
)
from pipeline.run import executar

from testes.apoio import RAIZ, pagamento


def _csv(pasta):
    caminho = pasta / "pagamentos.csv"
    linhas = [
        "id,data,valor,descontos,liquido,documento,nome,descricao,funcao,subfuncao,orgao,natureza,elemento,fonte,modalidade,processo,empenho,exercicio,programa,acao,tipo,banco",
        "1,2025-06-15,1000.00,0,1000.00,11222333000181,Mercearia Antiga,Generos para merenda,Educação,Alimentação,Secretaria,339030,,01,Pregão,1/2025,10,2025,Ensino,Merenda,orcamentaria,",
        "2,2026-01-15,1500.00,0,1500.00,11222333000181,Mercearia Nova,Generos para merenda,Educação,Alimentação,Secretaria,339030,,01,Pregão,1/2026,11,2026,Ensino,Merenda,orcamentaria,",
        "3,2026-03-20,50.00,0,50.00,99888777000166,Banco Exemplo,Devolucao,,,,,,,,,2026,,,extraorcamentaria,",
    ]
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return caminho


def _cfg(csv_path):
    return {
        "id": "vila-teste",
        "nome": "Vila Teste",
        "uf": "SP",
        "ibge": "0000000",
        "exercicio": 2026,
        "exercicios": [2025, 2026],
        "populacao": 1000,
        "eleicoes": [{"ano": 2024, "tipo": "municipal", "rotulo": "Eleição municipal", "meses_pre": [7, 8, 9]}],
        "documentos": {"prefeitura": "00000000000191", "folha": ["00000000000191"], "previdencia": []},
        "portal": {"nome": "Portal de Vila Teste", "url": "https://exemplo.invalid"},
        "fonte": {"tipo": "csv", "arquivo": str(csv_path)},
        "cnpj": {"habilitado": False},
        "ia": {"habilitada": False},
        "textos": {
            "titulo": "Gastos de Vila Teste",
            "marca": "Holofote",
            "marca_sufixo": "Vila Teste",
            "disclaimer": "Projeto independente, não oficial",
            "rodape": "Dados de teste de {nome}.",
        },
        "esperado": {
            "pagamentos": 2,
            "orcamentario_centavos": 150000,
            "extraorcamentario_centavos": 5000,
            "inicio": 20260115,
            "fim": 20260320,
            "fonte": "Planilha de teste, exercício 2026",
            "anos": {
                "2025": {
                    "pagamentos": 1,
                    "orcamentario_centavos": 100000,
                    "extraorcamentario_centavos": 0,
                    "inicio": 20250615,
                    "fim": 20250615,
                    "fonte": "Planilha de teste, exercício 2025",
                }
            },
        },
    }


class Particao(unittest.TestCase):
    def test_separa_pelo_ano_do_pagamento(self):
        itens = [pagamento(id=1, data=20250601, ano=2025), pagamento(id=2, data=20260102, ano=2026)]
        grupos = partir(itens, {"exercicio": 2026})
        self.assertEqual(sorted(grupos), [2025, 2026])
        self.assertEqual(len(grupos[2026]), 1)

    def test_total_errado_falha_e_fonte_fica_na_config(self):
        cfg = {"exercicio": 2026, "portal": {"nome": "Portal X"}, "esperado": {
            "anos": {"2025": {"pagamentos": 2, "fonte": "Diário oficial, exercício 2025"}},
        }}
        erros = erros_do_ano([pagamento(ano=2025, data=20250101)], cfg, 2025)
        self.assertTrue(any("2025 pagamentos" in e for e in erros))
        self.assertEqual(fonte_do_ano(cfg, 2025), "Diário oficial, exercício 2025")
        self.assertIn("Portal X", fonte_do_ano(cfg, 2026))

    def test_csv_grava_um_json_por_ano(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            executar(_cfg(_csv(pasta)), pasta)
            raiz = json.loads((pasta / "data" / "pag.json").read_text(encoding="utf-8"))
            antigo = json.loads((pasta / "data" / "anos" / "2025" / "pag.json").read_text(encoding="utf-8"))
            serie = json.loads((pasta / "data" / "serie.json").read_text(encoding="utf-8"))
            mun = json.loads((pasta / "data" / "municipio.json").read_text(encoding="utf-8"))
            self.assertEqual(len(raiz["rows"]), 2)
            self.assertEqual(len(antigo["rows"]), 1)
            fontes = {t["ano"]: t["fonte"] for t in serie["totais"]}
            self.assertEqual(fontes[2025], "Planilha de teste, exercício 2025")
            self.assertEqual(fontes[2026], "Planilha de teste, exercício 2026")
            self.assertEqual([a["ano"] for a in mun["anos"]], [2025, 2026])
            emp_anos = json.loads((pasta / "data" / "emp_anos.json").read_text(encoding="utf-8"))
            self.assertEqual(
                emp_anos["11222333000181"],
                [{"ano": 2026, "bruto": 150000}, {"ano": 2025, "bruto": 100000}],
            )


class EmpAnos(unittest.TestCase):
    def test_agrega_fornecedor_por_ano(self):
        resumos = [
            {"ano": 2024, "fornecedores": [{"doc": "11222333000181", "nome": "A", "bruto": 500}]},
            {"ano": 2026, "fornecedores": [{"doc": "11222333000181", "nome": "A", "bruto": 900}]},
            {"ano": 2025, "fornecedores": [{"doc": "11222333000181", "nome": "A", "bruto": 700}, {"doc": "99888777000166", "nome": "B", "bruto": 10}]},
        ]
        doc = emp_anos_de(resumos)
        self.assertEqual(
            doc["11222333000181"],
            [{"ano": 2026, "bruto": 900}, {"ano": 2025, "bruto": 700}, {"ano": 2024, "bruto": 500}],
        )
        self.assertEqual(doc["99888777000166"], [{"ano": 2025, "bruto": 10}])

    def test_ignora_bruto_zero_e_grava(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            resumos = [
                {"ano": 2026, "fornecedores": [{"doc": "1", "bruto": 0}, {"doc": "2", "bruto": 50}]},
            ]
            caminho = gravar_emp_anos(pasta, resumos)
            doc = json.loads(caminho.read_text(encoding="utf-8"))
            self.assertNotIn("1", doc)
            self.assertEqual(doc["2"], [{"ano": 2026, "bruto": 50}])

    def test_paulinia_giz_tem_2025_e_2026(self):
        doc = json.loads((RAIZ / "data" / "emp_anos.json").read_text(encoding="utf-8"))
        giz = doc["54531556000133"]
        anos = [x["ano"] for x in giz]
        self.assertEqual(anos, sorted(anos, reverse=True))
        self.assertIn(2025, anos)
        self.assertIn(2026, anos)
        self.assertNotIn(2024, anos)


class EleicaoECrescimento(unittest.TestCase):
    def test_meses_pre_contra_o_resto(self):
        meses = [100] * 12
        meses[6] = meses[7] = meses[8] = 300
        resumo = {"ano": 2024, "inicio": 20240101, "fim": 20241231, "meses_orc": meses}
        ele = {"ano": 2024, "tipo": "municipal", "rotulo": "Eleição municipal", "meses_pre": [7, 8, 9]}
        cmp_ = comparar_eleicao(resumo, ele)
        self.assertEqual(cmp_["pre"]["bruto"], 900)
        self.assertEqual(cmp_["pre"]["media"], 300)
        self.assertEqual(cmp_["resto"]["media"], 100)
        self.assertEqual(cmp_["vezes"], 3.0)

    def test_quem_mais_aumentou(self):
        resumos = [
            {"ano": 2025, "fornecedores": [{"doc": "1", "nome": "A", "bruto": 10}, {"doc": "2", "nome": "B", "bruto": 50}]},
            {"ano": 2026, "fornecedores": [{"doc": "1", "nome": "A", "bruto": 40}, {"doc": "2", "nome": "B", "bruto": 55}]},
        ]
        topo = fornecedores_que_cresceram(resumos, {})
        self.assertEqual(topo[0]["doc"], "1")
        self.assertEqual(topo[0]["delta"], 30)


class FuncaoNacional(unittest.TestCase):
    def test_subfuncao_no_campo_usa_o_codigo(self):
        texto = texto_da_funcao("ADMINISTRAÇÃO GERAL", "10.302.0046.2.049")
        self.assertEqual(classificar_funcao(texto)[1], "saude")

    def test_funcao_ja_certa_nao_muda(self):
        self.assertEqual(texto_da_funcao("SAÚDE", "10.302.0002.2.010"), "SAÚDE")
        self.assertEqual(classificar_funcao("SAÚDE")[1], "saude")


class Semana(unittest.TestCase):
    def test_so_o_exercicio_corrente(self):
        cfg = {"exercicio": 2026, "exercicios": [2021, 2022, 2026]}
        self.assertEqual(anos_para_buscar(cfg), [2021, 2022, 2026])
        os.environ["ONDEFOI_SO_EXERCICIO"] = "1"
        try:
            self.assertEqual(anos_para_buscar(cfg), [2026])
        finally:
            os.environ.pop("ONDEFOI_SO_EXERCICIO", None)

    def test_workflow_nao_rebusca_o_passado(self):
        texto = (RAIZ / ".github" / "workflows" / "atualizacao.yml").read_text(encoding="utf-8")
        self.assertIn("ONDEFOI_SO_EXERCICIO", texto)
        self.assertIn('ONDEFOI_SO_EXERCICIO: "1"', texto)
        self.assertNotIn("git push origin main", texto)
