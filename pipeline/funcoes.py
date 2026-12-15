"""Funções e subfunções do orçamento público (Portaria MOG 42/1999 e atualizações).

O nome que o portal põe em "Função" às vezes é a subfunção. A tabela abaixo é nacional:
não é de um município. A config pode acrescentar apelidos em `funcoes_alias`.
"""
import re
import unicodedata

FUNCOES = [
    ("Legislativa", "legislativa"),
    ("Judiciária", "judiciaria"),
    ("Essencial à Justiça", "essencial-a-justica"),
    ("Administração", "administracao"),
    ("Defesa Nacional", "defesa-nacional"),
    ("Segurança Pública", "seguranca-publica"),
    ("Relações Exteriores", "relacoes-exteriores"),
    ("Assistência Social", "assistencia-social"),
    ("Previdência Social", "previdencia-social"),
    ("Saúde", "saude"),
    ("Trabalho", "trabalho"),
    ("Educação", "educacao"),
    ("Cultura", "cultura"),
    ("Direitos da Cidadania", "direitos-da-cidadania"),
    ("Urbanismo", "urbanismo"),
    ("Habitação", "habitacao"),
    ("Saneamento", "saneamento"),
    ("Gestão Ambiental", "gestao-ambiental"),
    ("Ciência e Tecnologia", "ciencia-e-tecnologia"),
    ("Agricultura", "agricultura"),
    ("Organização Agrária", "organizacao-agraria"),
    ("Indústria", "industria"),
    ("Comércio e Serviços", "comercio-e-servicos"),
    ("Comunicações", "comunicacoes"),
    ("Energia", "energia"),
    ("Transporte", "transporte"),
    ("Desporto e Lazer", "desporto-e-lazer"),
    ("Encargos Especiais", "encargos-especiais"),
    ("Reserva de Contingência", "reserva-de-contingencia"),
]

# Subfunção (ou apelido comum nos portais) → slug da função.
SUBFUNCOES = {
    "administração geral": "administracao",
    "administração financeira": "administracao",
    "controle interno": "administracao",
    "normatização e fiscalização": "administracao",
    "tecnologia da informação": "administracao",
    "formação de recursos humanos": "administracao",
    "administração de receitas": "administracao",
    "administração de concessões": "administracao",
    "comunicação social": "administracao",
    "policiamento": "seguranca-publica",
    "defesa civil": "seguranca-publica",
    "informação e inteligência": "seguranca-publica",
    "assistência ao idoso": "assistencia-social",
    "assistência à pessoa idosa": "assistencia-social",
    "assistência ao portador de deficiência": "assistencia-social",
    "assistência à pessoa com deficiência": "assistencia-social",
    "assistência à criança e ao adolescente": "assistencia-social",
    "assistência comunitária": "assistencia-social",
    "serviços socioassistenciais": "assistencia-social",
    "ensino fundamental": "educacao",
    "educação infantil": "educacao",
    "ensino médio": "educacao",
    "ensino profissional": "educacao",
    "ensino superior": "educacao",
    "educação básica": "educacao",
    "educação especial": "educacao",
    "alimentação e nutrição": "educacao",
    "desporto comunitário": "desporto-e-lazer",
    "desporto de rendimento": "desporto-e-lazer",
    "lazer": "desporto-e-lazer",
    "infra-estrutura urbana": "urbanismo",
    "infraestrutura urbana": "urbanismo",
    "serviços urbanos": "urbanismo",
    "ordenamento territorial": "urbanismo",
    "habitação urbana": "habitacao",
    "habitação rural": "habitacao",
    "saneamento básico urbano": "saneamento",
    "saneamento básico rural": "saneamento",
    "preservação e conservação ambiental": "gestao-ambiental",
    "controle ambiental": "gestao-ambiental",
    "recuperação de áreas degradadas": "gestao-ambiental",
    "representação judicial e extrajudicial": "essencial-a-justica",
    "outros encargos especiais": "encargos-especiais",
    "serviço da dívida interna": "encargos-especiais",
    "serviço da dívida externa": "encargos-especiais",
    "transferências": "encargos-especiais",
    "direitos individuais, coletivos e difusos": "direitos-da-cidadania",
    "direitos individuais, coletivos e difuso": "direitos-da-cidadania",
    "promoção comercial": "comercio-e-servicos",
    "turismo": "cultura",
    "difusão cultural": "cultura",
    "patrimônio histórico, artístico e arqueológico": "cultura",
    "assistência hospitalar e ambulatorial": "saude",
    "atenção básica": "saude",
    "vigilância sanitária": "saude",
    "vigilância epidemiológica": "saude",
    "suporte profilático e terapêutico": "saude",
    "transportes coletivos urbanos": "transporte",
    "transporte rodoviário": "transporte",
}


def dobrar(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


SUBFUNCOES = {dobrar(k): v for k, v in SUBFUNCOES.items()}


def slugificar(s):
    s = dobrar(s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "sem-area"


_POR_NOME = {dobrar(nome): (nome, slug) for nome, slug in FUNCOES}
_POR_SLUG = {slug: nome for nome, slug in FUNCOES}
# Portaria MOG 42/1999: o código de dois dígitos da classificação funcional.
_POR_CODIGO = {f"{i + 1:02d}": nome for i, (nome, slug) in enumerate(FUNCOES) if slug != "reserva-de-contingencia"}
_POR_CODIGO["99"] = "Reserva de Contingência"


def texto_da_funcao(funcao, classificacao):
    """Se o campo Função vier com uma subfunção, usa o código nacional.

    Alguns exercícios do mesmo portal gravam a subfunção no lugar da função.
    O código (10 = Saúde, 12 = Educação) não depende da cidade. Função já
    reconhecida, ou campo vazio, fica como está.
    """
    chave = dobrar(funcao)
    sem_codigo = re.sub(r"^\d+\s*[-–.]\s*", "", chave)
    if not chave or chave in _POR_NOME or sem_codigo in _POR_NOME:
        return funcao
    if chave not in SUBFUNCOES and sem_codigo not in SUBFUNCOES:
        return funcao
    m = re.match(r"\s*(\d{2})", classificacao or "")
    if m and m.group(1) in _POR_CODIGO:
        return _POR_CODIGO[m.group(1)]
    return funcao


def classificar_funcao(texto, apelidos=None):
    """Devolve (nome_da_area, slug). Texto vazio vira área indefinida."""
    bruto = re.sub(r"\s+", " ", (texto or "").replace("\n", " ")).strip(" -")
    chave = dobrar(bruto)
    if not chave or chave.startswith("sem funcao") or chave.startswith("nao inform"):
        return "Sem área definida", "sem-area"
    if chave in _POR_NOME:
        return _POR_NOME[chave]
    extra = {dobrar(k): v for k, v in (apelidos or {}).items()}
    slug = extra.get(chave) or SUBFUNCOES.get(chave)
    if slug and slug in _POR_SLUG:
        return _POR_SLUG[slug], slug
    # "04 - Administração" ou código na frente
    sem_codigo = re.sub(r"^\d+\s*[-–.]\s*", "", chave)
    if sem_codigo in _POR_NOME:
        return _POR_NOME[sem_codigo]
    if sem_codigo in SUBFUNCOES and SUBFUNCOES[sem_codigo] in _POR_SLUG:
        return _POR_SLUG[SUBFUNCOES[sem_codigo]], SUBFUNCOES[sem_codigo]
    nome = bruto[:80] or "Sem área definida"
    return nome, slugificar(nome)


def nome_da_area(slug):
    return _POR_SLUG.get(slug, slug)
