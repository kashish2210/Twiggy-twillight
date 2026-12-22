# The application images. compose.yaml builds "local" and "web". The manual has its own docs/Dockerfile.
FROM ghcr.io/astral-sh/uv:0.12.10 AS uv

FROM python:3.14.0-slim AS api
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache --python /usr/local/bin/python && rm /usr/local/bin/uv
COPY twiggy twiggy
ENV PATH=/app/.venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
# A new volume mounted here takes over this owner, so that the user below can write a SQLite file.
RUN mkdir /data && chown 65534:65534 /data
USER 65534:65534
EXPOSE 8000
CMD ["uvicorn", "twiggy.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM node:22-slim AS claude
ARG CLAUDE_CODE_VERSION=2.1.354
WORKDIR /download
RUN npm pack --silent "@anthropic-ai/claude-code-linux-$(node -p process.arch)@$CLAUDE_CODE_VERSION" \
    && tar -xzf ./*.tgz package/claude

# Adds Claude Code, for one person on their own computer. Never deploy this image.
FROM api AS local
COPY --from=claude /download/package/claude /usr/local/bin/claude

FROM node:22-slim AS site
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web .
RUN npm run build

FROM caddy:2.10-alpine AS web
COPY web/Caddyfile /etc/caddy/Caddyfile
COPY --from=site /web/dist /srv
USER 65534:65534
EXPOSE 8080
