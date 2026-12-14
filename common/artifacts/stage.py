"""Trusted runtime entry point. Copy one authorized artifact from stdin."""
import hashlib
import os
import sys
import tempfile
from pathlib import Path

DIRECTORY = Path("/tmp/artifacts")
MAX_BYTES = 64 * 1024 * 1024


def stage(stream):
    DIRECTORY.mkdir(mode=0o700, exist_ok=True)
    digest = hashlib.sha256()
    with tempfile.NamedTemporaryFile(dir=DIRECTORY) as dest:
        while chunk := stream.read(65536):
            if dest.tell() + len(chunk) > MAX_BYTES:
                raise ValueError("Artifact exceeds 64 MiB")
            digest.update(chunk)
            dest.write(chunk)
        dest.flush()
        os.fchmod(dest.fileno(), 0o400)
        key = digest.hexdigest()
        try:
            os.link(dest.name, DIRECTORY / key)
        except FileExistsError:
            pass
    return key


if __name__ == "__main__":
    print(stage(sys.stdin.buffer))
