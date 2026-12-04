#!/usr/bin/env python3
"""Consistency checks, no network: tool.lock lines appear in the Dockerfile, images.lock is well formed."""
import json
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
lock = json.loads((root / "images.lock").read_text())
errs = []
ZERO = "sha256:" + "0" * 64
names = [i["server"] for i in lock["images"]]
for d in sorted(p for p in root.iterdir() if (p / "Dockerfile").is_file()):
    df = (d / "Dockerfile").read_text()
    if d.name not in names:
        errs.append("%s missing from images.lock" % d.name)
    if "ARG ARTEX_MIN=%s" % lock["artex_min"] not in df:
        errs.append("%s: ARG ARTEX_MIN default differs from images.lock artex_min" % d.name)
    if "USER 10001" not in df:
        errs.append("%s Dockerfile has no non-root USER" % d.name)
    for line in (d / "tool.lock").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        k, _, v = line.partition("=")
        if "ARG %s=%s" % (k, v) not in df:
            errs.append("%s: %s=%s is not the ARG default in the Dockerfile" % (d.name, k, v))
    stages = set(re.findall(r"^FROM .* AS (\\S+)", df, re.M))
    for m in re.finditer(r"^(?:FROM|ARG \w+_IMAGE=)\s*(?:--\S+\s+)?(\S+)", df, re.M):
        ref = m.group(1).split("=")[-1]
        if ref in stages:
            continue
        if ref.startswith("$") or ref.startswith("${") or " AS " in ref:
            continue
        if "@sha256:" not in ref and ref not in ("scratch",):
            errs.append("%s: base %s is not pinned by digest" % (d.name, ref))
for i in lock["images"]:
    dg = i["digest"]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", dg):
        errs.append("%s: bad digest format" % i["server"])
    if (dg == ZERO) == i["published"]:
        errs.append("%s: published flag disagrees with digest placeholder" % i["server"])
if errs:
    print("\n".join(errs))
    sys.exit(1)
print("locks ok: %s" % ", ".join(names))
