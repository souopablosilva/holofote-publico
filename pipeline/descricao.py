"""Descrição do pagamento vinda do portal: itens, texto cortado na fonte e objeto do PNCP.

O portal municipal (SMARAPD) entrega cada item com no máximo 120 caracteres.
Aqui só se lê o texto: o dado bruto (busca, pedido de LAI) nunca é alterado.
Espelhado em assets/lib.js (itemTruncado, fecharComReticencias, objetoLegivel).
"""
import re

LIMITE_COLUNA_PORTAL = 120
# Corte no meio de um item: a coluna do portal grava 118 a 120 caracteres.
_CORTE_CERTO = (118, LIMITE_COLUNA_PORTAL)
# Perto do limite, só vale como corte se o texto para num fim que não é de frase.
_CORTE_POSSIVEL = (115, 117)
_FIM_DE_FRASE = ".!?)"
_FIM_ABERTO = ";,:-/("
_CONECTIVOS = {
    "a", "ao", "aos", "as", "com", "da", "das", "de", "do", "dos", "e", "em",
    "na", "nas", "no", "nos", "o", "os", "ou", "para", "por", "que", "sem",
}
_ULTIMA_PALAVRA = re.compile(r"([^\W\d_]+)\W*$")

AVISO_TRUNCADO = (
    f"Texto publicado incompleto no portal da prefeitura "
    f"(limite de {LIMITE_COLUNA_PORTAL} caracteres por item)."
)
ROTULO_OBJETO_PNCP = "Objeto completo no contrato (PNCP)"

_SUFIXO_ITENS = re.compile(r"\s*\(\+(\d+) itens?\)\s*$")


def itens_da_descricao(desc):
    """(itens, extra): itens citados no texto e quantos o '(+N itens)' resume."""
    itens = []
    extra = 0
    for seg in (desc or "").split(" | "):
        m = _SUFIXO_ITENS.search(seg)
        if m:
            extra += int(m.group(1))
        limpo = _SUFIXO_ITENS.sub("", seg).strip()
        if limpo:
            itens.append(limpo)
    return itens, extra


def item_truncado(item):
    """True quando o item parece cortado pela coluna de 120 caracteres do portal."""
    texto = (item or "").strip()
    n = len(texto)
    if n < _CORTE_POSSIVEL[0] or n > LIMITE_COLUNA_PORTAL or texto.endswith("..."):
        return False
    if texto[-1] in _FIM_DE_FRASE:
        return False
    if n >= _CORTE_CERTO[0]:
        return True
    if texto[-1] in _FIM_ABERTO:
        return True
    ultima = _ULTIMA_PALAVRA.search(texto)
    return bool(ultima) and ultima.group(1).lower() in _CONECTIVOS


def fechar_com_reticencias(item):
    """Texto do item cortado, terminado em '…' (sem sobra de pontuação aberta)."""
    return re.sub(r"[\s;,:\-/(]+$", "", (item or "").strip()) + "…"


_PONTO_FINAL = re.compile(r"([.!?]\s+)([^\W\d_])")
_NOME_PROPRIO = re.compile(
    r"\b((?:munic[ií]pio|cidade|prefeitura)\s+d[eao]s?\s+)([^\W\d_][^\s,.;:]*(?:\s+d[eao]s?\s+[^\W\d_][^\s,.;:]*)*)",
)


def objeto_legivel(texto):
    """Objeto do PNCP vem em CAIXA ALTA; passa para frase comum e mantém o nome do município."""
    t = re.sub(r"\s+", " ", texto or "").strip()
    letras = [c for c in t if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) / len(letras) < 0.7:
        return t
    t = t.lower()
    t = t[:1].upper() + t[1:]
    t = _PONTO_FINAL.sub(lambda m: m.group(1) + m.group(2).upper(), t)

    def _nome(m):
        palavras = [
            p if p in ("de", "da", "do", "das", "dos") else p[:1].upper() + p[1:]
            for p in m.group(2).split(" ")
        ]
        return m.group(1) + " ".join(palavras)

    return _NOME_PROPRIO.sub(_nome, t)
