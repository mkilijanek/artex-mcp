# ffuf-report

Read existing ffuf JSON reports offline. No fuzzer is included.

MCP tools: `ffuf_summary,ffuf_status_counts`.

Build from repository root with `docker build --platform linux/amd64 -t artex-mcp-ffuf-report:2.0.0 -f ffuf/report/Dockerfile .`.

Follow the [artifact staging and test contract](../../common/artifacts/README.md). Local CI only, pending managed launcher support and verified publication.
