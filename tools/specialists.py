"""Provision optional specialist toolkits from pinned, verified source archives."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPECIALISTS = ROOT / 'specialists'
RECORDS = json.loads((SPECIALISTS / 'sources.json').read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def members(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = {}
        roots = set()
        for info in z.infolist():
            path = PurePosixPath(info.filename)
            if path.is_absolute() or '..' in path.parts or '\\' in info.filename:
                raise ValueError(f'Unsafe archive path: {info.filename}')
            roots.add(path.parts[0])
            if info.is_dir():
                continue
            if len(path.parts) < 2 or (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Archive contains unexpected file or symlink')
            rel = '/'.join(path.parts[1:])
            if rel in files:
                raise ValueError('Duplicate archive member')
            files[rel] = z.read(info)
        if len(roots) != 1 or not files:
            raise ValueError('Expected one upstream archive root')
        return files


def verified_archive(record, archives, fetch):
    name = record['filename']
    path = archives / name if archives is not None else None
    if path is not None and path.is_file():
        data = path.read_bytes()
    elif fetch and record.get('url'):
        with urllib.request.urlopen(record['url'], timeout=120) as response:
            data = response.read()
    else:
        raise FileNotFoundError(f'Missing {name}; supply the pinned archive or use --fetch')
    if 'tree' not in record:
        if sha(data) != record['sha256']:
            raise ValueError(f'Archive hash mismatch: {name}')
        return data
    files = members(data)
    digest = sha(json.dumps([[k, sha(v)] for k, v in sorted(files.items())], separators=(',', ':')).encode())
    if digest not in (record['tree'], record.get('online_tree')):
        raise ValueError(f'Upstream file content mismatch: {name}')
    # Upstream commit downloads use a different top-level directory than branch ZIPs.
    # Normalize only the wrapper; preserve every file byte and original notice.
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel, content in sorted(files.items()):
            z.writestr(record['root'] + '/' + rel, content)
    return out.getvalue()


def provision(group, dest, archives, fetch):
    if dest.exists():
        raise FileExistsError(f'Refusing to overwrite {dest}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='agentmesh-specialists-', dir=dest.parent) as staging:
        temp = Path(staging)
        packages = temp / 'archives'
        packages.mkdir()
        selected = [r for r in RECORDS if r['group'] == group]
        for r in selected:
            (packages / r['filename']).write_bytes(verified_archive(r, archives, fetch))
        output = temp / 'output'
        if group == 'plants':
            subprocess.run([sys.executable, str(SPECIALISTS / 'plantlab/setup.py'), str(packages), '--dest', str(output)], check=True)
            env = dict(os.environ, PLANT_ENGINES=str(output))
            subprocess.run([sys.executable, str(SPECIALISTS / 'plantlab/vine.py'), 'install', str(packages)], env=env, check=True)
        else:
            output.mkdir()
            for r in selected:
                with zipfile.ZipFile(packages / r['filename']) as z:
                    z.extractall(output)
        (output / 'agentmesh-sources.json').write_text(json.dumps(selected, indent=2) + '\n')
        output.rename(dest)
    print(f'Provisioned {group}: {dest}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list', help='List optional source and runtime dependencies')
    setup = sub.add_parser('setup', help='Install pinned upstream source into a new directory')
    setup.add_argument('group', choices=('plants', 'fitting', 'bim'))
    setup.add_argument('destination', type=Path)
    setup.add_argument('--archives', type=Path)
    setup.add_argument('--fetch', action='store_true', help='Fetch missing public pinned sources')
    args = parser.parse_args()
    if args.command == 'list':
        print(json.dumps(RECORDS, indent=2))
    else:
        provision(args.group, args.destination.resolve(), args.archives.resolve() if args.archives else None, args.fetch)


if __name__ == '__main__':
    main()
