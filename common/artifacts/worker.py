"""One fixed engine per image, one disposable workspace per request."""
import asyncio
import json
import os
from pathlib import Path
import signal
import tempfile


async def run(data, argv, seconds):
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        path = Path(tmp)
        (path/'input').write_bytes(data)
        env = dict(PATH='/opt/jdk/bin:/usr/local/bin:/usr/bin:/bin', HOME=tmp,
                   LANG='C.UTF-8', PYTHONPATH='/opt/deps', PYTHONDONTWRITEBYTECODE='1',
                   JAVA_HOME='/opt/jdk', JAVA_TOOL_OPTIONS='-Duser.home='+tmp,
                   GHIDRA_HEADLESS_MAXMEM='1536M', TMPDIR=tmp)
        proc = await asyncio.create_subprocess_exec(
            *[x.replace("{workspace}", tmp) for x in argv], cwd=tmp, env=env, start_new_session=True,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL)
        try:
            async with asyncio.timeout(seconds):
                if await proc.wait():
                    raise ValueError('Engine failed')
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await proc.wait()
        with (path/'result.json').open('rb') as f:
            raw = f.read(1024**2 + 1)
        if len(raw) > 1024**2:
            raise ValueError('Result too large')
        return json.loads(raw)
