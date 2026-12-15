"""Cada regra com um caso que dispara e um que não dispara."""
import unittest

from pipeline.alertas import (
    PADRAO,
    regra_concentracao,
    regra_crescimento,
    regra_dezembro,
    regra_dispensa,
    regra_fim_de_semana,
    regra_fracionamento,
    regra_mediana,
    regra_objeto,
    regra_pico_eleitoral,
    regra_repetido,
    regra_repentino,
    regra_sem_processo,
    regras_cnpj,
)
from pipeline.ia import _id_curto, aplicar, chave_descricao

from testes.apoio import copia, linguagem, pagamento


def _regras(alertas):
    return {a["regra"] for a in alertas}


def _ok(alerta):
    assert linguagem(alerta), alerta.get("porque")


class ObjetoChamativo(unittest.TestCase):
    def test_show_dispara(self):
        p = pagamento(descricao="Show artístico da banda no aniversário da cidade", bruto=2_000_000)
        achados = regra_objeto([p], PADRAO["objeto_chamativo"])
        self.assertEqual(_regras(achados), {"objeto_chamativo"})
        _ok(achados[0])

    def test_neonatal_e_valor_baixo_nao_disparam(self):
        neonatal = pagamento(descricao="Máscara neonatal para a UTI", bruto=5_000_000)
        barato = pagamento(id=2, descricao="Show artístico em sala pequena", bruto=100_000)
        self.assertEqual(regra_objeto([neonatal, barato], PADRAO["objeto_chamativo"]), [])


class AcimaDaMediana(unittest.TestCase):
    def test_um_pagamento_muito_maior_dispara(self):
        base = pagamento(descricao="Reposicao de medicamento basico da farmacia municipal")
        itens = [copia(base, id=i, bruto=100_000) for i in range(1, 7)]
        fora = copia(base, id=9, bruto=2_000_000)
        achados = regra_mediana(itens + [fora], PADRAO["acima_da_mediana"], set())
        self.assertEqual(_regras(achados), {"acima_da_mediana"})
        _ok(achados[0])

    def test_parcelas_grandes_repetidas_nao_disparam(self):
        base = pagamento(descricao="Reposicao de medicamento basico da farmacia municipal")
        itens = [copia(base, id=i, bruto=2_000_000) for i in range(1, 5)]
        itens += [copia(base, id=i, bruto=100_000) for i in range(5, 8)]
        self.assertEqual(regra_mediana(itens, PADRAO["acima_da_mediana"], set()), [])


class Fracionamento(unittest.TestCase):
    def test_tres_dispensas_logo_abaixo_do_limite(self):
        valor = 6_200_000
        itens = [
            pagamento(id=i, data=data, bruto=valor, familia="dispensa", processo=f"{i}/2026")
            for i, data in enumerate((20260110, 20260210, 20260310), start=1)
        ]
        achados = regra_fracionamento(itens, PADRAO["fracionamento"])
        self.assertEqual(_regras(achados), {"fracionamento"})
        _ok(achados[0])

    def test_dois_pagamentos_nao_disparam(self):
        valor = 6_200_000
        itens = [
            pagamento(id=i, data=20260110 + i, bruto=valor, familia="dispensa")
            for i in range(1, 3)
        ]
        self.assertEqual(regra_fracionamento(itens, PADRAO["fracionamento"]), [])


class DispensaConcentrada(unittest.TestCase):
    def test_quase_tudo_sem_disputa(self):
        itens = [pagamento(id=i, bruto=200_000_000, familia="dispensa") for i in range(1, 4)]
        achados = regra_dispensa(itens, PADRAO["dispensa_concentrada"])
        self.assertEqual(_regras(achados), {"dispensa_concentrada"})
        _ok(achados[0])

    def test_concessionaria_de_luz_nao_dispara(self):
        itens = [
            pagamento(id=i, nome="COMPANHIA PAULISTA DE FORCA E LUZ", bruto=200_000_000, familia="dispensa")
            for i in range(1, 4)
        ]
        self.assertEqual(regra_dispensa(itens, PADRAO["dispensa_concentrada"]), [])


