# nmap-report

Read existing Nmap XML reports offline. No scanner is included.

MCP tools: `nmap_summary,nmap_state_counts`.

Build from repository root with `docker build --platform linux/amd64 -t artex-mcp-nmap-report:2.0.0 -f nmap/report/Dockerfile .`.

Follow the [artifact staging and test contract](../../common/artifacts/README.md). Local CI only, pending managed launcher support and verified publication.
