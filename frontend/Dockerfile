FROM nginx:1.27-alpine

# Standaardwaarden voor lokaal gebruik (docker compose); in Azure overschreven.
ENV API_UPSTREAM=http://api:8000 \
    API_DOCS_URL=http://localhost:8000/docs

# Bestanden in /etc/nginx/templates/ worden bij het starten ingevuld met de
# omgevingsvariabelen en als /etc/nginx/conf.d/default.conf weggeschreven.
COPY default.conf.template /etc/nginx/templates/default.conf.template
COPY index.html style.css app.js car-images.json /usr/share/nginx/html/

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1/ || exit 1
