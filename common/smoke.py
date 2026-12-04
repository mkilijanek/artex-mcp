#!/usr/bin/env python3
"""Stdio smoke test for an MCP image. Needs no target and no network.

usage: smoke.py EXPECTED_TOOLS_CSV -- CMD [ARGS...]
Starts CMD, performs initialize + tools/list over stdio, asserts the tool names
match EXPECTED_TOOLS_CSV exactly, then closes stdin and expects a clean exit.
Optional: env SMOKE_BAD_CALL='{"name":..,"arguments":{..}}' must come back
isError=true (proves input validation without touching a network).
"""
import json
import os
import subprocess
import sys


def main():
    expected = set(filter(None, sys.argv[1].split(",")))
    cmd = sys.argv[sys.argv.index("--") + 1:]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=sys.stderr, text=True)

    def rpc(i, method, params=None):
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": method,
                                  "params": params or {}}) + "\n")
        p.stdin.flush()
        line = p.stdout.readline()
        if not line:
            raise SystemExit("FAIL: server closed stdout during %s" % method)
        return json.loads(line)

    init = rpc(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "smoke", "version": "0"}})
    assert "result" in init, init
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    tools = rpc(2, "tools/list")["result"]["tools"]
    got = {t["name"] for t in tools}
    for t in tools:
        assert t.get("inputSchema", {}).get("type") == "object", t["name"]
    if got != expected:
        raise SystemExit("FAIL: tools %s != expected %s" % (sorted(got), sorted(expected)))
    bad = os.environ.get("SMOKE_BAD_CALL")
    if bad:
        r = rpc(3, "tools/call", json.loads(bad))["result"]
        if not r.get("isError"):
            raise SystemExit("FAIL: bad call was not refused: %s" % r)
    p.stdin.close()
    try:
        rc = p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        p.kill()
        raise SystemExit("FAIL: server did not exit on stdin EOF")
    if rc != 0:
        raise SystemExit("FAIL: exit code %d" % rc)
    print("OK %d tools: %s" % (len(got), ",".join(sorted(got))))


if __name__ == "__main__":
    main()
