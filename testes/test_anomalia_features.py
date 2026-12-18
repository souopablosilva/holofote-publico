"""Testes da montagem de features do experimento de anomalia (sem rede, sem sklearn)."""
import unittest
from pathlib import Path

from experimentos.anomalia.features import montar_features, preparar_matriz


def _pag(i, data, bruto, doc="11222333000181", **extra):
    base = {
        "id": i,
        "data": data,
        "bruto": bruto,
        "doc": doc,
        "nome": "FORNECEDOR TESTE",
        "descricao": "Serviço de exemplo",
        "area": "Saúde",
        "area_slug": "saude",
        "sub": "Atenção básica",
        "elemento": "3.3.90.39.00",
        "natureza": "3.3.90.39.00 — OUTROS SERVIÇOS",
        "familia": "dispensa",
        "familia_grupo": "dispensa",
        "modalidade": "Dispensa",
        "ano": data // 10000,
        "bucket": "fornecedor",
    }
    base.update(extra)
    return base


class TestAnomaliaFeatures(unittest.TestCase):
    def test_historico_so_com_pagamentos_anteriores(self):
        # bruto em centavos: 100 → R$ 1,00; 200 → R$ 2,00; etc.
        pags = [
            _pag(1, 20240110, 100, doc="AAA"),
            _pag(2, 20240120, 200, doc="AAA"),
            _pag(3, 20240120, 300, doc="AAA"),  # mesmo dia, id maior
            _pag(4, 20240201, 400, doc="AAA"),
        ]
        feats = montar_features(pags)
        self.assertEqual([f["id"] for f in feats], [1, 2, 3, 4])

        self.assertEqual(feats[0]["forn_n_anteriores"], 0.0)
        self.assertIsNone(feats[0]["razao_valor_mediana_forn"])
        self.assertEqual(feats[0]["forn_total_anterior_reais"], 0.0)

        # Pagamento 2: só viu o de R$ 1,00
        self.assertEqual(feats[1]["forn_n_anteriores"], 1.0)
        self.assertAlmostEqual(feats[1]["forn_total_anterior_reais"], 1.0)
        self.assertAlmostEqual(feats[1]["razao_valor_mediana_forn"], 2.0 / 1.0)

        # Pagamento 3: mesmo dia que o 2, mas id maior — o 2 já conta (ordem por data, id).
        self.assertEqual(feats[2]["forn_n_anteriores"], 2.0)
        self.assertAlmostEqual(feats[2]["forn_total_anterior_reais"], 3.0)

        # Pagamento 4: mediana dos três anteriores (1, 2, 3) = 2
        self.assertEqual(feats[3]["forn_n_anteriores"], 3.0)
        self.assertAlmostEqual(feats[3]["razao_valor_mediana_forn"], 4.0 / 2.0)

    def test_sem_vazamento_entre_fornecedores(self):
        pags = [
            _pag(1, 20240110, 1000_00, doc="A"),
            _pag(2, 20240111, 50_00, doc="B"),
        ]
        feats = montar_features(pags)
        self.assertEqual(feats[1]["forn_n_anteriores"], 0.0)
        self.assertEqual(feats[1]["forn_total_anterior_reais"], 0.0)

    def test_mediana_elemento_area_so_anterior(self):
        pags = [
            _pag(1, 20240101, 100_00, doc="A", elemento="E1", area_slug="saude"),
            _pag(2, 20240102, 300_00, doc="B", elemento="E1", area_slug="saude"),
            _pag(3, 20240103, 500_00, doc="C", elemento="E1", area_slug="educacao"),
        ]
        feats = montar_features(pags)
        self.assertIsNone(feats[0]["razao_valor_mediana_elem_area"])
        self.assertAlmostEqual(feats[1]["razao_valor_mediana_elem_area"], 3.0 / 1.0)
        # Mesmo elemento, outra área → grupo distinto
        self.assertIsNone(feats[2]["razao_valor_mediana_elem_area"])

    def test_idade_fornecedor_em_dias(self):
        pags = [
            _pag(1, 20240101, 100_00, doc="A"),
            _pag(2, 20240111, 100_00, doc="A"),
        ]
        feats = montar_features(pags)
        self.assertEqual(feats[0]["forn_idade_dias"], 0.0)
        self.assertEqual(feats[1]["forn_idade_dias"], 10.0)

    def test_cnpj_cache_opcional(self):
        pags = [_pag(1, 20240601, 100_00, doc="11222333000181")]
        cache = {
            "11222333000181": {
                "abertura": "2020-01-01",
                "mei": True,
            }
        }
        feats = montar_features(pags, cache)
        self.assertEqual(feats[0]["tem_cnpj_cache"], 1.0)
        self.assertEqual(feats[0]["cnpj_mei"], 1.0)
        self.assertGreater(feats[0]["cnpj_idade_dias"], 1000)

        feats_sem = montar_features(pags, {})
        self.assertEqual(feats_sem[0]["tem_cnpj_cache"], 0.0)
        self.assertIsNone(feats_sem[0]["cnpj_idade_dias"])

    def test_preparar_matriz_imputa_razao_ausente(self):
        pags = [_pag(1, 20240101, 100_00)]
        feats = montar_features(pags)
        matriz, nomes, mapas = preparar_matriz(feats, ajustar_freq=True)
        self.assertEqual(len(matriz), 1)
        self.assertEqual(len(matriz[0]), len(nomes))
        # razão forn sem histórico → log1p(1.0) = log(2)
        import math
        idx = nomes.index("log_razao_valor_mediana_forn")
        self.assertAlmostEqual(matriz[0][idx], math.log1p(1.0))
        self.assertIn("area", mapas)

    def test_freq_do_treino_nao_olha_teste(self):
        treino = montar_features([
            _pag(1, 20240101, 100_00, area_slug="saude", sub="A", elemento="E1"),
            _pag(2, 20240102, 100_00, area_slug="saude", sub="A", elemento="E1"),
        ])
        teste = montar_features([
            _pag(3, 20250101, 100_00, area_slug="cultura", sub="B", elemento="E9"),
        ])
        _, _, mapas = preparar_matriz(treino, ajustar_freq=True)
        mat_te, nomes, _ = preparar_matriz(
            teste,
            freq_area=mapas["area"],
            freq_sub=mapas["sub"],
            freq_elemento=mapas["elemento"],
            ajustar_freq=False,
        )
        self.assertEqual(mat_te[0][nomes.index("freq_area")], 0.0)
        self.assertEqual(mat_te[0][nomes.index("freq_sub")], 0.0)
        self.assertEqual(mat_te[0][nomes.index("freq_elemento")], 0.0)

    def test_log_valor(self):
        import math
        feats = montar_features([_pag(1, 20240101, 1_000_000)])  # R$ 10.000
        self.assertAlmostEqual(feats[0]["log_valor"], math.log1p(10000.0))

    def test_n_similares_nao_conta_o_atual(self):
        pags = [
            _pag(1, 20240101, 100_000, doc="A"),  # R$ 1.000
            _pag(2, 20240201, 110_000, doc="A"),  # ~mesmo valor
            _pag(3, 20240301, 105_000, doc="A"),
            _pag(4, 20240401, 500_000, doc="A"),  # bem diferente
        ]
        feats = montar_features(pags)
        self.assertEqual(feats[0]["forn_n_similares"], 0.0)
        self.assertEqual(feats[1]["forn_n_similares"], 1.0)
        self.assertEqual(feats[2]["forn_n_similares"], 2.0)
        self.assertEqual(feats[3]["forn_n_similares"], 0.0)


class TestAnomaliaCarregar(unittest.TestCase):
    def test_decodifica_pag_json_publicado(self):
        from experimentos.anomalia.carregar import carregar_ano, raiz_repo, so_fornecedor

        raiz = raiz_repo(Path(__file__))
        pags = carregar_ano(2026, raiz)
        self.assertGreater(len(pags), 1000)
        forn = so_fornecedor(pags)
        self.assertTrue(all(p["bucket"] == "fornecedor" for p in forn))
        self.assertTrue(all(p["bruto"] > 0 for p in forn))
        amostra = forn[0]
        for campo in ("id", "data", "doc", "nome", "familia", "natureza", "elemento", "area_slug"):
            self.assertIn(campo, amostra)


if __name__ == "__main__":
    unittest.main()