class Concentracao(unittest.TestCase):
    def test_fatia_grande_sem_disputa(self):
        grande = [pagamento(id=i, bruto=200_000_000, familia="dispensa") for i in range(1, 3)]
        outro = pagamento(id=9, doc="99888777000166", nome="OUTRA EMPRESA LTDA", bruto=50_000_000)
        total = sum(p["bruto"] for p in grande + [outro])
        achados = regra_concentracao(grande + [outro], PADRAO["concentracao"], total)
        self.assertEqual(_regras(achados), {"concentracao"})
        _ok(achados[0])

    def test_fatia_pequena_nao_dispara(self):
        itens = [pagamento(bruto=400_000_000, familia="dispensa"), pagamento(id=2, doc="99888777000166", nome="OUTRA", bruto=20_000_000_000)]
        total = sum(p["bruto"] for p in itens)
        self.assertEqual(regra_concentracao(itens, PADRAO["concentracao"], total), [])


class SemProcesso(unittest.TestCase):
    def test_dispensa_sem_numero(self):
        p = pagamento(bruto=5_000_000, familia="dispensa", processo="")
        achados = regra_sem_processo([p], PADRAO["sem_processo"])
        self.assertEqual(_regras(achados), {"sem_processo"})
        _ok(achados[0])

    def test_com_processo_nao_dispara(self):
        p = pagamento(bruto=5_000_000, familia="dispensa", processo="88/2026")
        self.assertEqual(regra_sem_processo([p], PADRAO["sem_processo"]), [])


class FimDeSemana(unittest.TestCase):
    def test_sabado(self):
        p = pagamento(data=20260314, bruto=2_000_000)
        achados = regra_fim_de_semana([p], PADRAO["fim_de_semana"], {})
        self.assertEqual(_regras(achados), {"fim_de_semana"})
        _ok(achados[0])

    def test_dia_util_nao_dispara(self):
        p = pagamento(data=20260316, bruto=2_000_000)
        self.assertEqual(regra_fim_de_semana([p], PADRAO["fim_de_semana"], {}), [])


class PicoDezembro(unittest.TestCase):
    def test_dezembro_bem_acima_da_media(self):
        comuns = [pagamento(id=m, data=20260000 + m * 100 + 15, bruto=1_000_000) for m in (3, 6, 9)]
        dez = pagamento(id=12, data=20261210, bruto=20_000_000, descricao="Servico de limpeza no fim do ano")
        achados = regra_dezembro(comuns + [dez], PADRAO["pico_dezembro"], {"periodo_fim": 20261231})
        self.assertEqual(_regras(achados), {"pico_dezembro"})
        _ok(achados[0])

    def test_rateio_nao_dispara(self):
        comuns = [pagamento(id=m, data=20260000 + m * 100 + 15, bruto=1_000_000) for m in (3, 6, 9)]
        dez = pagamento(id=12, data=20261210, bruto=20_000_000, descricao="Rateio do consorcio de saude")
        self.assertEqual(regra_dezembro(comuns + [dez], PADRAO["pico_dezembro"], {"periodo_fim": 20261231}), [])


class ValorRepetido(unittest.TestCase):
    def test_quatro_vezes_o_mesmo_valor(self):
        itens = [pagamento(id=i, data=20260201 + i, bruto=2_000_000, familia="dispensa") for i in range(1, 5)]
        achados = regra_repetido(itens, PADRAO["valor_repetido"])
        self.assertEqual(_regras(achados), {"valor_repetido"})
        _ok(achados[0])

    def test_duas_vezes_nao_dispara(self):
        itens = [pagamento(id=i, data=20260201 + i, bruto=2_000_000, familia="dispensa") for i in range(1, 3)]
        self.assertEqual(regra_repetido(itens, PADRAO["valor_repetido"]), [])


class FornecedorRepentino(unittest.TestCase):
    def test_so_no_fim_do_periodo(self):
        p = pagamento(data=20261120, bruto=9_000_000)
        achados = regra_repentino([p], PADRAO["fornecedor_repentino"], {"periodo_fim": 20261210})
        self.assertEqual(_regras(achados), {"fornecedor_repentino"})
        _ok(achados[0])

    def test_pagamento_antigo_nao_dispara(self):
        antigo = pagamento(data=20260201, bruto=1_000_000)
        recente = pagamento(id=2, data=20261120, bruto=9_000_000)
        self.assertEqual(
            regra_repentino([antigo, recente], PADRAO["fornecedor_repentino"], {"periodo_fim": 20261210}),
            [],
        )


