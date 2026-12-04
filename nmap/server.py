#!/usr/bin/env python3
"""MCP stdio server wrapping nmap, connect scans only.

Safety model (see README): every scan is `nmap -sT --unprivileged`, so the
process needs no capabilities and cannot send raw packets. The caller cannot
pass nmap flags: each tool builds the argv from validated fields. NSE is limited
to a fixed list of non-intrusive scripts. No file input/output options exist.
Scope is NOT decided here: the network the container is attached to (egress
allowlist) decides which targets are reachable; this wrapper only checks syntax.
"""
import ipaddress
import re
import subprocess
import sys

sys.path.insert(0, "/opt/artex-mcp")
from mcp_stdio import Server, ToolError, arg_int, arg_str  # noqa: E402

VERSION = "0.1.0"
NMAP = "/usr/bin/nmap"
HARD_TIMEOUT_S = 600
MAX_TARGETS = 16
MIN_PREFIX_V4 = 24  # at most 256 addresses per CIDR entry
HOST_RE = r"[A-Za-z0-9][A-Za-z0-9.\-]{0,252}"
RANGE_RE = r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}-\d{1,3}"
SAFE_SCRIPTS = (
    "banner", "http-title", "http-headers", "http-methods", "http-robots.txt",
    "ssl-cert", "ssl-enum-ciphers", "ssh-hostkey", "ssh2-enum-algos",
    "dns-nsid", "ftp-anon", "smtp-commands", "smb-protocols", "rdp-ntlm-info",
)


def parse_targets(args):
    raw = arg_str(args, "target", required=True, maxlen=512)
    out = []
    for t in re.split(r"[,\s]+", raw.strip()):
        if not t:
            continue
        if t.startswith("-"):
            raise ToolError("target may not start with '-'")
        if "/" in t:
            try:
                net = ipaddress.ip_network(t, strict=False)
            except ValueError:
                raise ToolError("invalid CIDR: %s" % t)
            if net.version == 4 and net.prefixlen < MIN_PREFIX_V4:
                raise ToolError("CIDR too large (smallest allowed prefix /%d)" % MIN_PREFIX_V4)
            if net.version == 6 and net.prefixlen < 120:
                raise ToolError("IPv6 CIDR too large (smallest allowed prefix /120)")
        elif re.fullmatch(RANGE_RE, t):
            pass
        elif ":" in t:
            try:
                ipaddress.IPv6Address(t)
            except ValueError:
                raise ToolError("invalid IPv6 address: %s" % t)
        elif not re.fullmatch(HOST_RE, t):
            raise ToolError("invalid target: %s" % t)
        out.append(t)
    if not out:
        raise ToolError("target is required")
    if len(out) > MAX_TARGETS:
        raise ToolError("at most %d targets per call" % MAX_TARGETS)
    return out


def ports_arg(args, default_top=100):
    ports = arg_str(args, "ports", maxlen=256, pattern=r"[0-9,\-]+")
    if ports:
        for part in ports.split(","):
            m = re.fullmatch(r"(\d{1,5})(?:-(\d{1,5}))?", part)
            if not m:
                raise ToolError("invalid ports list")
            lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
            if lo < 1 or hi > 65535 or lo > hi:
                raise ToolError("port out of range")
        return ["-p", ports]
    return ["--top-ports", str(arg_int(args, "top_ports", default_top, 1, 1000))]


def common(args):
    timing = arg_int(args, "timing", 3, 1, 4)  # T5 "insane" is refused
    rate = arg_int(args, "max_rate", 100, 1, 1000)
    argv = ["-sT", "--unprivileged", "-T%d" % timing, "--max-rate", str(rate),
            "--max-retries", "2", "--host-timeout", "300s", "-oN", "-"]
    if args.get("skip_ping"):
        argv.append("-Pn")
    return argv


