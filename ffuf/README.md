# artex-mcp-ffuf

MCP stdio server around ffuf v2.3.0 (release binary, SHA-256 verified; same version and checksums as the main ARTEX Dockerfile).

## Tools

| Tool | Does |
|---|---|
| `ffuf_dir` | `GET <url>/FUZZ`, optional `extensions` |
| `ffuf_param` | `GET <url>?FUZZ=<value>` (parameter name discovery) |
| `ffuf_vhost` | `Host: FUZZ.<domain>` against `<url>` |

Wordlist: built-in `common` (SecLists `Discovery/Web-Content/common.txt`, 4751 words, commit and SHA-256 pinned) or up to 2000 inline `words`.
No host wordlist mounts (ADR 0015: no host mounts); a larger built-in list is an open decision. Defaults: 20 req/s (max 100), 10 threads (max 40),
120 s (max 600), auto-calibrate on, redirects never followed, no proxy, no request/replay files, URL must be http(s) without credentials, query or fragment.
Output: one line per hit (status, size, words, lines, word, url), at most 500, clipped at 96 KB.

## Capabilities and network

None (`--cap-drop ALL`). ffuf needs to reach the target over HTTP(S): `--network none` is **not usable**. Two supported ways out, the launcher picks one per deployment:

1. **Proxy**: the launcher sets `ARTEX_MCP_PROXY=http://host:port` (or `socks5://host:port`) in the container environment, pointing at the ARTEX egress proxy
   (`artex-egress-<id>`: HTTP CONNECT :3128 / SOCKS5 :1080 with the task's domain and CIDR allowlists, ARTEX `docs/SANDBOX.md`). The wrapper then passes `-x` to ffuf.
   The value is read once at start-up and can never come from a tool argument. The container is then attached to the internal task network only.
2. **L3 allowlist** (egress-guard style) with no proxy variable.

With neither, requests go wherever the attached network lets them: do not run it on a network with open egress. The proxy path is implemented but not exercised here (no proxy was available).

## Smoke test

`scripts/smoke.sh ffuf`. Verified locally, plus a real `ffuf_dir` run against a throwaway Python HTTP server on 127.0.0.1 inside a `--network none` container.

## Known gaps

A running ffuf is not interruptible by MCP cancellation (see nmap README); `max_seconds` bounds it.

amd64 verified only (arm64 checksum pinned, not built). ffuf runs are not cancellable mid-run except by the `max_seconds` cap.
