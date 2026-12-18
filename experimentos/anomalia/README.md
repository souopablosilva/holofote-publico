# Experimento: anomalia não supervisionada

4ª camada experimental (Isolation Forest + baselines). **Não** altera o site nem `data/alertas.json`.

## Setup

```bash
cd experimentos/anomalia
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Rodar

Na raiz do repositório:

```bash
experimentos/anomalia/.venv/bin/python -m experimentos.anomalia.rodar
```

Saídas em `saida/`: `top30.csv`, `top100.csv`, `meta.json`, `RELATORIO.md` (este último é o texto do experimento).

## Testes de features (stdlib, sem rede)

```bash
python3 -m unittest testes.test_anomalia_features -v
```
