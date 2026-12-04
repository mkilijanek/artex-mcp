# syntax=docker/dockerfile:1
# Playwright MCP server (stdio): the upstream Microsoft @playwright/mcp, pinned by
# package-lock.json (integrity hashes) and run headless Chromium. No wrapper code:
# upstream already is a maintained MCP stdio server, and ARTEX already runs it.
ARG NODE_IMAGE=node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb

FROM ${NODE_IMAGE} AS deps
WORKDIR /opt/app
COPY playwright/package.json playwright/package-lock.json ./
# --ignore-scripts: no package may run code at install time; the browser is installed explicitly below.
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund

FROM ${NODE_IMAGE}
ARG VERSION=dev
ARG REVISION=
ARG ARTEX_MIN=0.7.1
LABEL org.opencontainers.image.title="artex-mcp-playwright" \
      org.opencontainers.image.description="Playwright MCP (headless Chromium) as an MCP stdio server for ARTEX" \
      org.opencontainers.image.source="https://github.com/mkilijanek/artex-mcp" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      io.artex.mcp.tool="playwright" \
      io.artex.mcp.transport="stdio" \
      io.artex.mcp.requires-artex-min="${ARTEX_MIN}" \
      io.artex.mcp.network="internal-egress-guarded" \
      io.artex.mcp.capabilities="none"
COPY --from=deps /opt/app /opt/app
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
    PLAYWRIGHT_SKIP_BROWSER_GC=1 \
    npm_config_update_notifier=false \
    NODE_ENV=production
ARG CHROME_SHA256=adf078f8f80eb9e980a07b4418af23b0f4008a83bc5756d5588055bc4d76c5a0
ARG CHROME_HEADLESS_SHELL_SHA256=241e9dda82362ade3a04bdfaba148249e2b2d7c01d9cec49a099143fee8e90ba
# Browser + its system libraries. The Chromium build is the revision the pinned
# playwright-core expects; it is fetched from Playwright's CDN over TLS (Playwright
# publishes no checksum for the download, so the installed binaries are verified against
# SHA-256 values pinned here (Chrome for Testing 155.0.8059.12, playwright chromium v1247).
RUN node /opt/app/node_modules/playwright-core/cli.js install --with-deps chromium \
    && echo "${CHROME_SHA256}  /opt/pw-browsers/chromium-1247/chrome-linux64/chrome" | sha256sum -c - \
    && echo "${CHROME_HEADLESS_SHELL_SHA256}  /opt/pw-browsers/chromium_headless_shell-1247/chrome-headless-shell-linux64/chrome-headless-shell" | sha256sum -c - \
    && rm -rf /var/lib/apt/lists/* /tmp/* \
    && chmod -R a=rX /opt/pw-browsers /opt/app
RUN groupadd --gid 10001 mcp && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /tmp --shell /usr/sbin/nologin mcp
USER 10001:10001
WORKDIR /tmp
ENV HOME=/tmp
# --isolated: in-memory profile, nothing persists. --no-sandbox: Chromium's own sandbox
# needs user namespaces the locked-down container does not have; the container (later
# Kata) is the sandbox. --headless: no display.
ENTRYPOINT ["node", "/opt/app/node_modules/@playwright/mcp/cli.js", "--headless", "--isolated", "--no-sandbox", "--browser", "chromium"]
