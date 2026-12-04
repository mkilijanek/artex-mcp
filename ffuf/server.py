#!/usr/bin/env python3
"""MCP stdio server wrapping ffuf with a fixed, validated argument surface.

The caller never passes ffuf flags. Each tool builds argv from checked fields,
caps rate, threads and run time, never follows redirects, never uses a proxy,
a request file or a replay target, and reads wordlists only from the built-in
list or from words given inline (written to a private temp file).
Scope is NOT decided here: the container's network (egress allowlist) is.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

sys.path.insert(0, "/opt/artex-mcp")
from mcp_stdio import Server, ToolError, arg_int, arg_str  # noqa: E402

VERSION = "0.1.0"
FFUF = "/usr/local/bin/ffuf"
BUILTIN = {"common": "/opt/artex-mcp/wordlists/common.txt"}
MAX_WORDS = 2000
# Set once by the launcher, never by a tool argument: http://host:port or socks5://host:port.
PROXY = os.environ.get("ARTEX_MCP_PROXY", "")
if PROXY and not re.fullmatch(r"(http|socks5)://[A-Za-z0-9.\-]{1,253}:\d{1,5}", PROXY):
    sys.exit("ARTEX_MCP_PROXY must look like http://host:port or socks5://host:port")
HOST_CHARS = re.compile(r"[A-Za-z0-9.\-]{1,253}|\[[0-9A-Fa-f:]{2,45}\]")


def check_url(u, label="url"):
    if not isinstance(u, str) or len(u) > 1024 or re.search(r"[\s\x00-\x1f]", u or ""):
        raise ToolError("%s must be a string without whitespace (max 1024)" % label)
    if "FUZZ" in u:
        raise ToolError("do not put FUZZ in the url; the tool places it")
    p = urlsplit(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ToolError("%s must be http(s)://host[:port]/path" % label)
    if p.username or p.password or "@" in p.netloc:
        raise ToolError("credentials in the url are not accepted")
    host = p.netloc.rsplit(":", 1)[0] if not p.netloc.endswith("]") else p.netloc
    if not HOST_CHARS.fullmatch(host):
        raise ToolError("invalid host in %s" % label)
    if p.query or p.fragment:
        raise ToolError("%s must not carry a query or fragment" % label)
    return u


def wordlist(args, tmp):
    words = args.get("words")
    if words is not None:
        if not isinstance(words, list) or not words or len(words) > MAX_WORDS:
            raise ToolError("words must be a list of 1-%d strings" % MAX_WORDS)
        path = os.path.join(tmp, "words.txt")
        with open(path, "w") as f:
            for w in words:
                if not isinstance(w, str) or not w or len(w) > 128 or re.search(r"[\x00-\x1f]", w):
                    raise ToolError("invalid word in words")
                f.write(w + "\n")
        return path
    name = arg_str(args, "wordlist", default="common", maxlen=32)
    if name not in BUILTIN:
        raise ToolError("unknown wordlist %r (built-in: %s); or pass words[]" % (name, ", ".join(BUILTIN)))
    return BUILTIN[name]


def csv_codes(args, key, default):
    v = arg_str(args, key, default=default, maxlen=64, pattern=r"(all|[0-9,\-]+)")
    return v


def run_ffuf(args, url, wl, extra, tmp):
    rate = arg_int(args, "rate", 20, 1, 100)
    threads = arg_int(args, "threads", 10, 1, 40)
    maxtime = arg_int(args, "max_seconds", 120, 5, 600)
    out = os.path.join(tmp, "out.json")
    argv = [FFUF, "-u", url, "-w", wl + ":FUZZ", "-s", "-noninteractive",
            "-rate", str(rate), "-t", str(threads), "-maxtime", str(maxtime),
            "-timeout", "10", "-mc", csv_codes(args, "match_codes", "200-299,301,302,307,401,403,405"),
            "-of", "json", "-o", out]
    if args.get("filter_codes"):
        argv += ["-fc", csv_codes(args, "filter_codes", "")]
    if args.get("filter_size") is not None:
        argv += ["-fs", str(arg_int(args, "filter_size", 0, 0, 100000000))]
    if args.get("auto_calibrate", True):
        argv.append("-ac")
    if PROXY:
        argv += ["-x", PROXY]
    argv += extra
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=maxtime + 30,
                           env={"PATH": "/usr/bin", "HOME": tmp, "LC_ALL": "C.UTF-8"},
                           stdin=subprocess.DEVNULL, cwd=tmp)
    except subprocess.TimeoutExpired:
        raise ToolError("ffuf exceeded its deadline and was killed")
    if p.returncode != 0 and not os.path.exists(out):
        raise ToolError("ffuf exit %d\n%s" % (p.returncode, (p.stdout + p.stderr)[-4000:]))
    try:
        with open(out) as f:
            res = json.load(f).get("results") or []
    except (OSError, ValueError):
        res = []
    lines = ["%s\tsize=%s\twords=%s\tlines=%s\t%s\t%s" % (
        r.get("status"), r.get("length"), r.get("words"), r.get("lines"),
        (r.get("input") or {}).get("FUZZ", ""), r.get("url"))
        for r in res[:500]]
    head = "%d result(s)%s" % (len(res), " (first 500 shown)" if len(res) > 500 else "")
    return head + ("\n" + "\n".join(lines) if lines else "")


def dir_fuzz(args):
    url = check_url(arg_str(args, "url", required=True, maxlen=1024)).rstrip("/") + "/FUZZ"
    extra = []
    ext = arg_str(args, "extensions", maxlen=128, pattern=r"(\.?[A-Za-z0-9]{1,10})(,\.?[A-Za-z0-9]{1,10})*")
    if ext:
        extra += ["-e", ",".join("." + e.lstrip(".") for e in ext.split(","))]
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        return run_ffuf(args, url, wordlist(args, tmp), extra, tmp)


def param_fuzz(args):
    base = check_url(arg_str(args, "url", required=True, maxlen=1024))
    value = arg_str(args, "value", default="1", maxlen=64, pattern=r"[A-Za-z0-9._\-]{0,64}")
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        return run_ffuf(args, "%s?FUZZ=%s" % (base, value), wordlist(args, tmp), [], tmp)


def vhost_fuzz(args):
    url = check_url(arg_str(args, "url", required=True, maxlen=1024))
    domain = arg_str(args, "domain", required=True, maxlen=253, pattern=r"[A-Za-z0-9][A-Za-z0-9.\-]*")
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        return run_ffuf(args, url, wordlist(args, tmp), ["-H", "Host: FUZZ.%s" % domain], tmp)


COMMON_PROPS = {
    "wordlist": {"type": "string", "enum": list(BUILTIN), "description": "Built-in wordlist (default common, SecLists Discovery/Web-Content/common.txt)."},
    "words": {"type": "array", "items": {"type": "string"}, "maxItems": MAX_WORDS, "description": "Inline words; overrides wordlist."},
    "rate": {"type": "integer", "minimum": 1, "maximum": 100, "description": "Requests per second, default 20."},
    "threads": {"type": "integer", "minimum": 1, "maximum": 40},
    "max_seconds": {"type": "integer", "minimum": 5, "maximum": 600, "description": "Hard run-time cap, default 120."},
    "match_codes": {"type": "string", "description": "ffuf -mc, default 200-299,301,302,307,401,403,405"},
    "filter_codes": {"type": "string"},
    "filter_size": {"type": "integer"},
    "auto_calibrate": {"type": "boolean", "description": "ffuf -ac, default true."},
}


def schema(extra, required):
    props = {"url": {"type": "string", "description": "http(s)://host[:port]/base/path, no query"}}
    props.update(extra)
    props.update(COMMON_PROPS)
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


TOOLS = [
    {"name": "ffuf_dir", "handler": dir_fuzz, "readOnly": True,
     "description": "Content discovery: GET <url>/FUZZ[ext]. Redirects are not followed.",
     "inputSchema": schema({"extensions": {"type": "string", "description": "comma list, e.g. php,bak"}}, ["url"])},
    {"name": "ffuf_param", "handler": param_fuzz, "readOnly": True,
     "description": "Query parameter name discovery: GET <url>?FUZZ=<value>.",
     "inputSchema": schema({"value": {"type": "string"}}, ["url"])},
    {"name": "ffuf_vhost", "handler": vhost_fuzz, "readOnly": True,
     "description": "Virtual host discovery: Host: FUZZ.<domain> against <url>.",
     "inputSchema": schema({"domain": {"type": "string"}}, ["url", "domain"])},
]

if __name__ == "__main__":
    Server("artex-mcp-ffuf", VERSION, TOOLS).serve()
