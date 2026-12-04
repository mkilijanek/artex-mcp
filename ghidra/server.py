#!/usr/bin/env python3
"""MCP stdio server for Ghidra static analysis, backed by the in-image
ghidra-headless-rest sidecar (the same digest-pinned image ARTEX's docker-compose.ghidra.yml
uses). The REST service is started lazily on 127.0.0.1 inside THIS container on the first
tool call that needs it, so tools/list is instant and the container needs no network at all.
Nothing is executed from the analysed binary: analysis is static (analyzeHeadless).
"""
import atexit
import base64
import binascii
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

sys.path.insert(0, "/opt/artex-mcp")
from mcp_stdio import Server, ToolError, arg_int, arg_str  # noqa: E402

VERSION = "0.1.0"
BASE = "http://127.0.0.1:9090"
INPUT_DIR = "/input"                 # optional read-only mount chosen by the launcher
MAX_B64_BYTES = 24 * 1024 * 1024     # decoded size cap for content_b64
MAX_UPLOAD_BYTES = 512 * 1024 * 1024
MAX_RESPONSE = 8 * 1024 * 1024
_child = None


def _stop():
    if _child and _child.poll() is None:
        _child.terminate()
        try:
            _child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _child.kill()


atexit.register(_stop)


def ensure_sidecar():
    global _child
    if _child is None or _child.poll() is not None:
        _child = subprocess.Popen(
            ["uvicorn", "app:app", "--host", "127.0.0.1", "--port", "9090",
             "--workers", "1", "--no-access-log"],
            cwd="/srv", stdin=subprocess.DEVNULL, stdout=sys.stderr, stderr=sys.stderr,
            env=dict(os.environ, MAX_CONCURRENT_ANALYSES="1",
                     MAX_UPLOAD_SIZE=str(MAX_UPLOAD_BYTES)))
    deadline = time.time() + 90
    while time.time() < deadline:
        if _child.poll() is not None:
            raise ToolError("ghidra sidecar exited during start-up (see container stderr)")
        try:
            with urllib.request.urlopen(BASE + "/v1/health", timeout=2) as r:
                if r.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    raise ToolError("ghidra sidecar did not become healthy in 90s")


def call(method, path, query=None, body=None, ctype=None):
    ensure_sidecar()
    url = BASE + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Accept", "application/json")
    if ctype:
        req.add_header("Content-Type", ctype)
    # Direct, no proxy: only ever 127.0.0.1.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=300) as r:
            raw = r.read(MAX_RESPONSE + 1)
    except urllib.error.HTTPError as e:
        raise ToolError("sidecar HTTP %d: %s" % (e.code, e.read(2000).decode("utf-8", "replace")))
    except (urllib.error.URLError, OSError) as e:
        raise ToolError("sidecar unreachable: %s" % e)
    if len(raw) > MAX_RESPONSE:
        raise ToolError("sidecar response too large")
    try:
        return json.dumps(json.loads(raw), indent=1)
    except ValueError:
        return raw.decode("utf-8", "replace")


def job_id(args):
    return arg_str(args, "job_id", required=True, maxlen=128, pattern=r"[A-Za-z0-9_\-]+")


def addr(args):
    a = arg_str(args, "addr", required=True, maxlen=64, pattern=r"[0-9A-Za-z:_]+")
    if ".." in a:
        raise ToolError("invalid addr")
    return a


def page(args):
    q = {}
    off = arg_int(args, "offset", 0, 0, 10**9)
    lim = arg_int(args, "limit", 100, 1, 1000)
    q["offset"] = off
    q["limit"] = lim
    return q


def status(args):
    return "\n".join(call("GET", p) for p in ("/v1/health", "/v1/version", "/v1/capabilities"))


