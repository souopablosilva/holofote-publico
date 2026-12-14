"""Pedido de acesso à informação, pronto para colar no e-SIC.

O texto sai dos dados públicos do pagamento. O site não pede nome, e-mail
nem CPF: quem envia cola o texto no canal oficial do município.
"""
import re

from .numeros import formatar_doc

PRAZO = "A Lei 12.527/2011 dá 20 dias para responder, prorrogáveis por mais 10."


def reais(centavos):
    from .alertas import reais as reais_alerta

    return reais_alerta(int(centavos or 0))


def data_br(n):
    s = str(n or "")
    if len(s) != 8 or not s.isdigit():
        return s
    return f"{s[6:8]}/{s[4:6]}/{s[0:4]}"


def _linha(rotulo, valor):
    valor = (valor or "").strip() if isinstance(valor, str) else valor
    if valor is None or valor == "" or valor == 0:
        return None
    return f"- {rotulo}: {valor}"


def pedido(alerta, pagamento, cfg):
    """Texto educado e específico. pagamento pode ser None."""
    pag = pagamento or {}
    portal = cfg.get("portal") or {}
    nome_portal = portal.get("nome") or "portal da transparência"
    url_portal = (portal.get("url") or "").strip()
    empresa = (alerta.get("nome") or pag.get("fav") or "").strip()
    doc = formatar_doc(alerta.get("doc") or pag.get("docId") or "")
    quando = data_br(alerta.get("data") or pag.get("data"))
    valor = reais(alerta.get("valor") if alerta.get("valor") is not None else pag.get("bruto"))
    pid = alerta.get("pagamento_id") or pag.get("id") or ""
    processo = str(pag.get("proc") or alerta.get("processo") or "").strip()
    empenho = pag.get("empenho") or alerta.get("empenho") or ""
    if empenho in (0, "0"):
        empenho = ""
    modalidade = str(pag.get("mod") or "").strip()
    orgao = str(pag.get("org") or "").strip()
    descricao = re.sub(r"\s+", " ", (pag.get("desc") or alerta.get("descricao") or "")).strip()
    porque = re.sub(r"\s+", " ", (alerta.get("porque") or "")).strip()
    onde = nome_portal + (f" ({url_portal})" if url_portal else "")
    fatos = [
        _linha("Favorecido", empresa),
        _linha("CNPJ/CPF", doc),
        _linha("Data do pagamento", quando),
        _linha("Valor bruto", valor),
        _linha("Número do pagamento no portal", str(pid) if pid != "" else ""),
        _linha("Empenho", str(empenho) if empenho else ""),
        _linha("Processo", processo),
        _linha("Contratação", modalidade),
        _linha("Órgão", orgao),
        _linha("Descrição publicada", descricao),
    ]
    faltas = []
    if not empenho:
        faltas.append("o número do empenho ligado a este pagamento")
    if not processo:
        faltas.append("o número do processo, se houver")
    pedido_extra = ""
    if len(faltas) == 1:
        pedido_extra = f"Peço também {faltas[0]}, porque este resumo do portal não o traz separado.\n"
    elif faltas:
        pedido_extra = "Peço também " + " e ".join(faltas) + ", porque este resumo do portal não os traz separados.\n"
    bloco = "\n".join(x for x in fatos if x)
    contexto = porque or "O pagamento chamou atenção pelos critérios públicos deste site. Não é uma conclusão: é um pedido de contexto."
    texto = (
        f"À Prefeitura Municipal de {cfg.get('nome') or 'o município'}\n"
        "Serviço de Informação ao Cidadão\n"
        "\n"
        "Senhoras e senhores,\n"
        "\n"
        f"Com base na Lei nº 12.527/2011, peço acesso à informação sobre um pagamento publicado no {onde}.\n"
        "\n"
        "Dados publicados:\n"
        f"{bloco}\n"
        "\n"
        "O que este acompanhamento cidadão pede que a prefeitura explique, em uma frase:\n"
        f"{contexto}\n"
        "\n"
        "Peço cópia ou indicação do que já existir:\n"
        "1. Empenho, liquidação e contrato (ou instrumento equivalente) deste pagamento.\n"
        "2. Justificativa da escolha de quem recebeu e, se não houve disputa, o fundamento legal.\n"
        "3. O que foi entregue e como o valor foi calculado: quantidade, preço unitário e período.\n"
        "4. Onde isso foi publicado (Diário Oficial, PNCP ou o próprio portal), com o link ou a edição.\n"
        f"{pedido_extra}\n"
        "\n"
        f"{PRAZO}\n"
        "\n"
        "Obrigado."
    )
    return re.sub(r"\n{3,}", "\n\n", texto).strip() + "\n"


def resumo_og(alerta, cfg, limite=200):
    """Descrição curta para WhatsApp e X. Sem acusação."""
    empresa = (alerta.get("nome") or "").strip()
    quando = data_br(alerta.get("data"))
    valor = reais(alerta.get("valor"))
    porque = re.sub(r"\s+", " ", (alerta.get("porque") or "")).strip()
    base = f"{valor} em {quando} para {empresa}. {porque}".strip()
    base = re.sub(r"\s+", " ", base)
    if len(base) <= limite:
        return base
    corte = base[: limite - 1].rsplit(" ", 1)[0]
    return corte.rstrip(".,;:") + "…"