class CrescimentoRepentino(unittest.TestCase):
    def test_salta_de_um_ano_para_o_outro(self):
        antes = pagamento(id=1, data=20250601, ano=2025, bruto=20_000_000)
        agora = pagamento(id=2, data=20260601, ano=2026, bruto=80_000_000)
        cfg = {"exercicio": 2026}
        achados = regra_crescimento([antes, agora], PADRAO["crescimento_repentino"], cfg, ano_alvo=2026)
        self.assertEqual(_regras(achados), {"crescimento_repentino"})
        _ok(achados[0])

    def test_dobrar_nao_dispara(self):
        antes = pagamento(id=1, data=20250601, ano=2025, bruto=20_000_000)
        agora = pagamento(id=2, data=20260601, ano=2026, bruto=40_000_000)
        cfg = {"exercicio": 2026}
        self.assertEqual(
            regra_crescimento([antes, agora], PADRAO["crescimento_repentino"], cfg, ano_alvo=2026),
            [],
        )

    def test_sem_ano_anterior_nao_dispara(self):
        agora = pagamento(id=2, data=20260601, ano=2026, bruto=80_000_000)
        self.assertEqual(
            regra_crescimento([agora], PADRAO["crescimento_repentino"], {"exercicio": 2026}, anterior={}, ano_alvo=2026),
            [],
        )


class PicoPreEleitoral(unittest.TestCase):
    def _cfg(self):
        return {
            "exercicio": 2024,
            "eleicoes": [{"ano": 2024, "tipo": "municipal", "rotulo": "Eleição municipal", "meses_pre": [7, 8, 9]}],
        }

    def test_meses_antes_da_eleicao_disparam(self):
        itens = []
        for i, mes in enumerate((3, 6), start=1):
            itens.append(pagamento(id=i, data=20240000 + mes * 100 + 10, ano=2024, bruto=2_000_000))
        for i, mes in enumerate((7, 8, 9), start=3):
            itens.append(pagamento(id=i, data=20240000 + mes * 100 + 10, ano=2024, bruto=15_000_000))
        achados = regra_pico_eleitoral(itens, PADRAO["pico_pre_eleitoral"], self._cfg())
        self.assertEqual(_regras(achados), {"pico_pre_eleitoral"})
        _ok(achados[0])
        self.assertIn("eleição municipal", achados[0]["porque"])

    def test_ano_sem_eleicao_nao_dispara(self):
        itens = []
        for i, mes in enumerate((3, 6), start=1):
            itens.append(pagamento(id=i, data=20230000 + mes * 100 + 10, ano=2023, bruto=2_000_000))
        for i, mes in enumerate((7, 8, 9), start=3):
            itens.append(pagamento(id=i, data=20230000 + mes * 100 + 10, ano=2023, bruto=15_000_000))
        cfg = {"exercicio": 2023, "eleicoes": [{"ano": 2024, "tipo": "municipal", "rotulo": "Eleição municipal", "meses_pre": [7, 8, 9]}]}
        self.assertEqual(regra_pico_eleitoral(itens, PADRAO["pico_pre_eleitoral"], cfg), [])


