"""Run wire checks with Docker or with bwrap against extracted image filesystems."""
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile
import uuid

FIXTURES = {
    "nmap-report": (b'<?xml version="1.0"?><!DOCTYPE nmaprun><nmaprun><host><ports><port><state state="closed"/></port></ports></host><runstats><hosts up="1" down="0" total="1"/></runstats></nmaprun>', {"nmap_summary": ("up", 1), "nmap_state_counts": ("state","closed")}),
    "ffuf-report": (b'{"results":[{"status":200,"length":10},{"status":404,"length":22}]}', {"ffuf_summary": ("response_bytes",32), "ffuf_status_counts": ("status",200)}),
    "playwright-local": (b'<html><body><h1>Test</h1></body></html>', {"playwright_headings": ("text","Test"), "playwright_layout": ("width",1280)}),
    "ghidra-static": (Path("/bin/true").read_bytes(), {"ghidra_program": ("bits",64), "ghidra_memory_map": None}),
    "rizin-static": (Path("/bin/true").read_bytes(), {"binary_info": ("bintype","elf"), "sections": None, "imports": None, "libraries": None}),
}


def test(module, version, base):
    data, checks = FIXTURES[module]
    key = hashlib.sha256(data).hexdigest()
    name = "offline-test-" + uuid.uuid4().hex[:12]
    with tempfile.TemporaryDirectory() as scratch:
        if base:
            command = ["bwrap", "--die-with-parent", "--unshare-pid", "--clearenv", "--ro-bind",
                       str(base/module), "/", "--proc","/proc", "--dev","/dev", "--bind",scratch,"/tmp",
                       "--setenv","PYTHONPATH","/opt/deps", "--setenv","PYTHONDONTWRITEBYTECODE","1",
                       "--chdir","/app"]
            start = command + ["/usr/local/bin/python","server.py"]
            stage = command + ["/usr/local/bin/python","stage.py"]
        else:
            start = ["docker","run","--rm","-i","--pull=never","--name",name,"--network","none",
                     "--read-only","--cap-drop","ALL","--security-opt","no-new-privileges:true",
                     "--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=1g,uid=10001,gid=10001,mode=0700",
                     "--memory","4g","--cpus","2","--pids-limit","256","artex-mcp-"+module+":2.0.0"]
            stage = ["docker","exec","-i",name,"python","/app/stage.py"]
        proc = subprocess.Popen(start, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            counter = 0
            def rpc(method, params=None, notify=False):
                nonlocal counter
                counter += 1
                body = {"jsonrpc":"2.0","method":method,"params":params or {}}
                if not notify:
                    body["id"] = counter
                if version == "2026-07-28":
                    body["params"]["_meta"] = {"io.modelcontextprotocol/protocolVersion":version,
                        "io.modelcontextprotocol/clientCapabilities":{},
                        "io.modelcontextprotocol/clientInfo":{"name":"offline-test","version":"1"}}
                proc.stdin.write(json.dumps(body).encode()+b"\n")
                proc.stdin.flush()
                if notify:
                    return
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout,selectors.EVENT_READ)
                    if not selector.select(120):
                        raise TimeoutError(method)
                line = proc.stdout.readline(1024*1024)
                assert line.endswith(b"\n"), line[:100]
                reply=json.loads(line)
                assert reply.get("id")==counter and "result" in reply, reply
                return reply["result"]
            if version == "2026-07-28":
                assert version in str(rpc("server/discover"))
            else:
                result = rpc("initialize",{"protocolVersion":version,"capabilities":{},"clientInfo":{"name":"test","version":"1"}})
                assert result["protocolVersion"] == version
                rpc("notifications/initialized",notify=True)
            tools=rpc("tools/list")["tools"]
            assert len(tools)==len(checks) and {t["name"] for t in tools}==set(checks)
            output=subprocess.run(stage,input=data,stdout=subprocess.PIPE,check=True,timeout=10)
            assert output.stdout.decode().strip()==key
            for tool,expected in checks.items():
                result=rpc("tools/call",{"name":tool,"arguments":{"artifact_id":key,"limit":1}})
                assert not result.get("isError"),result
                value=json.loads(result["content"][0]["text"])
                assert value["sha256"]==key and len(value["items"])==1
                if expected:
                    assert value["items"][0][expected[0]]==expected[1], value
            for bad in ["../bad","0"*64]:
                assert rpc("tools/call",{"name":tool,"arguments":{"artifact_id":bad}})["isError"]
            proc.stdin.close()
            assert proc.wait(timeout=10)==0
            print(module,version,"OK",flush=True)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
                if not base:
                    subprocess.run(["docker","rm","-f",name],timeout=10,check=False)


if __name__=="__main__":
    for module in FIXTURES:
        for version in ("2026-07-28","2025-06-18","2024-11-05"):
            test(module, version, Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
