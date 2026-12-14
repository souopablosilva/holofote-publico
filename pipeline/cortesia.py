"""Poucas tentativas, com espera, quando a fonte falha no meio.

Quem já tem o arquivo em cache não chama a rede. A espera só acontece
entre uma falha e a próxima tentativa.
"""
import time


def repetir(fn, tentativas=4, espera=None):
    """Devolve o retorno de fn. Espera(i) são os segundos antes da tentativa i+1."""
    ultimo = None
    for i in range(tentativas):
        try:
            return fn()
        except Exception as exc:
            ultimo = exc
            if i + 1 >= tentativas:
                break
            time.sleep(espera(i) if espera else 2 ** i)
    raise ultimo
