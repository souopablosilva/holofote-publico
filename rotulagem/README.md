# Rotulagem

Serviço FastAPI + SQLite para rotular gastos (sem score do modelo na UI).

## Subir local

```bash
export MUNICIPIO_ID=paulinia
export ROTULAGEM_DB=/tmp/rotulagem.sqlite
export ROTULAGEM_SECRET='troque-isto'
export ROTULAGEM_BASE_URL=http://127.0.0.1:8090

# Primeiro admin (CLI — fora da UI pública)
python3 -m rotulagem bootstrap-admin --email admin@exemplo.org --senha 'SenhaForte!'

# Ranking limpo (Isolation Forest + limpezas) e fila ~200
python3 -m rotulagem gerar-ranking
python3 -m rotulagem gerar-fila --seed 42

python3 -m rotulagem servir --host 127.0.0.1 --port 8090
```

Compose (perfil separado do site estático):

```bash
ROTULAGEM_SECRET=… docker compose --profile rotulagem up -d --build rotulagem
```

Flag na config do município: `rotulagem.habilitada` em `municipios/<id>.json`.
