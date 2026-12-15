FROM nginx:alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html home-a-historia.html home-b-mapa.html home-c-sua-parte.html area.html empresa.html pagamento.html atencao.html busca.html tendencia.html og.png manifest.webmanifest /usr/share/nginx/html/
COPY alertas/ /usr/share/nginx/html/alertas/
COPY assets/ /usr/share/nginx/html/assets/
COPY data/ /usr/share/nginx/html/data/
COPY vendor/ /usr/share/nginx/html/vendor/
