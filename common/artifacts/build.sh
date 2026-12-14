#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
for variant in rizin/static ghidra/static playwright/local nmap/report ffuf/report; do
    tag="artex-mcp-${variant%/*}-${variant#*/}:2.0.0"
    docker build --platform linux/amd64 -t "$tag" -f "$variant/Dockerfile" .
done
python3 common/artifacts/verify.py
