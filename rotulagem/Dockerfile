FROM python:3.12-slim

WORKDIR /app

COPY rotulagem/requirements.txt /app/rotulagem/requirements.txt
RUN pip install --no-cache-dir -r /app/rotulagem/requirements.txt

# Código do serviço + dependências de ML/dados montadas ou copiadas.
COPY rotulagem /app/rotulagem
COPY experimentos /app/experimentos

ENV PYTHONUNBUFFERED=1 \
    ROTULAGEM_RAIZ=/app \
    ROTULAGEM_DB=/var/lib/rotulagem/rotulagem.sqlite \
    MUNICIPIO_ID=paulinia

EXPOSE 8090

CMD ["python", "-m", "uvicorn", "rotulagem.app:app", "--host", "0.0.0.0", "--port", "8090"]
