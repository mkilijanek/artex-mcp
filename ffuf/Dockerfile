# syntax=docker/dockerfile:1
# ffuf MCP server (stdio). Release binary and wordlist are checksum-verified.
# Versions and SHA256 values are the ones the main ARTEX Dockerfile pins (ffuf)
# plus a SecLists commit pinned here. Keep in sync with ffuf/tool.lock.
ARG PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ARG FETCH_IMAGE=debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

FROM --platform=$BUILDPLATFORM ${FETCH_IMAGE} AS fetch
ARG TARGETARCH
ARG FFUF_VERSION=v2.3.0
ARG FFUF_SHA256_AMD64=b2a3c725fcb9da175159682f54d6e9149f2905b00d84d155e7efc5d599975ceb
ARG FFUF_SHA256_ARM64=e2d712615d53da797ee929006e41f2df5a7960a5353133db9c150ddaa22ae4e8
ARG SECLISTS_COMMIT=081acf4308a0822a92d90fbb044f8393985f00ee
ARG COMMON_TXT_SHA256=47fb86ca6fb3f97e5491161581900d6d99851fb16764eacddf16aa85617c956a
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
RUN set -eux; \
    case "${TARGETARCH:-amd64}" in \
      amd64) want="$FFUF_SHA256_AMD64" ;; \
      arm64) want="$FFUF_SHA256_ARM64" ;; \
      *) echo "unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    asset="ffuf_${FFUF_VERSION#v}_linux_${TARGETARCH:-amd64}.tar.gz"; \
    mkdir -p /out/wordlists /tmp/x; \
    curl -fsSL "https://github.com/ffuf/ffuf/releases/download/${FFUF_VERSION}/${asset}" -o "/tmp/$asset"; \
    echo "${want}  /tmp/${asset}" | sha256sum -c -; \
    tar -xzf "/tmp/$asset" -C /tmp/x ffuf; \
    install -m 0755 /tmp/x/ffuf /out/ffuf; \
    curl -fsSL "https://raw.githubusercontent.com/danielmiessler/SecLists/${SECLISTS_COMMIT}/Discovery/Web-Content/common.txt" -o /out/wordlists/common.txt; \
    echo "${COMMON_TXT_SHA256}  /out/wordlists/common.txt" | sha256sum -c -

FROM ${PYTHON_IMAGE}
ARG VERSION=dev
ARG REVISION=
ARG ARTEX_MIN=0.7.1
LABEL org.opencontainers.image.title="artex-mcp-ffuf" \
      org.opencontainers.image.description="ffuf as an MCP stdio server for ARTEX" \
      org.opencontainers.image.source="https://github.com/mkilijanek/artex-mcp" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      io.artex.mcp.tool="ffuf" \
      io.artex.mcp.transport="stdio" \
      io.artex.mcp.requires-artex-min="${ARTEX_MIN}" \
      io.artex.mcp.network="internal-egress-guarded" \
      io.artex.mcp.capabilities="none"
RUN groupadd --gid 10001 mcp && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /tmp --shell /usr/sbin/nologin mcp
COPY --from=fetch /out/ffuf /usr/local/bin/ffuf
COPY --chmod=a=rX --from=fetch /out/wordlists /opt/artex-mcp/wordlists
COPY --chmod=a=rX common/mcp_stdio.py /opt/artex-mcp/mcp_stdio.py
COPY --chmod=a=rX ffuf/server.py /opt/artex-mcp/server.py
USER 10001:10001
WORKDIR /tmp
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python3", "/opt/artex-mcp/server.py"]
