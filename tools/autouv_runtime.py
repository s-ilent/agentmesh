"""Provision the acquired original AutoUV package in a dedicated environment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import venv

ROOT=Path(__file__).resolve().parents[1]
PIN=next(r for r in json.loads((ROOT/"config/uv-backends-lock.json").read_text()) if r.get("repo")=="visualbruno/AutoUV")

def install(dst,archive,wheelhouse):
    dst=Path(dst).resolve()
    dst.mkdir(parents=True,exist_ok=False)
    try:
        target=dst/PIN["name"]
        if archive:
            shutil.copyfile(Path(archive).resolve(strict=True),target)
        else:
            with urllib.request.urlopen(PIN["url"],timeout=60) as response:
                target.write_bytes(response.read(PIN["bytes"]+1))
        data=target.read_bytes()
        if len(data)!=PIN["bytes"] or hashlib.sha256(data).hexdigest()!=PIN["actual_sha256"]:
            raise ValueError("AutoUV archive digest mismatch")
        with tarfile.open(target) as t:
            prefix=t.getnames()[0].split("/")[0]
            if PIN["commit"] not in prefix:
                raise ValueError("Unexpected source directory")
            lic=t.extractfile(prefix+"/LICENSE").read()
            if hashlib.sha1(b"blob "+str(len(lic)).encode()+b"\0"+lic).hexdigest()!=PIN["license_blob"]:
                raise ValueError("Unexpected license")
            t.extractall(dst,filter="data")
        venv.EnvBuilder(with_pip=True).create(dst/"venv")
        py=dst/"venv/bin/python"
        flags=["--no-index","--find-links",str(Path(wheelhouse).resolve(strict=True))] if wheelhouse else []
        subprocess.run([str(py),"-m","pip","install",*flags,str(dst/prefix),"shapely>=2.1"],check=True)
        subprocess.run([str(py),"-m","pip","check"],check=True)
        (dst/"receipt.json").write_text(json.dumps({"commit":PIN["commit"],"archive_sha256":PIN["actual_sha256"],
             "packages":subprocess.check_output([str(py),"-m","pip","freeze"],text=True).splitlines()},indent=2)+"\n")
    except BaseException:
        shutil.rmtree(dst)
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="mode",required=True)
    i=sub.add_parser("install")
    i.add_argument("destination")
    g=i.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch",action="store_true")
    g.add_argument("--archive")
    i.add_argument("--wheelhouse")
    e=sub.add_parser("exec")
    e.add_argument("destination")
    e.add_argument("args",nargs=argparse.REMAINDER)
    a=p.parse_args()
    if a.mode=="install":
        install(a.destination,a.archive,a.wheelhouse)
    else:
        dst=Path(a.destination).resolve(strict=True)
        receipt=json.loads((dst/"receipt.json").read_text())
        if receipt["commit"]!=PIN["commit"] or not a.args:
            p.error("Use the installed pinned runtime and provide a script")
        env=os.environ.copy()
        for k in ("PYTHONPATH","PYTHONHOME","VIRTUAL_ENV"):env.pop(k,None)
        raise SystemExit(subprocess.run([str(dst/"venv/bin/python"),*a.args],env=env).returncode)
if __name__=="__main__":main()
