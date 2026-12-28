"""Provision the exact verified acquisition archive into an isolated local directory."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,hashlib,io,json,tarfile,zipfile,subprocess,sys
from pathlib import Path
from acquisition import read_pinned

def prepare(archive,dest):
    root=_ROOT;dest=Path(dest).resolve()
    if dest.exists() and any(dest.iterdir()):raise ValueError('Use empty destination')
    dest.mkdir(parents=True,exist_ok=True)
    records=json.loads((root/'config/uv-backends-lock.json').read_text())
    with zipfile.ZipFile(archive) as z:
        # The lock is authoritative, not the archive's own manifest. Check all
        # required members before creating partial outputs.
        missing = [r['name'] for r in records if not any(info.filename in
                   ('quarantine/'+r['name'], 'upstream-snapshots/'+r['name'], r['name'])
                   for info in z.infolist())]
        if missing:
            raise FileNotFoundError('UV backend bundle is incomplete; missing pinned members: '+', '.join(missing))
        if 'acquisition.json' in z.namelist() and json.loads(z.read('acquisition.json'))!=records:
            raise ValueError('Acquisition manifest differs from lock')
        for r in records:
            b=read_pinned(z,r['name'],r['actual_sha256'])
            if r.get('sha256') and r['sha256']!=r['actual_sha256']:raise ValueError('Published digest mismatch')
            if r.get('commit'):
                with tarfile.open(fileobj=io.BytesIO(b)) as t:
                    prefix=t.getnames()[0].split('/')[0]
                    if r['commit'] not in prefix:raise ValueError('Unexpected commit directory')
                    if r.get('license_blob'):
                        lic=t.extractfile(prefix+'/LICENSE').read()
                        if hashlib.sha1(b'blob '+str(len(lic)).encode()+b'\0'+lic).hexdigest()!=r['license_blob']:raise ValueError('License blob mismatch')
                    if r['name'].startswith(('xatlas-','AutoUV-')):t.extractall(dest,filter='data')
            if r['name'].endswith('.whl'):(dest/r['name']).write_bytes(b)
    src=next(dest.glob('xatlas-*/source/xatlas/xatlas.cpp'));autouv=next(dest.glob('AutoUV-*'))
    subprocess.run(['g++','-O2','-std=c++11','-pthread','-I'+str(src.parent),str(root/'native/uv_xatlas.cpp'),str(src),'-o',str(dest/'xatlas_cli')],check=True)
    subprocess.run([sys.executable,'-m','pip','install','--no-index','--no-deps','--target',str(dest/'wheel'),str(next(dest.glob('*.whl')))],check=True)
    print(json.dumps({'xatlas':str(dest/'xatlas_cli'),'PYTHONPATH':str(dest/'wheel')+':'+str(autouv),'verified_artifacts':len(records)},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive');p.add_argument('dest');a=p.parse_args();prepare(a.archive,a.dest)
