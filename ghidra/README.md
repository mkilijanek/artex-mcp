# artex-mcp-ghidra

Static binary analysis (Ghidra 11.3.2 headless) as an MCP stdio server.

## How this relates to the existing Ghidra sidecar

ARTEX today talks HTTP to a **sidecar** (`docker-compose.ghidra.yml`, image `biniamfd/ghidra-headless-rest:1.2.1@sha256:9715...442d`)
through seven built-in `ghidra_*` worker tools. That sidecar has no authentication and sits on an internal compose network.

This image is the stdio form of the same thing. It is built `FROM` that exact digest, adds a ~200-line wrapper, and **starts the REST service
on 127.0.0.1 inside the same container on the first tool call**. So:

- no second container, no HTTP between ARTEX and the sidecar, no unauthenticated port on any network: it runs with `--network none`;
- the analysis engine is bit-identical to what ARTEX already pins, so results match the built-in tools;
- the analysis is static: the uploaded binary is never executed.

It does **not** replace the built-in tools by itself. Once the launcher exists ARTEX can either keep the compose sidecar (nothing changes) or switch to this image and
drop the overlay. Open decision for the owner.

## Tools

`ghidra_status`, `ghidra_analyze`, `ghidra_job`, `ghidra_functions`, `ghidra_decompile`, `ghidra_xrefs`, `ghidra_strings`, `ghidra_imports`,
`ghidra_attack_surface`. Seven of them mirror ARTEX built-ins (`ghidra_xrefs` and `ghidra_imports` are extra).

`ghidra_analyze` takes `content_b64` (decoded size up to 24 MiB, limited by the JSON-RPC line) or `path` under `/input` (a read-only input directory, if the
launcher provides one; ADR 0015 says no host mounts, so by default only `content_b64` works). Large binaries therefore need a launcher decision (see PR).

## Runtime profile

`--network none`, `--read-only`, `--cap-drop ALL`, memory 4g, cpus 2, pids 256, and three tmpfs mounts owned by uid 10001 mode 0700:
`/tmp` (512m), `/data/ghidra_projects` (512m, holds analysis projects: they die with the container) and `/home/ghidra` (128m). The image runs as uid 10001.
One analysis at a time (`MAX_CONCURRENT_ANALYSES=1`). First tool call takes some seconds while the service starts.

## Smoke test

`scripts/smoke.sh ghidra` (tools/list, one refused call, clean exit). Also verified end to end: `ghidra_status`, `ghidra_analyze` of `/usr/bin/true` (a local file),
`ghidra_job` until `done`, `ghidra_functions`, in a `--network none --read-only --cap-drop ALL` container.

## Known gaps

linux/amd64 only (the base image is). The base image is a third-party Docker Hub image (the same one ARTEX already trusts, pinned by digest); rebuilding Ghidra from the NSA release with a checksum is an alternative the owner may prefer.
The base ships Ubuntu 24.04 packages without a version pin of ours; the digest is the pin.

The base declares `VOLUME /data/ghidra_projects`. If the launcher omits the tmpfs there, Docker silently creates an anonymous volume that outlives the container: the launcher profile must always mount the tmpfs (it is in `images.lock`).
