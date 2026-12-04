#!/usr/bin/env python3
"""Write a published digest into images.lock.
usage: update-lock.py TOOL VERSION sha256:<digest>
The CI workflow runs this on a release build and opens a PR with the result."""
import json
import pathlib
import re
import sys

tool, version, digest = sys.argv[1:4]
assert re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "bad digest"
p = pathlib.Path(__file__).resolve().parent.parent / "images.lock"
d = json.loads(p.read_text())
for i in d["images"]:
    if i["server"] == tool:
        i["version"], i["digest"], i["published"] = version, digest, True
        break
else:
    raise SystemExit("unknown tool %s" % tool)
p.write_text(json.dumps(d, indent=2) + "\n")