def analyze(args):
    filename = os.path.basename(arg_str(args, "filename", default="sample.bin", maxlen=128,
                                        pattern=r"[A-Za-z0-9._\-]+"))
    if args.get("content_b64") is not None:
        b64 = arg_str(args, "content_b64", maxlen=MAX_B64_BYTES * 4 // 3 + 8)
        try:
            data = base64.b64decode(b64, validate=True)
        except (binascii.Error, ValueError):
            raise ToolError("content_b64 is not valid base64")
        if len(data) > MAX_B64_BYTES:
            raise ToolError("content_b64 exceeds %d bytes; use path under %s" % (MAX_B64_BYTES, INPUT_DIR))
    elif args.get("path") is not None:
        p = os.path.realpath(arg_str(args, "path", required=True, maxlen=512))
        root = os.path.realpath(INPUT_DIR)
        if not (p == root or p.startswith(root + os.sep)) or not os.path.isfile(p):
            raise ToolError("path must be a regular file under %s" % INPUT_DIR)
        if os.path.getsize(p) > MAX_UPLOAD_BYTES:
            raise ToolError("file exceeds %d bytes" % MAX_UPLOAD_BYTES)
        with open(p, "rb") as f:
            data = f.read()
    else:
        raise ToolError("give content_b64 or path")
    b = "----artex" + uuid.uuid4().hex
    body = (("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\n"
             "Content-Type: application/octet-stream\r\n\r\n" % (b, filename)).encode()
            + data + ("\r\n--%s--\r\n" % b).encode())
    return call("POST", "/v1/jobs", body=body, ctype="multipart/form-data; boundary=" + b)


def job(args):
    return call("GET", "/v1/jobs/" + urllib.parse.quote(job_id(args), safe=""))


def functions(args):
    q = page(args)
    s = arg_str(args, "search", maxlen=128)
    if s:
        q["q"] = s
    return call("GET", "/v1/results/%s/functions" % job_id(args), q)


def decompile(args):
    return call("GET", "/v1/results/%s/function/%s/decompile" % (job_id(args), addr(args)))


def xrefs(args):
    return call("GET", "/v1/results/%s/xrefs/%s" % (job_id(args), addr(args)))


def strings(args):
    q = page(args)
    ml = arg_int(args, "min_length", 4, 1, 1000)
    q["min_length"] = ml
    return call("GET", "/v1/results/%s/strings" % job_id(args), q)


def imports(args):
    return call("GET", "/v1/results/%s/imports" % job_id(args), page(args))


def attack_surface(args):
    q = page(args)
    for k in ("band", "category"):
        v = arg_str(args, k, maxlen=32, pattern=r"[A-Za-z0-9_\-]+")
        if v:
            q[k] = v
    s = arg_str(args, "search", maxlen=128)
    if s:
        q["q"] = s
    ms = arg_int(args, "min_score", 0, 0, 1000)
    if ms:
        q["min_score"] = ms
    return call("GET", "/v1/results/%s/security/functions" % job_id(args), q)


JOB = {"job_id": {"type": "string"}}
PAGE = {"offset": {"type": "integer", "minimum": 0}, "limit": {"type": "integer", "minimum": 1, "maximum": 1000}}


def sch(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


TOOLS = [
    {"name": "ghidra_status", "handler": status, "readOnly": True,
     "description": "Health, version and capabilities of the in-container Ghidra service. Starts it on first use.",
     "inputSchema": sch({})},
    {"name": "ghidra_analyze", "handler": analyze,
     "description": "Upload a binary (content_b64 up to 24 MiB, or path under /input) and start static analysis. Returns job_id. The binary is never executed.",
     "inputSchema": sch({"content_b64": {"type": "string"}, "path": {"type": "string"}, "filename": {"type": "string"}})},
    {"name": "ghidra_job", "handler": job, "readOnly": True,
     "description": "Job state: queued, running, done, failed, cancelled, interrupted.",
     "inputSchema": sch(JOB, ["job_id"])},
    {"name": "ghidra_functions", "handler": functions, "readOnly": True,
     "description": "List functions, optionally filtered by name or address.",
     "inputSchema": sch(dict(JOB, search={"type": "string"}, **PAGE), ["job_id"])},
    {"name": "ghidra_decompile", "handler": decompile, "readOnly": True,
     "description": "C-like pseudocode of one function by address.",
     "inputSchema": sch(dict(JOB, addr={"type": "string"}), ["job_id", "addr"])},
    {"name": "ghidra_xrefs", "handler": xrefs, "readOnly": True,
     "description": "Cross references to an address.",
     "inputSchema": sch(dict(JOB, addr={"type": "string"}), ["job_id", "addr"])},
    {"name": "ghidra_strings", "handler": strings, "readOnly": True,
     "description": "Printable strings with a minimum length.",
     "inputSchema": sch(dict(JOB, min_length={"type": "integer", "minimum": 1}, **PAGE), ["job_id"])},
    {"name": "ghidra_imports", "handler": imports, "readOnly": True,
     "description": "Imported symbols.",
     "inputSchema": sch(dict(JOB, **PAGE), ["job_id"])},
    {"name": "ghidra_attack_surface", "handler": attack_surface, "readOnly": True,
     "description": "Functions ranked by the sidecar's deterministic attack-surface score. A review prior, not a verdict.",
     "inputSchema": sch(dict(JOB, band={"type": "string"}, category={"type": "string"},
                             search={"type": "string"}, min_score={"type": "integer", "minimum": 0}, **PAGE), ["job_id"])},
]

if __name__ == "__main__":
    try:
        Server("artex-mcp-ghidra", VERSION, TOOLS).serve()
    finally:
        _stop()
