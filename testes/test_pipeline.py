"""Pipeline: fixture pequena, cache de Paulínia e JSON que o site lê."""
import json
import unittest
from pathlib import Path

from pipeline.adaptadores.smarapd import pagamentos as pagamentos_smarapd
from pipeline.contrato import checar
from pipeline.historico import anos_para_buscar, conferir
from pipeline.receitas import erros_receitas
from pipeline.run import carregar_config, executar

from testes.apoio import RAIZ, ler

CAMPOS_PAG = {"id", "data", "desc", "bruto", "bucket", "fav", "areaSlug"}


def _config_fixture(pasta, csv_path):
    return {
        "id": "vila-teste",
        "nome": "Vila Teste",
        "uf": "SP",
        "ibge": "0000000",
        "exercicio": 2026,
        "populacao": 1000,
        "ano_eleitoral": False,
        "lista_areas": 8,
        "documentos": {"prefeitura": "00000000000191", "folha": ["00000000000191"], "previdencia": []},
        "portal": {"nome": "Portal de Vila Teste", "url": "https://exemplo.invalid"},
        "fonte": {"tipo": "csv", "arquivo": str(csv_path)},
        "cnpj": {"habilitado": False},
        "ia": {"habilitada": False},
        "textos": {
            "titulo": "Holofote Público · Vila Teste",
            "marca": "Holofote Público",
            "marca_sufixo": "Vila Teste 2026",
            "disclaimer": "Projeto independente, não oficial",
            "rodape": "Dados de teste de {nome}.",
        },
        "esperado": {
            "pagamentos": 3,
            "orcamentario_centavos": 150000,
            "extraorcamentario_centavos": 5000,
            "inicio": 20260115,
            "fim": 20260320,
            "seguranca_centavos": 50000,
        },
    }


def _csv_fixture(pasta):
    caminho = pasta / "pagamentos.csv"
    linhas = [
        "id,data,valor,descontos,liquido,documento,nome,descricao,funcao,subfuncao,orgao,natureza,elemento,fonte,modalidade,processo,empenho,exercicio,programa,acao,tipo,banco",
        "1,2026-01-15,1000.00,0,1000.00,11222333000181,Mercearia da Vila,Generos para merenda escolar,Educação,Alimentação,Secretaria,339030,,01,Pregão,1/2026,10,2026,Ensino,Merenda,orcamentaria,",
        "2,2026-02-02,500.00,0,500.00,11222333000181,Guarda Exemplo,Uniforme da guarda,Segurança Pública,Policiamento,Guarda,339030,,01,Pregão,2/2026,11,2026,Guarda,Uniforme,orcamentaria,",
        "3,2026-03-20,50.00,0,50.00,99888777000166,Banco Exemplo,Devolucao de deposito,,,,,,,,,2026,,,extraorcamentaria,",
    ]
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return caminho


class PipelineFixture(unittest.TestCase):
    def test_totais_e_json_do_site(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            cfg = _config_fixture(pasta, _csv_fixture(pasta))
            executar(cfg, pasta)
            mun = ler(pasta / "data" / "municipio.json")
            base = ler(pasta / "data" / "base.json")
            pag = ler(pasta / "data" / "pag.json")
            alertas = ler(pasta / "data" / "alertas.json")
            self.assertEqual(mun["nome"], "Vila Teste")
            self.assertNotIn("Paulínia", mun["nome"])
            self.assertEqual(base["orc"]["bruto"], 150000)
            self.assertEqual(base["totais"]["n"], 3)
            self.assertTrue(CAMPOS_PAG <= set(pag["fields"]))
            self.assertEqual(len(pag["rows"]), 3)
            self.assertIn("faixas", alertas)
            self.assertIn("itens", alertas)
            self.assertIn("regras", alertas)
            seg = next(a for a in base["areas"] if a["slug"] == "seguranca-publica")
            self.assertEqual(seg["bruto"], 50000)
            status = ler(pasta / "data" / "status-alertas.json")
            self.assertIn("legenda", status)
            self.assertEqual(status["itens"], {})
            self.assertTrue((pasta / "alertas").is_dir())


class PipelinePaulinia(unittest.TestCase):
    def test_cache_bate_com_esperado(self):
        cfg = carregar_config(RAIZ / "municipios" / "paulinia.json")
        for ano in anos_para_buscar(cfg):
            cache = RAIZ / "cache" / "paulinia" / f"pagamentos-{ano}.json"
            if not cache.is_file():
                self.skipTest("cache de Paulínia ausente; o teste não baixa da rede")
        pags = pagamentos_smarapd(cfg, RAIZ)
        erros = checar(pags, cfg)
        self.assertEqual(erros, [], "\n".join(erros))

    def test_json_publicado_no_formato_do_site(self):
        base = ler(RAIZ / "data" / "base.json")
        pag = ler(RAIZ / "data" / "pag.json")
        alertas = ler(RAIZ / "data" / "alertas.json")
        mun = ler(RAIZ / "data" / "municipio.json")
        cfg = ler(RAIZ / "municipios" / "paulinia.json")
        esp = cfg["esperado"]
        self.assertEqual(mun["nome"], cfg["nome"])
        # Ano aberto: o publicado pode ter crescido desde o valor declarado na config.
        self.assertIsNone(conferir("base", "orçamentário", base["orc"]["bruto"], esp["orcamentario_centavos"], ">="))
        self.assertIsNone(conferir("base", "pagamentos", base["totais"]["n"], esp["pagamentos"], ">="))
        self.assertIsNone(conferir("pag", "pagamentos", len(pag["rows"]), esp["pagamentos"], ">="))
        self.assertTrue(CAMPOS_PAG <= set(pag["fields"]))
        self.assertEqual(pag["rows"][0][0], pag["rows"][0][pag["fields"].index("id")])
        self.assertIn("itens", alertas)
        self.assertTrue(alertas["itens"])
        self.assertIn("porque", alertas["itens"][0])
        self.assertNotIn("fraude", json.dumps(alertas["itens"], ensure_ascii=False).lower())
        serie = ler(RAIZ / "data" / "serie.json")
        self.assertEqual(serie["exercicio"], cfg["exercicio"])
        self.assertTrue(serie["totais"])
        self.assertTrue(all(t.get("fonte") for t in serie["totais"]))
        self.assertEqual(
            [t["ano"] for t in serie["totais"]],
            cfg["exercicios"],
        )
        self.assertEqual([r["ano"] for r in serie["receitas"]], cfg["exercicios"])
        self.assertTrue(all(r.get("disponivel") and r.get("fonte") for r in serie["receitas"]))
        esperado_rec = cfg["esperado"]["receitas"]
        erros = erros_receitas(serie["receitas"], cfg)
        self.assertEqual(erros, [], "\n".join(erros))
        for rec in serie["receitas"]:
            self.assertIn(str(rec["ano"]), esperado_rec)
        por_gasto = {t["ano"]: t["orc"] for t in serie["totais"]}
        for linha in serie["comparativo"]:
            self.assertEqual(linha["gasto"], por_gasto[linha["ano"]])
            self.assertEqual(linha["saldo"], linha["arrecadado_no_corte"] - linha["gasto"])
