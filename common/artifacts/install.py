"""Build only. Install checksummed binary assets into an empty overlay."""
import hashlib
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import urllib.request
import zipfile


def fetch(url, digest):
    dest = Path('/tmp', url.split('/')[-1])
    with urllib.request.urlopen(url, timeout=180) as src, dest.open('wb') as f:
        shutil.copyfileobj(src, f)
    with dest.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != digest:
            raise ValueError(url)
    return dest


root = Path('/overlay')
(root/'opt').mkdir(parents=True)
for line in Path('debian.lock').read_text().splitlines():
    digest, filename = line.split()
    deb = fetch('https://deb.debian.org/debian/'+filename, digest)
    subprocess.run(['dpkg-deb', '-x', deb, root], check=True)
if (root/'lib').exists():
    shutil.copytree(root/'lib', root/'usr/lib', symlinks=True, dirs_exist_ok=True)
    shutil.rmtree(root/'lib')
for line in Path('assets.lock').read_text().splitlines():
    digest, url = line.split()
    archive = fetch(url, digest)
    if archive.suffix == '.zip':
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                p = Path(z.extract(info, root/'opt'))
                if info.external_attr >> 16 & stat.S_IXUSR:
                    p.chmod(0o755)
        for folder in (root/'opt').glob('ghidra_*_PUBLIC'):
            folder.rename(root/'opt/ghidra')
    else:
        with tarfile.open(archive) as tar:
            tar.extractall(root/'opt', filter='data')
        next((root/'opt').glob('jdk-*')).rename(root/'opt/jdk')
