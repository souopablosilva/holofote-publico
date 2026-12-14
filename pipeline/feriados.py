"""Feriados nacionais. Carnaval não entra: não é feriado federal."""
from datetime import date, timedelta


def pascoa(ano):
    a = ano % 19
    b = ano // 100
    c = ano % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def nacionais(ano):
    p = pascoa(ano)
    fixos = [
        (1, 1, "Ano Novo"),
        (4, 21, "Tiradentes"),
        (5, 1, "Dia do Trabalho"),
        (9, 7, "Independência"),
        (10, 12, "Nossa Senhora Aparecida"),
        (11, 2, "Finados"),
        (11, 15, "Proclamação da República"),
        (12, 25, "Natal"),
    ]
    dias = {date(ano, m, d): nome for m, d, nome in fixos}
    dias[p - timedelta(days=2)] = "Sexta-feira Santa"
    dias[p + timedelta(days=60)] = "Corpus Christi"
    return dias


def nome_feriado(dia, extras=None):
    tabela = nacionais(dia.year)
    for iso, nome in (extras or {}).items():
        tabela[date.fromisoformat(iso)] = nome
    return tabela.get(dia)
