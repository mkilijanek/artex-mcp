# rizin-static

Rizin 0.9.1 rz-bin reads staged binary metadata, sections, imports and libraries.

MCP tools: `binary_info,sections,imports,libraries`.

Build from repository root with `docker build --platform linux/amd64 -t artex-mcp-rizin-static:2.0.0 -f rizin/static/Dockerfile .`.

Follow the [artifact staging and test contract](../../common/artifacts/README.md). Local CI only, pending managed launcher support and verified publication.
