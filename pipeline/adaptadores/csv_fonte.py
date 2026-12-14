"""Entrada por planilha no esquema normalizado.

Quem não usa SMARAPD exporta os pagamentos neste CSV (cabeçalho na primeira linha,
separador vírgula, UTF-8). Valores em reais, com ponto ou vírgula decimal.
"""
import csv
from pathlib import Path

# Nome em fonte.tipo. O registro acha este módulo sozinho.
TIPO = "csv"

COLUNAS = [
    "id", "data", "valor", "descontos", "liquido", "documento", "nome", "descricao",
    "funcao", "subfuncao", "orgao", "natureza", "elemento", "fonte", "modalidade",
    "processo", "empenho", "exercicio", "programa", "acao", "tipo", "banco",
]


def ler_csv(caminho):
    caminho = Path(caminho)
    with caminho.open(newline="", encoding="utf-8-sig") as fh:
        leitor = csv.DictReader(fh)
        faltando = [c for c in ("data", "valor", "nome") if c not in (leitor.fieldnames or [])]
        if faltando:
            raise SystemExit(
                f"{caminho} precisa das colunas {', '.join(faltando)}. "
                f"O modelo está em exemplos/pagamentos.csv ({', '.join(COLUNAS)})."
            )
        return list(leitor)


def pagamentos(cfg, raiz):
    """Lista normalizada. É o que o registro chama."""
    del raiz
    from pipeline.normalizar import de_csv
    arquivo = (cfg.get("fonte") or {}).get("arquivo")
    if not arquivo:
        raise SystemExit("fonte.arquivo é obrigatória para o adaptador csv.")
    return de_csv(ler_csv(arquivo), cfg)
