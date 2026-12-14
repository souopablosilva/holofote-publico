"""Modelo de adaptador. Copie este arquivo para pipeline/adaptadores/<nome>.py.

O nome do arquivo não pode começar com _. O registro lê a pasta sozinho:
não edite pipeline/run.py nem pipeline/adaptadores/registro.py.

O que implementar: a função pagamentos(cfg, raiz) devolve a lista normalizada.
Cada item é um dict com os campos de pipeline/contrato.py (CAMPOS).
Dinheiro em centavos (inteiro). data é AAAAMMDD (inteiro).
bucket é fornecedor, folha, iprev ou extra.
tipo é orcamentaria ou extraorcamentaria.

cfg é o JSON do município. A URL, o caminho do arquivo e o que mais a fonte
precisar ficam em cfg["fonte"]. raiz é a pasta do repositório (cache em
raiz/cache/<id>/).

Quando a função existir, confira com:

    python3 -m pipeline contrato municipios/<cidade>.json

O comando diz o campo que faltou e o total que não bateu. Só então rode
o pipeline inteiro.
"""

# Nome usado em fonte.tipo na config do município. Único na pasta.
TIPO = "troque-este-nome"


def pagamentos(cfg, raiz):
    fonte = cfg.get("fonte") or {}
    # Leia daqui o que a config do município guardou para esta fonte.
    # origem = fonte["url"]
    del fonte, raiz
    # Devolva a lista. Este modelo devolve vazio de propósito: quem copiar
    # precisa buscar e normalizar de verdade.
    return []
