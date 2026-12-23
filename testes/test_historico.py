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


def _pag(ano, data, bruto, bucket="fornecedor", area_slug="administracao"):
    return pagamento(ano=ano, data=data, bruto=bruto, bucket=bucket, area_slug=area_slug)


# Ano aberto 2026 congelado em 10/12; anos fechados 2025.
CFG_ANOS = {
    "exercicio": 2026,
    "esperado": {
        "pagamentos": 3,
        "orcamentario_centavos": 2000,
        "extraorcamentario_centavos": 500,
        "inicio": 20260102,
        "fim": 20261210,
        "seguranca_centavos": 1000,
        "anos": {
            "2025": {
                "pagamentos": 2,
                "orcamentario_centavos": 2000,
                "extraorcamentario_centavos": 0,
                "inicio": 20250102,
                "fim": 20251231,
                "seguranca_centavos": 700,
            }
        },
    },
}

ABERTO_IGUAL = [
    _pag(2026, 20260102, 1000),
    _pag(2026, 20260601, 1000, area_slug="seguranca-publica"),
    _pag(2026, 20261210, 500, bucket="extra"),
]
ABERTO_CRESCEU = ABERTO_IGUAL + [
    _pag(2026, 20261217, 800),
    _pag(2026, 20261215, 300, area_slug="seguranca-publica"),
]
FECHADO_IGUAL = [
    _pag(2025, 20250102, 1300),
    _pag(2025, 20251231, 700, area_slug="seguranca-publica"),
]


