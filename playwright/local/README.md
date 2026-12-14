# playwright-local

Playwright 1.62.0 and Chrome Headless Shell 151 render trusted, local UTF-8 HTML with page scripts disabled.

MCP tools: `playwright_headings,playwright_layout`.

Build from repository root with `docker build --platform linux/amd64 -t artex-mcp-playwright-local:2.0.0 -f playwright/local/Dockerfile .`.

Follow the [artifact staging and test contract](../../common/artifacts/README.md). Local CI only, pending managed launcher support and verified publication.
