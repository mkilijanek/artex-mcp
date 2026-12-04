#!/usr/bin/env bash
# Smoke test: initialize + tools/list over stdio, plus one refused bad call.
# Needs no target and no network. Runs the image with the launcher's fixed flags.
# usage: scripts/smoke.sh <tool> [image]
set -euo pipefail
tool="${1:?tool}"
here="$(cd "$(dirname "$0")/.." && pwd)"
image="${2:-artex-mcp-${tool}:dev}"
expected="$(cat "$here/$tool/expected-tools.txt")"
bad="$(cat "$here/$tool/smoke-bad-call.json" 2>/dev/null || true)"

flags=(--rm -i --network none --read-only --cap-drop ALL
  --security-opt no-new-privileges:true --pids-limit 512 --memory 1g --cpus 1
  --tmpfs /tmp:rw,noexec,nosuid,size=128m,uid=10001,gid=10001,mode=0700)
extra=()
case "$tool" in
  playwright) flags=("${flags[@]/noexec,/}") ;; # chromium needs exec on its scratch dir
  ghidra) flags+=(--tmpfs /data/ghidra_projects:rw,nosuid,size=512m,uid=10001,gid=10001,mode=0700
                  --tmpfs /home/ghidra:rw,nosuid,size=128m,uid=10001,gid=10001,mode=0700) ;;
esac
SMOKE_BAD_CALL="$bad" python3 -I "$here/common/smoke.py" "$expected" -- \
  docker run "${flags[@]}" "${extra[@]}" "$image"
