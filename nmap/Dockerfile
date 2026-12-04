# syntax=docker/dockerfile:1
# nmap MCP server (stdio). Single stage: nothing is compiled; apt installs one pinned package.
# Connect scans only: no capabilities required.
# Base: the same python:3.12-slim-bookworm digest the main ARTEX image uses.
ARG PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

FROM ${PYTHON_IMAGE}
# Pinned Debian package version (bookworm). The build fails if apt serves a different
# one, so a security bump is a reviewed change to nmap/tool.lock + this ARG.
ARG NMAP_DEB_VERSION=7.93+dfsg1-1
RUN apt-get update \
    && apt-get install -y --no-install-recommends "nmap=${NMAP_DEB_VERSION}" \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/* \
    && nmap --version | head -1

ARG VERSION=dev
ARG REVISION=
ARG ARTEX_MIN=0.7.1
LABEL org.opencontainers.image.title="artex-mcp-nmap" \
      org.opencontainers.image.description="nmap (connect scan only) as an MCP stdio server for ARTEX" \
      org.opencontainers.image.source="https://github.com/mkilijanek/artex-mcp" \
      org.opencontainers.image.licenses="LicenseRef-nmap-GPL-2 (see /usr/share/doc/nmap/copyright in the image)" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      io.artex.mcp.tool="nmap" \
      io.artex.mcp.transport="stdio" \
      io.artex.mcp.requires-artex-min="${ARTEX_MIN}" \
      io.artex.mcp.network="internal-egress-guarded" \
      io.artex.mcp.capabilities="none"
RUN groupadd --gid 10001 mcp && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /tmp --shell /usr/sbin/nologin mcp
COPY --chmod=a=rX common/mcp_stdio.py /opt/artex-mcp/mcp_stdio.py
COPY --chmod=a=rX nmap/server.py /opt/artex-mcp/server.py
USER 10001:10001
WORKDIR /tmp
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python3", "/opt/artex-mcp/server.py"]
