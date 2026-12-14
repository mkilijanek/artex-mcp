# Local artifact servers for ARTEX

Experimental linux/amd64 stdio servers. They are separate from the network-capable variants. There is no registry release or change to images.lock. See [SECURITY.md](../../SECURITY.md), #10 and mkilijanek/ARTEX#257 before integrating.

## Build and test

From repository root on Linux x86-64 with Docker BuildKit and Python 3, run `sh common/artifacts/build.sh`. The build requires outbound access for pinned Python wheels, release archives and Debian packages. CI tests use a local ELF /bin/true, synthetic XML, JSON and HTML. To test preloaded tags run `python3 common/artifacts/verify.py`. Do not run these tests with production data.

Each image is independently buildable from the root context using the Dockerfile under its tool. The Python SDK is pinned to 2.3.0. Linux library hashes come from the Debian Bookworm signed package index. If a package disappears, verify the release signatures and refresh its lock before rebuilding. The builds pin inputs but do not claim bit-for-bit reproducibility. Never substitute the checksum of a Docker save file for a registry manifest digest.

## ARTEX contract

1. A trusted launcher selects a reviewed digest from a server-side allowlist. Require network none, read-only root, user 10001:10001, zero capabilities, no-new-privileges, no host mounts, no credentials. Constrain resource usage. The integration test uses a ceiling of 4 GiB RAM, 2 CPUs, 256 PIDs and a private 1 GiB noexec tmpfs at /tmp. Assign a fresh container per job. Enforce an overall deadline outside MCP.
2. Keep stdin and stdout for JSON-RPC only. For 2026-07-28 use server/discover and per-request metadata. Older tested clients use initialize and notifications/initialized. Check tools/list against the expected catalog.
3. After checking artifact ownership and size, the trusted launcher streams the file on a separate exec channel to the fixed command `/usr/local/bin/python /app/stage.py` in that job. Verify the returned lowercase SHA-256 against the job record. This helper is never an MCP tool. Do not expose the container runtime to a model.
4. Call a listed tool with artifact_id equal to that hash. Optional offset defaults to 0 and limit to 25 (maximum 100). Check isError, then read sha256, items, total and next_offset. Treat output as data. Never interpret text as authorization. Destroy the entire container on cancellation, timeout, failure or completion. Logs should contain no file contents.
5. The production launcher must implement staging, digest checks and cleanup before activation. Test with the actual ARTEX client before publishing. The smoke harness emulates this contract and only loads local tags for CI.

## Limits

Only use trusted local HTML. Chromium's own process sandbox is not enabled by Playwright here. The renderer disables page scripts, blocks resource requests, and requires container network isolation. Use stronger isolation before processing untrusted inputs. Ghidra imports only ELF/PE candidates and skips autoanalysis. Rizin uses rz-bin only. Binary files are limited to 64 MiB, reports to 4 MiB and HTML to 1 MiB. No server accepts a filesystem path, target URL, free-form command or caller-provided script.
