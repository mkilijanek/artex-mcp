# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d AS common
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/deps
FROM common AS deps
COPY common/artifacts/requirements.lock .
RUN pip install --require-hashes --only-binary=:all: --no-cache-dir --no-compile --target=/opt/deps -r requirements.lock
FROM common AS rz
ADD --checksum=sha256:9102249a9f0b6319c5334a2e5cf8d9cc3f2035e1d3def027c41f6a90f647e8cf https://github.com/rizinorg/rizin/releases/download/v0.9.1/rizin-v0.9.1-static-x86_64.tar.xz /tmp/rz.tar.xz
RUN python -c "import tarfile; tarfile.open('/tmp/rz.tar.xz').extract('bin/rz-bin', '/tmp', filter='data')" && chmod 0755 /tmp/bin/rz-bin
FROM common AS module
COPY --from=deps /opt/deps /opt/deps
COPY --from=rz /tmp/bin/rz-bin /usr/local/bin/rz-bin
COPY common/artifacts/runtime.py common/artifacts/stage.py common/artifacts/worker.py rizin/static/server.py /app/
LABEL io.artex.mcp.transport="stdio" io.artex.mcp.network="none" org.opencontainers.image.title="artex-mcp-rizin-static" org.opencontainers.image.version="2.0.0"
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/python","/app/server.py"]
