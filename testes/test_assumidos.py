"""Gastos assumidos (Fase 1): reconciliação ao centavo e contrato versionado."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from pipeline.assumidos import (
    AssumidosErro,
    classificar,
    codigo_natureza,
    gerar_assumidos,
    montar_assumidos,
    regras_assumidos,
    validar_assumidos,
)
from pipeline.run import executar
from pipeline.schema_site import validar_pasta

from testes.apoio import RAIZ, ler
from testes.test_pipeline import _config_fixture, _csv_fixture

CAMPOS = ["id", "data", "desc", "areaSlug", "sub", "fav", "docId", "org", "bruto", "descontos",
          "liquido", "mod", "fam", "proc", "bucket", "prog", "acao", "nat", "fonte", "empenho"]


def _pag(linhas):
    """Monta um pag.json colunar a partir de dicionários simples."""
    dicts = {c: [] for c in ("desc", "areaSlug", "fav", "nat", "fonte")}
    rows = []
    for i, l in enumerate(linhas):
        idx = {}
        for c in dicts:
            v = l.get(c, "")
            if v not in dicts[c]:
                dicts[c].append(v)
            idx[c] = dicts[c].index(v)
        linha = [0] * len(CAMPOS)
        linha[CAMPOS.index("id")] = i + 1
        linha[CAMPOS.index("bruto")] = l["bruto"]
        linha[CAMPOS.index("bucket")] = 3 if l.get("extra") else 0
        for c in dicts:
            linha[CAMPOS.index(c)] = idx[c]
        rows.append(linha)
    return {"fields": CAMPOS, "dicts": dicts, "rows": rows}


LINHAS = [
    {"bruto": 100_000, "nat": "3.1.90.11.00 — VENCIMENTOS", "areaSlug": "educacao", "fonte": "01.260.0000 — FUNDEB"},
    {"bruto": -2_500, "nat": "319011", "areaSlug": "educacao"},
    {"bruto": 30_000, "nat": "3.2.90.21.00 — JUROS"},
    {"bruto": 4_000, "nat": "4.6.90.71.00 — AMORTIZAÇÃO"},
    {"bruto": 5_000, "nat": "3.3.90.91.00 — SENTENÇAS JUDICIAIS"},
    {"bruto": 6_000, "nat": "3.3.90.47.00 — OBRIGAÇÕES TRIBUTÁRIAS"},
    {"bruto": 7_000, "nat": "3.3.91.97.00 — APORTE"},
    {"bruto": 8_000, "nat": "3.3.90.46.00 — AUXÍLIO ALIMENTAÇÃO"},
    {"bruto": 9_000, "nat": "3.3.90.34.00 — MÃO DE OBRA TERCEIRIZADA"},
    {"bruto": 50_000, "nat": "3.3.90.39.00 — SERVIÇOS", "areaSlug": "saude", "fonte": "01.100.0006 — CIP - ILUMINAÇÃO"},
    {"bruto": 1_000, "nat": "Não informada", "fonte": "01.100.0000 — TESOURO MUNICIPAL"},
    {"bruto": 20_000, "nat": "4.4.90.51.00 — OBRAS"},
    {"bruto": 12_000, "extra": True, "desc": "Repasse do Duodécimo à Câmara", "fav": "CAMARA"},
    {"bruto": 3_000, "extra": True, "desc": "Caução", "fav": "EMPRESA A"},
]
ORC = 100_000 - 2_500 + 30_000 + 4_000 + 5_000 + 6_000 + 7_000 + 8_000 + 9_000 + 50_000 + 1_000 + 20_000


class Reconciliacao(unittest.TestCase):
    def setUp(self):
        self.doc = montar_assumidos(_pag(LINHAS), {"orc": {"bruto": ORC, "n": 12}}, 2026)

    def test_faixas_e_naturezas_somam_o_orcamento_ao_centavo(self):
        self.assertEqual(sum(f["bruto"] for f in self.doc["faixas"]), ORC)
        self.assertEqual(sum(n["bruto"] for n in self.doc["naturezas"]), ORC)
        for f in self.doc["faixas"]:
            self.assertEqual(sum(g["bruto"] for g in f["grupos"]), f["bruto"], f["id"])

    def test_valores_por_faixa(self):
        faixas = {f["id"]: f["bruto"] for f in self.doc["faixas"]}
        self.assertEqual(faixas["obrigatorio"], 100_000 - 2_500 + 30_000 + 4_000 + 5_000 + 6_000 + 7_000)
        self.assertEqual(faixas["servicos"], 8_000 + 9_000 + 50_000 + 1_000)
        self.assertEqual(faixas["investimentos"], 20_000)

    def test_estorno_negativo_entra_na_conta_e_fica_registrado(self):
        self.assertEqual(self.doc["estornos"], {"n": 1, "bruto": -2_500})
        pessoal = next(n for n in self.doc["naturezas"] if n["codigo"] == "3.1.90.11.00")
        self.assertEqual(pessoal["bruto"], 97_500)
        self.assertEqual(pessoal["n"], 2)

    def test_fora_do_orcamento_separado_e_duodecimo_pela_descricao(self):
        fora = self.doc["foraDoOrcamento"]
        self.assertEqual(fora["bruto"], 15_000)
        self.assertEqual(fora["duodecimo"], {"bruto": 12_000, "n": 1})
        self.assertEqual(fora["duodecimo"]["bruto"] + sum(x["bruto"] for x in fora["demais"]), fora["bruto"])

    def test_carimbadas_nao_se_somam_ao_orcamento(self):
        c = {x["id"]: x for x in self.doc["carimbadas"]}
        self.assertEqual(c["educacao"]["bruto"], 97_500)
        self.assertEqual(c["fundeb"]["bruto"], 100_000)
        self.assertEqual(c["cip"]["bruto"], 50_000)
        self.assertEqual(c["saude"]["bruto"], 50_000)

    def test_natureza_desconhecida_nao_cai_em_faixa_silenciosa(self):
        linhas = LINHAS + [{"bruto": 10, "nat": "9.9.99.99.00 — OUTRA"}]
        with self.assertRaises(AssumidosErro):
            montar_assumidos(_pag(linhas), {"orc": {"bruto": ORC + 10}}, 2026)

    def test_soma_diferente_do_orcamento_publicado_e_erro(self):
        with self.assertRaises(AssumidosErro):
            montar_assumidos(_pag(LINHAS), {"orc": {"bruto": ORC + 1}}, 2026)

    def test_codigos_com_e_sem_ponto(self):
        self.assertEqual(codigo_natureza("339030"), "3.3.90.30.00")
        self.assertEqual(codigo_natureza("3.3.90.39.00 — SERVIÇOS"), "3.3.90.39.00")
        self.assertEqual(codigo_natureza("Não informada"), "")
        regras = regras_assumidos()
        self.assertEqual(classificar("3.3.90.46.00", regras), ("servicos", "alimentacao", True))
        self.assertEqual(classificar("", regras)[0], "servicos")


class ContratoPublicado(unittest.TestCase):
    def test_contrato_versionado_e_reconciliado_em_todos_os_anos(self):
        arquivos = [RAIZ / "data" / "assumidos.json"] + sorted((RAIZ / "data" / "anos").glob("*/assumidos.json"))
        self.assertGreaterEqual(len(arquivos), 2)
        for arq in arquivos:
            doc = ler(arq)
            self.assertEqual(doc["schemaVersion"], 1, arq)
            base_arq = arq.parent / "base.json"
            validar_assumidos(doc, str(arq), ler(base_arq)["orc"]["bruto"])

    def test_gerado_so_com_os_dados_publicados_bate_com_o_commitado(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp) / "data"
            shutil.copytree(RAIZ / "data", dados)
            for arq in [dados / "assumidos.json", *dados.glob("anos/*/assumidos.json")]:
                arq.unlink()
            gerar_assumidos(dados, {})
            for arq in [dados / "assumidos.json", *sorted(dados.glob("anos/*/assumidos.json"))]:
                rel = arq.relative_to(dados)
                self.assertEqual(ler(arq), ler(RAIZ / "data" / rel), str(rel))

    def test_schema_do_site_recusa_contrato_quebrado(self):
        with tempfile.TemporaryDirectory() as tmp:
            dados = Path(tmp) / "data"
            shutil.copytree(RAIZ / "data", dados)
            self.assertEqual(validar_pasta(dados), [])
            doc = ler(dados / "assumidos.json")
            doc["faixas"][0]["bruto"] += 1
            (dados / "assumidos.json").write_text(json.dumps(doc), encoding="utf-8")
            self.assertTrue(validar_pasta(dados))
            doc["schemaVersion"] = 99
            (dados / "assumidos.json").write_text(json.dumps(doc), encoding="utf-8")
            self.assertTrue(any("schemaVersion" in e for e in validar_pasta(dados)))

    def test_ausencia_de_dados_da_erro_claro(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                gerar_assumidos(Path(tmp), {"exercicio": 2026})
        vazio = montar_assumidos(_pag([]), {"orc": {"bruto": 0, "n": 0}}, 2026)
        self.assertEqual(sum(f["bruto"] for f in vazio["faixas"]), 0)
        validar_assumidos(vazio)


class MunicipioFicticio(unittest.TestCase):
    def test_csv_ficticio_gera_assumidos_sem_nome_de_cidade(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            cfg = _config_fixture(pasta, _csv_fixture(pasta))
            executar(cfg, pasta)
            doc = ler(pasta / "data" / "assumidos.json")
            base = ler(pasta / "data" / "base.json")
            self.assertEqual(doc["orc"]["bruto"], base["orc"]["bruto"])
            self.assertEqual(sum(f["bruto"] for f in doc["faixas"]), base["orc"]["bruto"])
            self.assertEqual(doc["foraDoOrcamento"]["bruto"], 5000)
            validar_assumidos(doc, "assumidos.json", base["orc"]["bruto"])
            self.assertEqual(validar_pasta(pasta / "data"), [])
        texto = (json.dumps(doc, ensure_ascii=False) + (RAIZ / "pipeline" / "assumidos.py").read_text(encoding="utf-8")
                 + (RAIZ / "pipeline" / "regras.json").read_text(encoding="utf-8")
                 + (RAIZ / "assumidos.html").read_text(encoding="utf-8")).lower()
        self.assertNotIn("paul", texto)
