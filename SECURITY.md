# Security

## The rule

**These images only run through the ARTEX launcher, with the fixed flags below.** Running one any other way
(your own `docker run`, a compose file, a privileged or host-mounted container) is unsupported and defeats the design,
because the isolation lives in the flags, not in the image. The images are offensive-security tooling: use them only against systems you are authorised to test.

Fixed profile (ARTEX ADR 0015, owner decisions of 2026-12-04):

- not privileged; `--cap-drop ALL`, no `--cap-add`; `no-new-privileges`
- **no host mounts**, no container-runtime socket; scratch space only as bounded `tmpfs`
- `--read-only` root file system, non-root user (uid/gid 10001)
- memory, CPU and PID limits (values per image in `images.lock`)
- `--network none`, or an `internal: true` network whose only exit is the ARTEX egress proxy / egress-guard allowlist
- image referenced by **digest** from `images.lock`, never by tag; a placeholder digest is refused
- the launcher takes a server name from configuration, never an image, argument, mount or flag from a caller
- no secrets in the container environment

## What the wrappers do and do not do

Wrapper input validation (no free-form CLI flags, caps on rate/time/output) is defence in depth, not the scope boundary.
**Scope is enforced by the network the container is attached to**, not by the wrapper.

## Supply chain

Base images by digest; downloads verified by SHA-256; npm by lockfile integrity with `--ignore-scripts`; apt packages by exact version.
CI publishes provenance and an SBOM with each image. Known gaps are listed in each tool README.

## Reporting

Open a private security advisory on this repository (Security tab, "Report a vulnerability").