class RegrasCnpj(unittest.TestCase):
    def _pagamentos(self, bruto=20_000_000):
        return [pagamento(bruto=bruto, familia="dispensa")]

    def test_empresa_recente(self):
        mapa = {"11222333000181": {"abertura": "2025-06-01", "mei": False, "cnae": "6201", "socios": [], "endereco": ""}}
        achados = regras_cnpj(self._pagamentos(), mapa, {})
        self.assertIn("empresa_recente", _regras(achados))
        _ok(next(a for a in achados if a["regra"] == "empresa_recente"))

    def test_empresa_antiga_nao_dispara_recente(self):
        mapa = {"11222333000181": {"abertura": "2010-01-01", "mei": False, "cnae": "6201", "socios": [], "endereco": ""}}
        achados = regras_cnpj(self._pagamentos(), mapa, {})
        self.assertNotIn("empresa_recente", _regras(achados))

    def test_mei_acima_do_teto(self):
        mapa = {"11222333000181": {"abertura": "2018-01-01", "mei": True, "cnae": "6201", "socios": [], "endereco": ""}}
        achados = regras_cnpj(self._pagamentos(9_000_000), mapa, {})
        self.assertIn("mei_valor_alto", _regras(achados))

    def test_nao_mei_nao_dispara(self):
        mapa = {"11222333000181": {"abertura": "2018-01-01", "mei": False, "cnae": "6201", "socios": [], "endereco": ""}}
        achados = regras_cnpj(self._pagamentos(9_000_000), mapa, {})
        self.assertNotIn("mei_valor_alto", _regras(achados))

    def test_cnae_de_restaurante_em_compra_de_remedio(self):
        mapa = {"11222333000181": {"abertura": "2018-01-01", "mei": False, "cnae": "5611", "cnae_descricao": "Restaurante", "socios": [], "endereco": ""}}
        p = pagamento(bruto=6_000_000, descricao="Aquisicao de medicamento hospitalar")
        achados = regras_cnpj([p], mapa, {})
        self.assertIn("cnae_incompativel", _regras(achados))

    def test_cnae_compativel_nao_dispara(self):
        mapa = {"11222333000181": {"abertura": "2018-01-01", "mei": False, "cnae": "4771", "socios": [], "endereco": ""}}
        p = pagamento(bruto=6_000_000, descricao="Aquisicao de medicamento hospitalar")
        achados = regras_cnpj([p], mapa, {})
        self.assertNotIn("cnae_incompativel", _regras(achados))

    def test_socios_em_comum(self):
        a = pagamento(bruto=10_000_000)
        b = pagamento(id=2, doc="99888777000166", nome="OUTRA OFICINA LTDA", bruto=10_000_000)
        mapa = {
            a["doc"]: {"socios": ["Maria Exemplar da Silva"], "endereco": ""},
            b["doc"]: {"socios": ["Maria Exemplar da Silva"], "endereco": ""},
        }
        achados = regras_cnpj([a, b], mapa, {})
        self.assertIn("socios_em_comum", _regras(achados))

    def test_socio_sozinho_nao_dispara(self):
        a = pagamento(bruto=10_000_000)
        mapa = {a["doc"]: {"socios": ["Maria Exemplar da Silva"], "endereco": ""}}
        achados = regras_cnpj([a], mapa, {})
        self.assertNotIn("socios_em_comum", _regras(achados))

    def test_mesmo_endereco(self):
        a = pagamento(bruto=10_000_000)
        b = pagamento(id=2, doc="99888777000166", nome="OUTRA OFICINA LTDA", bruto=10_000_000)
        mapa = {
            a["doc"]: {"socios": [], "endereco": "Rua das Flores 10, Centro"},
            b["doc"]: {"socios": [], "endereco": "Rua das Flores 10, Centro"},
        }
        achados = regras_cnpj([a, b], mapa, {})
        self.assertIn("mesmo_endereco", _regras(achados))

    def test_endereco_sem_numero_nao_dispara(self):
        a = pagamento(bruto=10_000_000)
        b = pagamento(id=2, doc="99888777000166", nome="OUTRA OFICINA LTDA", bruto=10_000_000)
        mapa = {
            a["doc"]: {"socios": [], "endereco": "Rua das Flores s/n"},
            b["doc"]: {"socios": [], "endereco": "Rua das Flores s/n"},
        }
        achados = regras_cnpj([a, b], mapa, {})
        self.assertNotIn("mesmo_endereco", _regras(achados))


class CamadaIaArquivo(unittest.TestCase):
    def _rotulo(self, descricao, **troca):
        chave = _id_curto(chave_descricao(descricao))
        rotulo = {
            "chave": chave,
            "essencial": False,
            "valor_compativel": False,
            "nota": 80,
            "justificativa": "O texto descreve festa, e o valor não cabe numa compra pequena.",
        }
        rotulo.update(troca)
        return {chave: rotulo}

    def test_nota_alta_cria_alerta(self):
        desc = "Decoracao natalina da praca central com iluminacao"
        p = pagamento(descricao=desc, bruto=3_000_000)
        achados = aplicar([], [p], self._rotulo(desc), {"ia": {"habilitada": True, "nota_minima": 60, "peso": 0.35}})
        self.assertEqual(_regras(achados), {"ia_objeto"})
        self.assertIn("ia", achados[0]["camadas"])
        _ok(achados[0])

    def test_nota_baixa_nao_cria_alerta(self):
        desc = "Reposicao de medicamento da farmacia"
        p = pagamento(descricao=desc, bruto=3_000_000)
        rotulo = self._rotulo(desc, essencial=True, valor_compativel=True, nota=10)
        self.assertEqual(aplicar([], [p], rotulo, {"ia": {"habilitada": True}}), [])

    def test_nota_entra_na_severidade_do_alerta_que_ja_existia(self):
        desc = "Show artístico da banda no aniversário da cidade"
        p = pagamento(descricao=desc, bruto=2_000_000)
        base = regra_objeto([p], PADRAO["objeto_chamativo"])
        antes = base[0]["severidade"]
        rotulo = self._rotulo(desc, nota=90, essencial=False, valor_compativel=True)
        achados = aplicar(base, [p], rotulo, {"ia": {"habilitada": True, "peso": 0.35, "nota_minima": 60}})
        misturado = next(a for a in achados if a["regra"] == "objeto_chamativo")
        self.assertIn("ia", misturado["camadas"])
        self.assertNotEqual(misturado["severidade"], antes)
