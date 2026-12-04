# artex-mcp-nmap

MCP stdio server around nmap 7.93 (Debian bookworm package, pinned in `tool.lock`).

## Tools

| Tool | Does |
|---|---|
| `nmap_port_scan` | `-sT` of explicit `ports` or `top_ports` (default 100) |
| `nmap_service_scan` | as above plus `-sV`, `version_intensity` 0-5 (default 2) |
| `nmap_host_discovery` | `-sn` only |
| `nmap_script_scan` | NSE from a fixed allowlist (banner, http-title, http-headers, http-methods, http-robots.txt, ssl-cert, ssl-enum-ciphers, ssh-hostkey, ssh2-enum-algos, dns-nsid, ftp-anon, smtp-commands, smb-protocols, rdp-ntlm-info) on explicit ports |

Targets: hostnames, IPv4/IPv6, `a.b.c.d-N` ranges, CIDR no larger than /24 (IPv6 /120), at most 16 per call. Timing T1-T4 (T5 refused), `max_rate` at most 1000 pps, 600 s hard kill.

## Capabilities: connect scan only (the safe default)

Every scan is `nmap -sT --unprivileged`. No raw sockets, so **no `NET_RAW` / `NET_ADMIN` and `--cap-drop ALL`**.
Consequences: no SYN scan (`-sS`), no UDP scan, no OS detection (`-O`), no ARP discovery. Host discovery is TCP-connect based and is less
reliable than raw ARP/ICMP. If the owner later wants SYN/UDP/OS scans, that needs `NET_RAW` and is a separate image or an explicit launcher profile; it is not offered here.

## Network

Nmap must reach targets, so `--network none` is **not usable**. **This image requires an L3 egress allowlist** (egress-guard style: `egress-guard/` in ARTEX
allows new outbound connections only to in-scope addresses). The current ARTEX worker exit, an explicit HTTP CONNECT / SOCKS5 proxy, does not carry arbitrary
nmap connect scans (nmap's own `--proxies` is deliberately not exposed), so on a proxy-only network this image cannot scan. The launcher therefore needs an
L3-allowlisted network for it: an open decision (see the PR).

## Smoke test

`scripts/smoke.sh nmap` (tools/list + one refused call, no network). Verified locally, plus a scan of 127.0.0.1 ports 1-10 inside a `--network none` container.

## Known gaps

Requests are served one at a time and a running scan is not interruptible by MCP cancellation (ARTEX's Norma client sends `notifications/cancelled`; this server reads it only after the scan ends). The `--host-timeout 300s` / 600 s hard kill bound it.
Licence: Debian ships nmap under its own "nmap-GPL-2" terms (`/usr/share/doc/nmap/copyright` in the image); the image label says so.

amd64 only (arm64 not built). The Debian version pin stops matching when Debian ships a security revision: the build then fails loudly and `NMAP_DEB_VERSION` is bumped in a reviewed change.
