# Docker Hardened Image (kostenlos, einmal anmelden): docker login dhi.io
# Ohne Shell und Paketmanager, läuft als Nutzer nginx (65532), deshalb Port 8080 statt 80
FROM dhi.io/nginx:1.30-debian13
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY public /usr/share/nginx/html
