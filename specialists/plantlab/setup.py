#!/usr/bin/env python3
"""Install local source archives and exact npm dependencies without network access."""
import argparse, pathlib, zipfile, tarfile, shutil, hashlib, json
ap=argparse.ArgumentParser();ap.add_argument("archives",type=pathlib.Path);ap.add_argument("--dest",type=pathlib.Path,default=pathlib.Path(__file__).parent/"engines")
a=ap.parse_args();a.dest.mkdir(parents=True,exist_ok=True)
manifest={}
for name,deps in {"ProcThreeTree-main":{"three":"0.187.0"},"SeedThree-main":{"three":"0.184.0","lil-gui":"0.21.0"},"ez-tree-main":{"three":"0.167.1"}}.items():
    zpath=a.archives/(name+".zip"); target=a.dest/name
    if target.exists(): raise SystemExit(f"Refusing to overwrite {target}")
    with zipfile.ZipFile(zpath) as z: z.extractall(a.dest)
    for dep,ver in deps.items():
        tgz=a.archives/f"{dep}-{ver}.tgz"; dst=target/"node_modules"/dep; dst.mkdir(parents=True)
        with tarfile.open(tgz) as tf:
            for m in tf.getmembers():
                if not m.isfile(): continue
                rel=pathlib.PurePosixPath(m.name).relative_to("package")
                if ".." in rel.parts: raise ValueError(m.name)
                dest=dst.joinpath(*rel.parts);dest.parent.mkdir(parents=True,exist_ok=True)
                with tf.extractfile(m) as src,dest.open("wb") as out: shutil.copyfileobj(src,out)
    manifest[name]={"source_sha256":hashlib.sha256(zpath.read_bytes()).hexdigest(),"dependencies":deps}
(a.dest/"manifest.json").write_text(json.dumps(manifest,indent=2))
