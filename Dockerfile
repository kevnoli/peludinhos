# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS frontend
WORKDIR /src/web
RUN npm install --global pnpm@10.33.0
COPY web/package.json web/pnpm-lock.yaml web/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY web/*.json web/index.html web/vite.config.ts ./
COPY web/public/ public/
COPY web/scripts/brand.mjs scripts/
COPY web/src/ src/
COPY docs/brand/ ../docs/brand/
ARG PELUDINHOS_RELEASE=dev
RUN PELUDINHOS_RELEASE=$PELUDINHOS_RELEASE pnpm build
# Store only compressed copies of PDF fonts and decoders in the nginx image.
RUN find dist/pdfjs -type f -exec gzip -9 {} +

FROM python:3.13-slim-trixie AS api
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:0.11.2 /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH"
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates restic \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home app
COPY api/.python-version api/pyproject.toml api/uv.lock api/README.md ./
RUN uv sync --locked --no-dev --no-install-project
COPY api/app/ app/
COPY api/alembic.ini ./
COPY api/alembic/ alembic/
COPY --from=frontend /src/web/dist/index.html /app/index.html
ARG PELUDINHOS_RELEASE=dev
ENV PELUDINHOS_RELEASE=$PELUDINHOS_RELEASE
USER app

FROM nginx:1.28-alpine AS web
COPY deploy/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY deploy/nginx-headers.conf /etc/nginx/snippets/peludinhos-headers.conf
COPY deploy/nginx-page-headers.conf /etc/nginx/snippets/peludinhos-page-headers.conf
COPY --from=frontend /src/web/dist/ /usr/share/nginx/html/
