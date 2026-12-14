# ghidra-static

Ghidra 12.2 Headless and Temurin JDK 25 import local PE/ELF files and return program and memory metadata.

MCP tools: `ghidra_program,ghidra_memory_map`.

Build from repository root with `docker build --platform linux/amd64 -t artex-mcp-ghidra-static:2.0.0 -f ghidra/static/Dockerfile .`.

Follow the [artifact staging and test contract](../../common/artifacts/README.md). Local CI only, pending managed launcher support and verified publication.