class AnoAbertoEFechado(unittest.TestCase):
    def test_ano_fechado_igual_passa(self):
        self.assertEqual(erros_do_ano(FECHADO_IGUAL, CFG_ANOS, 2025), [])

    def test_ano_fechado_com_divergencia_falha(self):
        cresceu = FECHADO_IGUAL + [_pag(2025, 20251231, 10)]
        erros = erros_do_ano(cresceu, CFG_ANOS, 2025)
        self.assertIn("2025 pagamentos: 3 (esperado 2)", erros)
        self.assertIn("2025 orçamentário: 2010 (esperado 2000)", erros)
        menor = FECHADO_IGUAL[:1]
        self.assertTrue(any("2025 pagamentos: 1 (esperado 2)" == e for e in erros_do_ano(menor, CFG_ANOS, 2025)))

    def test_ano_aberto_igual_reexecucao_passa(self):
        self.assertEqual(erros_do_ano(ABERTO_IGUAL, CFG_ANOS, 2026), [])

    def test_ano_aberto_com_crescimento_passa(self):
        self.assertEqual(erros_do_ano(ABERTO_CRESCEU, CFG_ANOS, 2026), [])

    def test_ano_aberto_ate_31_12_continua_aberto(self):
        fim_do_ano = ABERTO_CRESCEU + [_pag(2026, 20261231, 50)]
        self.assertEqual(erros_do_ano(fim_do_ano, CFG_ANOS, 2026), [])

    def test_ano_aberto_com_inicio_anterior_passa(self):
        antes = [_pag(2026, 20260101, 10)] + ABERTO_IGUAL
        self.assertEqual(erros_do_ano(antes, CFG_ANOS, 2026), [])

    def test_ano_aberto_sem_pagamento_novo_na_semana_passa(self):
        # Semana sem pagamento novo: mesmos totais e mesma data final.
        self.assertEqual(erros_do_ano(list(ABERTO_IGUAL), CFG_ANOS, 2026), [])

    def test_ano_aberto_com_menos_pagamentos_falha(self):
        erros = erros_do_ano(ABERTO_IGUAL[:2], CFG_ANOS, 2026)
        self.assertIn("2026 pagamentos: 2 (mínimo 3)", erros)

    def test_ano_aberto_com_orcamentario_menor_falha(self):
        menor = [_pag(2026, 20260102, 900), ABERTO_IGUAL[1], ABERTO_IGUAL[2]]
        self.assertIn("2026 orçamentário: 1900 (mínimo 2000)", erros_do_ano(menor, CFG_ANOS, 2026))

    def test_ano_aberto_com_extra_menor_falha(self):
        menor = [ABERTO_IGUAL[0], ABERTO_IGUAL[1], _pag(2026, 20261210, 400, bucket="extra")]
        self.assertIn("2026 extraorçamentário: 400 (mínimo 500)", erros_do_ano(menor, CFG_ANOS, 2026))

    def test_ano_aberto_com_fim_anterior_falha(self):
        antes = [ABERTO_IGUAL[0], ABERTO_IGUAL[1], _pag(2026, 20261205, 500, bucket="extra")]
        self.assertIn("2026 fim: 20261205 (mínimo 20261210)", erros_do_ano(antes, CFG_ANOS, 2026))

    def test_ano_aberto_com_inicio_posterior_falha(self):
        depois = [_pag(2026, 20260105, 1000), ABERTO_IGUAL[1], ABERTO_IGUAL[2]]
        self.assertIn("2026 início: 20260105 (máximo 20260102)", erros_do_ano(depois, CFG_ANOS, 2026))

    def test_ano_aberto_com_seguranca_menor_falha(self):
        menor = [ABERTO_IGUAL[0], _pag(2026, 20260601, 900, area_slug="seguranca-publica"), ABERTO_IGUAL[2]]
        self.assertIn("2026 segurança pública: 900 (mínimo 1000)", erros_do_ano(menor, CFG_ANOS, 2026))

    def test_ano_aberto_vazio_falha(self):
        erros = erros_do_ano([], CFG_ANOS, 2026)
        self.assertTrue(any("2026 pagamentos: 0" in e for e in erros))
        self.assertTrue(any("2026 início: 0" in e for e in erros))
        self.assertTrue(any("2026 fim: 0" in e for e in erros))

    def test_virada_de_ano_fecha_o_anterior(self):
        # Config avançou para 2027: 2026 passa a ser fechado e volta a conferir exato.
        cfg = json.loads(json.dumps(CFG_ANOS))
        cfg["exercicio"] = 2027
        cfg["esperado"]["anos"]["2026"] = {
            k: v for k, v in cfg["esperado"].items() if k != "anos"
        }
        for k in ("pagamentos", "orcamentario_centavos", "extraorcamentario_centavos",
                  "inicio", "fim", "seguranca_centavos"):
            cfg["esperado"].pop(k)
        self.assertEqual(erros_do_ano(ABERTO_IGUAL, cfg, 2026), [])
        erros = erros_do_ano(ABERTO_CRESCEU, cfg, 2026)
        self.assertIn("2026 pagamentos: 5 (esperado 3)", erros)

    def test_ano_sem_esperado_nao_confere(self):
        self.assertEqual(erros_do_ano([_pag(2024, 20240102, 1)], CFG_ANOS, 2024), [])

    def test_campo_ausente_no_esperado_nao_confere(self):
        cfg = json.loads(json.dumps(CFG_ANOS))
        del cfg["esperado"]["seguranca_centavos"]
        sem_seguranca = [ABERTO_IGUAL[0], _pag(2026, 20260601, 1000), ABERTO_IGUAL[2]]
        self.assertEqual(erros_do_ano(sem_seguranca, cfg, 2026), [])

    def test_caso_da_issue_40(self):
        """Log de 21/12: 2026 foi de 28093 para 29198 pagamentos e a data final de 10/12 para 17/12."""
        cfg = json.loads((RAIZ / "municipios" / "paulinia.json").read_text(encoding="utf-8"))
        esp = cfg["esperado"]
        itens = [
            _pag(2026, esp["inicio"], esp["orcamentario_centavos"] - esp["seguranca_centavos"]),
            _pag(2026, 20260601, esp["seguranca_centavos"], area_slug="seguranca-publica"),
            _pag(2026, esp["fim"], esp["extraorcamentario_centavos"], bucket="extra"),
        ]
        itens += [_pag(2026, esp["fim"], 0) for _ in range(esp["pagamentos"] - 3)]
        self.assertEqual(erros_do_ano(itens, cfg, 2026), [])
        semana = [dict(p) for p in itens]
        semana[0]["bruto"] += (266221135237 - esp["orcamentario_centavos"]) - (13189151767 - esp["seguranca_centavos"])
        semana[1]["bruto"] = 13189151767
        semana[2]["bruto"] = 33245109496
        semana += [_pag(2026, 20261217, 0) for _ in range(29198 - esp["pagamentos"])]
        self.assertEqual(len(semana), 29198)
        self.assertEqual(erros_do_ano(semana, cfg, 2026), [])