def run(argv):
    cmd = [NMAP] + argv
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=HARD_TIMEOUT_S,
                           env={"PATH": "/usr/bin", "HOME": "/tmp", "LC_ALL": "C.UTF-8"},
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise ToolError("nmap exceeded %ds and was killed" % HARD_TIMEOUT_S)
    out = p.stdout
    if p.returncode != 0:
        raise ToolError("nmap exit %d\n%s\n%s" % (p.returncode, out, p.stderr))
    return out + (("\n[stderr]\n" + p.stderr) if p.stderr.strip() else "")


def port_scan(args):
    return run(common(args) + ports_arg(args) + ["--"] + parse_targets(args))


def service_scan(args):
    inten = arg_int(args, "version_intensity", 2, 0, 5)
    return run(common(args) + ports_arg(args, 100) + ["-sV", "--version-intensity", str(inten)]
               + ["--"] + parse_targets(args))


def host_discovery(args):
    argv = common(args)
    argv = [a for a in argv if a != "-Pn"] + ["-sn"]
    return run(argv + ["--"] + parse_targets(args))


def script_scan(args):
    scripts = args.get("scripts")
    if not isinstance(scripts, list) or not scripts or len(scripts) > 8:
        raise ToolError("scripts must be a list of 1-8 names from the allowlist")
    for s in scripts:
        if s not in SAFE_SCRIPTS:
            raise ToolError("script not allowed: %r (allowed: %s)" % (s, ", ".join(SAFE_SCRIPTS)))
    if not args.get("ports"):
        raise ToolError("ports is required for script_scan")
    return run(common(args) + ports_arg(args) + ["--script", ",".join(scripts)]
               + ["--"] + parse_targets(args))


TARGET = {"type": "string", "description": "Hosts, IPv4/IPv6, IPv4 ranges (1.2.3.4-9) or CIDR no larger than /24; comma/space separated, max 16."}
PORTS = {"type": "string", "description": "e.g. 22,80,8000-8100. Omit to use top_ports."}
COMMON = {
    "ports": PORTS,
    "top_ports": {"type": "integer", "minimum": 1, "maximum": 1000, "description": "Used when ports is omitted. Default 100."},
    "timing": {"type": "integer", "minimum": 1, "maximum": 4, "description": "nmap -T level, default 3 (5 is refused)."},
    "max_rate": {"type": "integer", "minimum": 1, "maximum": 1000, "description": "Packets per second cap, default 100."},
    "skip_ping": {"type": "boolean", "description": "-Pn: treat hosts as up."},
}


def schema(extra=None, required=("target",), drop=()):
    props = {"target": TARGET}
    props.update({k: v for k, v in COMMON.items() if k not in drop})
    props.update(extra or {})
    return {"type": "object", "properties": props, "required": list(required),
            "additionalProperties": False}


TOOLS = [
    {"name": "nmap_port_scan", "readOnly": True, "handler": port_scan,
     "description": "TCP connect scan (-sT) of the given ports. No raw sockets, no capabilities needed.",
     "inputSchema": schema()},
    {"name": "nmap_service_scan", "readOnly": True, "handler": service_scan,
     "description": "Connect scan plus service/version detection (-sV, intensity 0-5, default 2).",
     "inputSchema": schema({"version_intensity": {"type": "integer", "minimum": 0, "maximum": 5}})},
    {"name": "nmap_host_discovery", "readOnly": True, "handler": host_discovery,
     "description": "Host discovery only (-sn) with unprivileged TCP connect probes; no port scan.",
     "inputSchema": schema(drop=("ports", "top_ports", "skip_ping"))},
    {"name": "nmap_script_scan", "readOnly": True, "handler": script_scan,
     "description": "Run allowlisted non-intrusive NSE scripts on explicit ports.",
     "inputSchema": schema({"scripts": {"type": "array", "maxItems": 8,
                                        "items": {"type": "string", "enum": list(SAFE_SCRIPTS)}}},
                           required=("target", "ports", "scripts"), drop=("top_ports",))},
]

if __name__ == "__main__":
    Server("artex-mcp-nmap", VERSION, TOOLS).serve()
