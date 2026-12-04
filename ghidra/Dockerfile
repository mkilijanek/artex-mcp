# syntax=docker/dockerfile:1
# Ghidra MCP server (stdio). Base is the exact digest ARTEX pins in docker-compose.ghidra.yml
# (biniamfd/ghidra-headless-rest 1.2.1, Ghidra 11.3.2, linux/amd64 only). This image adds a
# small stdio wrapper that starts that REST service on 127.0.0.1 inside the container, so the
# container needs NO network and ARTEX does not have to run a second, unauthenticated sidecar.
# Single stage on purpose: nothing is compiled or downloaded here, only two files are copied.
ARG GHIDRA_REST_IMAGE=biniamfd/ghidra-headless-rest:1.2.1@sha256:971591a3a8448d8ed969079b452306e806f36079c3ddd298f4a618d6e2f1442d
FROM ${GHIDRA_REST_IMAGE}
ARG VERSION=dev
ARG REVISION=
ARG ARTEX_MIN=0.7.1
LABEL org.opencontainers.image.title="artex-mcp-ghidra" \
      org.opencontainers.image.description="Ghidra headless analysis as an MCP stdio server for ARTEX" \
      org.opencontainers.image.source="https://github.com/mkilijanek/artex-mcp" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      io.artex.mcp.tool="ghidra" \
      io.artex.mcp.transport="stdio" \
      io.artex.mcp.requires-artex-min="${ARTEX_MIN}" \
      io.artex.mcp.network="none" \
      io.artex.mcp.capabilities="none"
COPY --chmod=a=rX common/mcp_stdio.py /opt/artex-mcp/mcp_stdio.py
COPY --chmod=a=rX ghidra/server.py /opt/artex-mcp/server.py
# The base image's CMD (uvicorn) and healthcheck (port 9090) do not apply: the service starts lazily.
CMD []
HEALTHCHECK NONE
USER 10001:10001
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python3", "/opt/artex-mcp/server.py"]
