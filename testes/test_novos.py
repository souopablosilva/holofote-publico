"""Diff de alertas novos e a decisão da atualização semanal. Sem rede."""
import json
import tempfile
import unittest
from pathlib import Path

from pipeline.atualizacao import (
    comandos_publicacao,
    deve_rodar,
    escrever_saida,
    ha_mudanca,
    texto_falha,
)
from pipeline.cortesia import repetir
from pipeline.novos import diferenca, gravar, ids_de
from pipeline.run import executar


class Diff(unittest.TestCase):
    def test_sem_arquivo_anterior_nao_marca_o_ano_inteiro(self):
        self.assertEqual(diferenca(None, ["a", "b"]), [])

    def test_so_o_id_que_entrou(self):
        self.assertEqual(diferenca({"a", "b"}, ["b", "c", "a"]), ["c"])

    def test_gravar_e_ler(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "data").mkdir()
            (raiz / "data" / "alertas.json").write_text(json.dumps({"itens": [{"id": "velho-1"}]}), encoding="utf-8")
            self.assertEqual(ids_de(raiz / "data" / "alertas.json"), {"velho-1"})
            doc = gravar(raiz, ["novo-2"], "14/12/2026")
            self.assertEqual(doc["atualizado_em"], "2026-12-14")
            self.assertEqual(doc["ids"], ["novo-2"])
            self.assertIsNone(ids_de(raiz / "data" / "nao.json"))


class Decisao(unittest.TestCase):
    def test_agenda_desligada_nao_roda(self):
        self.assertFalse(deve_rodar({"habilitada": False}, "schedule"))
        self.assertTrue(deve_rodar({"habilitada": False}, "workflow_dispatch"))
        self.assertTrue(deve_rodar({"habilitada": True}, "schedule"))

    def test_saida_do_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "out"
            escrever_saida({"habilitada": False, "municipio": "municipios/x.json"}, "schedule", destino)
            self.assertIn("seguir=false", destino.read_text(encoding="utf-8"))
            escrever_saida({"habilitada": False, "municipio": "municipios/x.json"}, "workflow_dispatch", destino)
            texto = destino.read_text(encoding="utf-8")
            self.assertIn("seguir=true", texto)
            self.assertIn("municipio=municipios/x.json", texto)

    def test_motivo_da_falha(self):
        self.assertIn("totais não bateram", texto_falha("Os totais não bateram:\n- pagamentos: 1"))
        self.assertIn("fonte não respondeu", texto_falha("Falha ao consultar https://exemplo.invalid"))
        self.assertIn("suíte falhou", texto_falha(""))

    def test_sem_mudanca_nao_abre_pr(self):
        self.assertFalse(ha_mudanca(""))
        self.assertFalse(ha_mudanca("\n"))
        self.assertTrue(ha_mudanca(" M data/alertas.json\n"))

    def test_publicacao_nao_empurra_o_main(self):
        for cmd in comandos_publicacao("atualizacao/20261214-1100"):
            texto = " ".join(cmd)
            self.assertNotIn("origin main", texto)
            self.assertNotIn("HEAD:main", texto)
            self.assertNotEqual(cmd[:3], ["git", "push", "origin"])
        texto = Path(__file__).resolve().parents[1].joinpath(".github/workflows/atualizacao.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch", texto)
        self.assertIn("cron:", texto)
        self.assertIn("pipeline.atualizacao publicar", texto)
        self.assertIn("pipeline.atualizacao falha", texto)
        self.assertNotIn("git push origin main", texto)
        self.assertNotIn("git push origin HEAD:main", texto)


class Cortesia(unittest.TestCase):
    def test_tenta_de_novo_e_espera(self):
        chamadas = []

        def fn():
            chamadas.append(1)
            if len(chamadas) < 3:
                raise TimeoutError("ocupado")
            return "ok"

        esperas = []
        self.assertEqual(repetir(fn, tentativas=4, espera=lambda i: esperas.append(i) or 0), "ok")
        self.assertEqual(len(chamadas), 3)
        self.assertEqual(esperas, [0, 1])


class PipelineMarcaNovo(unittest.TestCase):
    def _cfg(self, pasta, csv_path):
        return {
            "id": "vila",
            "nome": "Vila Teste",
            "uf": "SP",
            "exercicio": 2026,
            "populacao": 1000,
            "documentos": {"prefeitura": "00000000000191", "folha": ["00000000000191"], "previdencia": []},
            "portal": {"nome": "Portal", "url": "https://exemplo.invalid"},
            "fonte": {"tipo": "csv", "arquivo": str(csv_path)},
            "cnpj": {"habilitado": False},
            "ia": {"habilitada": False},
            "textos": {"marca": "Holofote Público", "marca_sufixo": "Vila", "disclaimer": "Teste", "rodape": "Teste de {nome}."},
            "sincronizado_em": "14/12/2026",
        }

    def test_segunda_rodada_marca_so_o_alerta_novo(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            csv = pasta / "pagamentos.csv"
            cabeca = "id,data,valor,descontos,liquido,documento,nome,descricao,funcao,subfuncao,orgao,natureza,elemento,fonte,modalidade,processo,empenho,exercicio,programa,acao,tipo,banco\n"
            csv.write_text(
                cabeca + "1,2026-03-16,1000.00,0,1000.00,11222333000181,Mercearia,Material de expediente,Administração,Geral,Secretaria,339030,,01,Pregão,1/2026,10,2026,,,orcamentaria,\n",
                encoding="utf-8",
            )
            executar(self._cfg(pasta, csv), pasta)
            primeiro = json.loads((pasta / "data" / "novos.json").read_text(encoding="utf-8"))
            self.assertEqual(primeiro["ids"], [])
            self.assertEqual(primeiro["rotulo"], "14/12/2026")
            csv.write_text(
                cabeca
                + "1,2026-03-16,1000.00,0,1000.00,11222333000181,Mercearia,Material de expediente,Administração,Geral,Secretaria,339030,,01,Pregão,1/2026,10,2026,,,orcamentaria,\n"
                + "99,2026-06-10,20000.00,0,20000.00,11222333000181,Estelar Iluminacao,Decoração natalina da praça,Urbanismo,Turismo,Secretaria,339039,,01,Pregão,168/2025,20,2026,,,orcamentaria,\n",
                encoding="utf-8",
            )
            executar(self._cfg(pasta, csv), pasta)
            segundo = json.loads((pasta / "data" / "novos.json").read_text(encoding="utf-8"))
            self.assertIn("objeto_chamativo-99", segundo["ids"])
            self.assertNotIn("velho-1", segundo["ids"])
