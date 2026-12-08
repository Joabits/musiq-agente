# La web y la puerta de entrada: construye el frontend y lo sirve con Caddy, que además reparte
# /api/agente al agente y el resto de /api al servicio de predicción.
# Se construye desde la raíz del repositorio (docker-compose.completo.yml lo hace solo).

FROM node:24-alpine AS construir
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# La web y las APIs quedan en el mismo origen: con las URLs vacías, la web pide /api/...
# a su propio servidor y no hace falta CORS.
ENV VITE_API_URL="" \
    VITE_AGENTE_URL=""
RUN npm run build

FROM caddy:2-alpine
COPY docker/Caddyfile /etc/caddy/Caddyfile
COPY --from=construir /web/dist /srv
