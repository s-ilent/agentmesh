"""Provision the official Robust Weight Transfer release, with its native backend."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request
from zipfile import ZipFile
from io import BytesIO

COMMIT="682ca2f09466b95370e70197322666f768e13887"
NAME="robust-weight-transfer-v1.2.0.zip"
URL="https://github.com/sentfromspacevr/robust-weight-transfer/releases/download/v1.2.0/"+NAME
SHA="e11a037c54ffd0701fb2080c4cdacb4d25f8fce1f9a1df9f3fdb5ed1653fe4bc"
SIZE=3507930

def install(destination, archive):
    destination=Path(destination).resolve()
    if archive:
        data=Path(archive).resolve(strict=True).read_bytes()
    else:
        with urllib.request.urlopen(URL,timeout=60) as r:
            data=r.read(SIZE+1)
    if len(data)!=SIZE or hashlib.sha256(data).hexdigest()!=SHA:
        raise ValueError("Official release archive integrity mismatch")
    destination.mkdir(parents=True,exist_ok=False)
    try:
        with ZipFile(BytesIO(data)) as z:
            z.extractall(destination)
        modules=list(destination.rglob("weighttransfer.py"))
        assert len(modules)==1,modules
        package=modules[0].parent
        assert (package/"native_backend.py").is_file()
        assert any(package.glob("bin/*/rwt_native.*"))
        (destination/"receipt.json").write_text(json.dumps({
            "upstream_commit":COMMIT,"release":NAME,"archive_sha256":SHA,
            "package":str(package.relative_to(destination))},indent=2)+"\n")
        print(package)
    except BaseException:
        shutil.rmtree(destination)
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination")
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch",action="store_true")
    g.add_argument("--archive")
    a=p.parse_args()
    install(a.destination,a.archive)
if __name__=="__main__":main()
