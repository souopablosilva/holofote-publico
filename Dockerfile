FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copia o site estático inteiro (lista em .dockerignore).
# Assim pastas novas como gastos/ entram sem editar o Dockerfile.
COPY . /usr/share/nginx/html/

# Não servir arquivos de build/ops na raiz pública.
RUN rm -f /usr/share/nginx/html/Dockerfile \
          /usr/share/nginx/html/docker-compose.yml \
          /usr/share/nginx/html/docker-compose.override.example.yml \
          /usr/share/nginx/html/nginx.conf \
          /usr/share/nginx/html/.dockerignore \
 && HASH=$( (find /usr/share/nginx/html/assets -type f | sort | xargs sha256sum; \
             find /usr/share/nginx/html/data -type f -name '*.json' | sort | xargs sha256sum) \
           | sha256sum | cut -c1-12) \
 && printf '%s' "$HASH" > /usr/share/nginx/html/assets/build-id.txt \
 && find /usr/share/nginx/html -type f -name '*.html' -print0 \
    | xargs -0 sed -i \
      -e "s|assets/app.css|assets/app.css?v=${HASH}|g" \
      -e "s|assets/lib.js|assets/lib.js?v=${HASH}|g" \
      -e "s|assets/alerta.js|assets/alerta.js?v=${HASH}|g" \
      -e "s|assets/icone.svg|assets/icone.svg?v=${HASH}|g" \
      -e "s|assets/icone-32.png|assets/icone-32.png?v=${HASH}|g" \
      -e "s|assets/icone-180.png|assets/icone-180.png?v=${HASH}|g" \
      -e "s|vendor/echarts.min.js|vendor/echarts.min.js?v=${HASH}|g"
