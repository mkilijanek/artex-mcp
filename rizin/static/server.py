import asyncio
import json
import tempfile
from runtime import serve

OPTIONS = {"binary_info": ("-I", "info"), "sections": ("-S", "sections"),
           "imports": ("-i", "imports"), "libraries": ("-l", "libs")}


async def analyze(operation, data):
    option, field = OPTIONS[operation]
    with tempfile.TemporaryFile(dir="/tmp") as sample:
        sample.write(data)
        sample.seek(0)
        fd = sample.fileno()
        process = await asyncio.create_subprocess_exec(
            "/usr/local/bin/rz-bin", "-j", option, f"/proc/self/fd/{fd}",
            pass_fds=(fd,), env={"RZ_NOPLUGINS": "1", "HOME": "/nonexistent", "LC_ALL": "C"},
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, cwd="/tmp")
        output = bytearray()
        try:
            async with asyncio.timeout(15):
                while block := await process.stdout.read(65536):
                    output.extend(block)
                    if len(output) > 2 * 1024**2:
                        raise ValueError("Output limit")
                if await process.wait():
                    raise ValueError("Parser failed")
        finally:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                await process.communicate()
    value = json.loads(output)[field]
    if field == "info" and isinstance(value, dict) and value:
        return [value]
    if not isinstance(value, list):
        raise ValueError("Unexpected result")
    return value


serve("rizin", {"binary_info": "Identify the format and architecture of a staged binary.",
                "sections": "Read section headers.", "imports": "Read imported symbols.",
                "libraries": "Read linked libraries."}, analyze, binary=True)
