"""Install the exact acquired uvunwrap wheel independently of the legacy UV bundle."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PIN = next(r for r in json.loads((ROOT/"config/uv-backends-lock.json").read_text())
           if r["name"].startswith("uvunwrap-") and r["name"].endswith(".whl"))

def install(destination, wheel):
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    try:
        target = destination/PIN["name"]
        if wheel:
            shutil.copyfile(Path(wheel).resolve(strict=True),target)
        else:
            with urllib.request.urlopen(PIN["url"], timeout=60) as response:
                data = response.read(PIN["bytes"]+1)
            target.write_bytes(data)
        data = target.read_bytes()
        if len(data)!=PIN["bytes"] or hashlib.sha256(data).hexdigest()!=PIN["actual_sha256"]:
            raise ValueError("Pinned uvunwrap wheel digest/length mismatch")
        subprocess.run([sys.executable,"-m","pip","install","--no-index","--no-deps",
                        "--target",str(destination/"wheel"),str(target)],check=True)
        (destination/"receipt.json").write_text(json.dumps({"wheel":PIN["name"],
            "sha256":PIN["actual_sha256"],"bytes":PIN["bytes"]},indent=2)+"\n")
        print(destination/"wheel")
    except BaseException:
        shutil.rmtree(destination)
        raise

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination")
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch",action="store_true")
    g.add_argument("--wheel",help="Existing exact locked wheel")
    a=p.parse_args()
    install(a.destination,a.wheel)
if __name__=="__main__":
    main()
