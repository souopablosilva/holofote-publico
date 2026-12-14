"""Adaptador só para o teste do contrato. Não fica na pasta de fontes.

Devolve um pagamento sem o campo bruto, para o comando mostrar a falha.
"""

TIPO = "quebrado"


def pagamentos(cfg, raiz):
    del cfg, raiz
    return [{
        "id": 1,
        "data": 20260102,
        "descontos": 0,
        "liquido": 100,
        "doc": "00000000000191",
        "nome": "Exemplo sem valor",
        "descricao": "Pagamento de teste, de propósito incompleto.",
        "area": "Administração",
        "area_slug": "administracao",
        "bucket": "fornecedor",
        "tipo": "orcamentaria",
    }]
