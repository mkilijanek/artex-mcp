# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d AS common
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/deps
FROM common AS deps
COPY common/artifacts/requirements.lock .
COPY playwright/local/python.lock .
RUN pip install -r python.lock --require-hashes --only-binary=:all: --no-cache-dir --no-compile --target=/opt/deps -r requirements.lock
FROM common AS assets
COPY common/artifacts/install.py playwright/local/assets.lock playwright/local/debian.lock ./
RUN python install.py
FROM common AS module
COPY --from=assets /overlay/ /
COPY --from=deps /opt/deps /opt/deps
COPY common/artifacts/runtime.py common/artifacts/stage.py common/artifacts/worker.py playwright/local/server.py /app/
COPY playwright/local/render.py /app/
LABEL io.artex.mcp.transport="stdio" io.artex.mcp.network="none" org.opencontainers.image.title="artex-mcp-playwright-local" org.opencontainers.image.version="2.0.0"
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/python","/app/server.py"]
