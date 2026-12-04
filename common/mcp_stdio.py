"""Minimal MCP server over stdio (newline-delimited JSON-RPC 2.0), standard library only.

Why this exists: the wrappers in this repository expose one CLI tool each, with a
fixed, validated argument surface. A general MCP SDK would add a dependency tree
that has to be pinned and audited for no benefit. This file is the whole
protocol surface: initialize, ping, tools/list, tools/call.

Rules the framework enforces so a tool module cannot forget them:
  * stdout carries protocol messages only; diagnostics go to stderr.
  * a handler exception becomes a tool result with isError=true, never a crash.
  * every result is clipped to MAX_OUTPUT_BYTES and says so.
Requests are served one at a time (no cancellation support); a tool must bound
its own run time.
"""
import json
import sys

SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_OUTPUT_BYTES = 96 * 1024


class ToolError(Exception):
    """Raised by a tool for bad input or a failed run; shown to the model."""


def clip(text, limit=MAX_OUTPUT_BYTES):
    raw = text.encode("utf-8", "replace")
    if len(raw) <= limit:
        return text
    cut = raw[:limit].decode("utf-8", "ignore")
    return cut + "\n[output clipped at %d bytes of %d]" % (limit, len(raw))


class Server:
    def __init__(self, name, version, tools):
        """tools: list of dicts {name, description, inputSchema, handler, [readOnly]}."""
        self.name = name
        self.version = version
        self.tools = {t["name"]: t for t in tools}

    def listing(self):
        out = []
        for t in self.tools.values():
            out.append({
                "name": t["name"],
                "description": t["description"],
                "inputSchema": t["inputSchema"],
                "annotations": {"readOnlyHint": bool(t.get("readOnly", False)),
                                "openWorldHint": True},
            })
        return out

    def _result(self, rid, result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def _error(self, rid, code, message):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}

    def handle(self, msg):
        """Return a response dict, or None for notifications."""
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return self._error(None, -32600, "invalid request")
        method = msg.get("method")
        rid = msg.get("id")
        params = msg.get("params") or {}
        if rid is None:  # notification: never answered
            return None
        if method == "initialize":
            want = params.get("protocolVersion")
            ver = want if want in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
            return self._result(rid, {
                "protocolVersion": ver,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": self.name, "version": self.version},
            })
        if method == "ping":
            return self._result(rid, {})
        if method == "tools/list":
            return self._result(rid, {"tools": self.listing()})
        if method == "tools/call":
            tool = self.tools.get(params.get("name"))
            if tool is None:
                return self._error(rid, -32602, "unknown tool")
            args = params.get("arguments") or {}
            if not isinstance(args, dict):
                return self._error(rid, -32602, "arguments must be an object")
            try:
                text = tool["handler"](args)
                return self._result(rid, {"content": [{"type": "text", "text": clip(str(text))}],
                                          "isError": False})
            except ToolError as e:
                return self._result(rid, {"content": [{"type": "text", "text": clip(str(e))}],
                                          "isError": True})
            except Exception as e:  # noqa: BLE001 - a tool bug must not kill the session
                print("tool %s failed: %r" % (tool["name"], e), file=sys.stderr)
                return self._result(rid, {"content": [{"type": "text", "text": "internal error"}],
                                          "isError": True})
        return self._error(rid, -32601, "method not found")

    def serve(self):
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                resp = self._error(None, -32700, "parse error")
            else:
                resp = self.handle(msg)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, separators=(",", ":")) + "\n")
                sys.stdout.flush()


# ---- argument helpers shared by the tool modules ---------------------------

def arg_str(args, key, required=False, default=None, maxlen=256, pattern=None):
    import re
    v = args.get(key, default)
    if v is None:
        if required:
            raise ToolError("%s is required" % key)
        return None
    if not isinstance(v, str):
        raise ToolError("%s must be a string" % key)
    if len(v) > maxlen:
        raise ToolError("%s is too long (max %d)" % (key, maxlen))
    if "\n" in v or "\r" in v or "\x00" in v:
        raise ToolError("%s contains control characters" % key)
    if pattern and not re.fullmatch(pattern, v):
        raise ToolError("%s has an unsupported format" % key)
    return v


def arg_int(args, key, default, lo, hi):
    v = args.get(key, default)
    if isinstance(v, bool) or not isinstance(v, int):
        raise ToolError("%s must be an integer" % key)
    if v < lo or v > hi:
        raise ToolError("%s must be between %d and %d" % (key, lo, hi))
    return v
