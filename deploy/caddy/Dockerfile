# Web image: Caddy (HTTPS, reverse proxy to the backend) serving the built website.
# Build context is the repository root (see docker-compose.yml).

# Stage 1: build the website. VITE_* values are compiled into it and visible to every
# visitor, so they are build settings, never secrets.
FROM node:26-slim AS web-build
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
# The API client is generated from the committed schema at docs/api/openapi.json;
# the generated file is committed too, so the build does not need the schema.
ARG VITE_DEFAULT_LOCALE=en
ARG VITE_PRIVACY_CONTACT_EMAIL
ENV VITE_DEFAULT_LOCALE=${VITE_DEFAULT_LOCALE} \
    VITE_PRIVACY_CONTACT_EMAIL=${VITE_PRIVACY_CONTACT_EMAIL}
RUN npm run build

# Stage 2: Caddy with the static files only (no Node.js, no sources).
FROM caddy:2-alpine
COPY deploy/caddy/Caddyfile /etc/caddy/Caddyfile
COPY --from=web-build /web/dist /srv
