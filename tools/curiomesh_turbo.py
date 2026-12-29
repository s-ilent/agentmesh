"""Install the official native binary corresponding to the locked CurioMesh source."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import sys
import urllib.request
from zipfile import ZipFile
from io import BytesIO

COMMIT="8b18fd05501ccee09a264985a543e3752f08b566"
ASSET="curiomesh-1.0.1-blender-3.6-plus-addon.zip"
URL="https://github.com/CurioCrafter/CurioMesh/releases/download/v1.0.1/"+ASSET
SHA256="63fa7af6bd61b2e9115f9362b9fed599f94d5df87a7b66fac61e51080944227a"
SIZE=12799409

def install(source,archive):
    # Source must already be provisioned. The loader selects the native file
    # under the original addon's own directory; never install into global bpy.
    source=Path(source).resolve(strict=True)
    if not (source/"turbo.py").is_file():
        raise ValueError("Supply the existing pinned CurioMesh source directory")
    machine=platform.machine().lower()
    machine={"amd64":"x86_64","aarch64":"arm64"}.get(machine,machine)
    if sys.platform=="win32":
        tag={"x86_64":"win_amd64","arm64":"win_arm64"}.get(machine)
    elif sys.platform=="darwin":
        tag="macos_"+machine
    elif sys.platform=="linux":
        tag="linux_"+("aarch64" if machine=="arm64" else machine)
    else:
        raise ValueError("Unsupported platform")
    if archive:
        data=Path(archive).read_bytes()
    else:
        with urllib.request.urlopen(URL,timeout=60) as r:
            data=r.read(SIZE+1)
    if len(data)!=SIZE or hashlib.sha256(data).hexdigest()!=SHA256:
        raise ValueError("Official release archive digest/length mismatch")
    with ZipFile(BytesIO(data)) as z:
        members=[]
        for name in z.namelist():
            p=PurePosixPath(name)
            if len(p.parts)>=4 and p.parts[-3:-1]==("_native",tag) and p.name.startswith("_curiomesh_turbo") and p.suffix in (".so",".pyd"):
                members.append(name)
        if len(members)!=1:
            raise ValueError(f"Expected one official binary for {tag}: {members}")
        entry=PurePosixPath(members[0])
        # Check the matching Python wrapper from the release against the
        # caller's pinned source. This is a compatibility check, not a full
        # independent verification of the already provisioned source tree.
        wrapper=str(entry.parents[2]/"turbo.py")
        if z.read(wrapper)!=(source/"turbo.py").read_bytes():
            raise ValueError("Official native binary and source wrapper differ")
        binary=z.read(members[0])
        dst=source/"_native"/tag
        dst.mkdir(parents=True,exist_ok=True)
        target=dst/entry.name
        with target.open("xb") as f:f.write(binary)
        receipt={"source_commit":COMMIT,"release_archive":ASSET,"archive_sha256":SHA256,"platform":tag,
                 "binary":str(target.relative_to(source)),"binary_sha256":hashlib.sha256(binary).hexdigest(),
                 "binary_bytes":len(binary)}
        (dst/"agentmesh-native.json").write_text(json.dumps(receipt,indent=2)+"\n")
        print(json.dumps(receipt,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,default=None)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch",action="store_true")
    g.add_argument("--archive",type=Path)
    a=p.parse_args()
    source=a.source
    if source is None:
        source=Path(os.environ["AGENTMESH_UPSTREAM_SRC"])/"CurioMesh/CurioMesh"
    install(source,a.archive)
if __name__=="__main__":main()
