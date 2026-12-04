# artex-mcp

Container images of offensive-security tools exposed as [MCP](https://modelcontextprotocol.io) servers
over **stdio**, for [ARTEX](https://github.com/mkilijanek/ARTEX). One directory per tool, one image per
tool, each with its own pinned dependencies.

These images are **not** meant to be run by hand against anything you do not own. They are started by the
ARTEX launcher (ARTEX ADR 0015, "MCP servers in separate containers") with fixed flags. See [SECURITY.md](SECURITY.md).

| Tool | Image | MCP server | Network | Capabilities | Built here |
|---|---|---|---|---|---|
| [nmap](nmap/) | `ghcr.io/mkilijanek/artex-mcp-nmap` | own wrapper, 4 tools, connect scan only | internal + egress guard | none | yes, smoke-tested |
| [ffuf](ffuf/) | `ghcr.io/mkilijanek/artex-mcp-ffuf` | own wrapper, 3 tools | internal + egress guard | none | yes, smoke-tested |
| [playwright](playwright/) | `ghcr.io/mkilijanek/artex-mcp-playwright` | upstream `@playwright/mcp`, pinned | internal + egress guard | none | yes, smoke-tested |
| [ghidra](ghidra/) | `ghcr.io/mkilijanek/artex-mcp-ghidra` | own wrapper over the pinned ghidra-headless-rest image, 9 tools | **none** | none | yes, smoke-tested, analysed a local binary |

## Layout

```
common/mcp_stdio.py     stdlib-only MCP stdio server (initialize, ping, tools/list, tools/call); copied into the wrapper images
common/smoke.py         stdio smoke client
<tool>/Dockerfile       build recipe, pinned by digest and checksum, non-root (uid 10001)
<tool>/server.py        the MCP wrapper (nmap, ffuf, ghidra)
<tool>/tool.lock        every pinned input of that image (checked against the Dockerfile)
<tool>/expected-tools.txt, smoke-bad-call.json   what scripts/smoke.sh asserts
<tool>/README.md        tools exposed, capabilities, network expectation
images.lock             what ARTEX consumes: tool, version, digest, runtime profile
scripts/                smoke.sh, check-locks.py, update-lock.py
.github/workflows/images.yml
SECURITY.md
```

## Protocol notes

The wrappers speak newline-delimited JSON-RPC and negotiate `2025-06-18`, `2025-03-26` or `2024-11-05`, answering with the client's version when it is in that list.
ARTEX's Norma v0.22.0 client offers only `2024-11-05` (it first probes `server/discover`, which these servers answer with "method not found", then falls back to `initialize`); checked in the module source, not run against it.
The wrappers handle one request at a time and do not act on `notifications/cancelled` while a call runs (bounded by each tool's time cap).

## Build and test

```
make check          # offline lock consistency
make                # check + build all (tag artex-mcp-<tool>:dev)
make nmap           # build one
make smoke-nmap     # or: scripts/smoke.sh nmap  (docker run -i with the launcher's flags, --network none)
```

The smoke test sends `initialize` and `tools/list` over stdio, asserts the exact tool set, sends one
invalid call that must be refused, and closes stdin expecting a clean exit. It needs no target and no network.
The playwright image is about 1.3 GB and the ghidra image about 1.5 GB; nmap and ffuf are small.

Single-stage Dockerfiles (nmap, ghidra) are deliberate: nothing is compiled or downloaded in them (apt installs one pinned package; the ghidra image copies two files onto a pinned base), so a builder stage would only add a layer. ffuf (fetch stage) and playwright (deps stage) are multi-stage.

## Why wrappers for nmap, ffuf and ghidra, upstream for playwright

Checked 2026-12-04 (search only, not audited line by line):

- **nmap, ffuf**: community MCP servers exist (the `cyproxio/mcp-for-security` collection, the `FuzzingLabs/mcp-security-hub`
  collection). Their tools pass free-form arguments to the CLI. For a tool pointed at targets the argument surface is the
  attack surface, so this repo uses a ~150-line wrapper per tool that builds argv from validated fields and has no
  dependency beyond the Python standard library.
- **ghidra**: the popular `LaurieWired/GhidraMCP` and similar need a running Ghidra GUI/plugin; `pyghidra-mcp` variants pull a large Python tree.
  ARTEX already pins a headless REST image, so the wrapper reuses it (see [ghidra/README.md](ghidra/README.md)).
- **playwright**: Microsoft's `@playwright/mcp` is the maintained MCP server for Playwright and ARTEX already runs it; it is installed
  from a lockfile with integrity hashes and not wrapped.

## How these images are linked to the ARTEX image

Three links, all by data, none by code:

1. **`images.lock`** is the dependency list. ARTEX vendors a copy (or fetches the release asset) at its own release time and
   the launcher resolves a server name from ARTEX configuration to `image@digest` through it. A digest of
   `sha256:000...000` means "not published"; the launcher must refuse it.
2. **`artex_min`** in `images.lock` is baked into every image as the `io.artex.mcp.requires-artex-min` label (Makefile and workflow pass it from the lock; `make check` asserts the Dockerfile defaults agree).
   The launcher should refuse an image whose label does not match its lock entry. `0.7.1` is a **placeholder** (the current ARTEX release): no ARTEX release has a launcher yet, so set it to the first release that does.
3. **Release coupling**: an ARTEX release pins the lock it was tested with (a file in the ARTEX repo, updated by PR from the
   `images.lock` artifact the `images` workflow produces on every main/tag build). Bumping a tool is therefore a reviewed ARTEX change, never a tag move.

Nothing in this repository is implemented in ARTEX yet.

## Adding a tool

Create `<tool>/` with the files above, add the tool to `TOOLS` in the Makefile, the workflow matrix and `images.lock`, and run `make check`.

## Licence

See [LICENSE](LICENSE). Each image bundles third-party software under its own licence (nmap: Nmap Public Source License / GPL-style terms;
ffuf: MIT; Playwright: Apache-2.0; Ghidra: Apache-2.0; SecLists `common.txt`: MIT).

## Notes for the owner

- New GHCR packages are **private** by default. Either make the four `artex-mcp-*` packages public after the first push or give the launcher pull credentials.
