"""List, verify or unpack the exact acquired upstream source snapshots."""
import argparse
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
from zipfile import ZipFile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from acquisition import read_pinned


def registry():
    rows = json.loads((ROOT / 'config/upstream-lock.json').read_text())
    return {r['name']: r for r in rows}


def verify(archive, names=()):
    records = registry()
    selected = list(names) or list(records)
    with ZipFile(archive) as z:
        for name in selected:
            r = records[name]
            raw = read_pinned(z, r['archive'], r['archive_sha256'])
            if len(raw) != r['archive_bytes']:
                raise ValueError(f'Size mismatch: {name}')
    return selected


def unpack(archive, destination, names):
    names = verify(archive, names)
    destination = Path(destination).resolve()
    if destination.exists():
        raise FileExistsError(destination)
    records = registry()
    destination.mkdir(parents=True)
    try:
        with ZipFile(archive) as z:
            for name in names:
                r = records[name]
                raw = read_pinned(z, r['archive'], r['archive_sha256'])
                target = destination / name
                target.mkdir()
                with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as t:
                    t.extractall(target, filter='data')
        (destination / 'sources.json').write_text(json.dumps([records[n] for n in names], indent=2) + '\n')
    except BaseException:
        shutil.rmtree(destination)
        raise
    return names


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='mode', required=True)
    sub.add_parser('list')
    v = sub.add_parser('verify'); v.add_argument('archive', type=Path); v.add_argument('names', nargs='*', choices=None)
    u = sub.add_parser('unpack'); u.add_argument('archive', type=Path); u.add_argument('destination', type=Path); u.add_argument('names', nargs='+')
    c = sub.add_parser('collect', help='Assemble verified pinned snapshots into a setup ZIP')
    c.add_argument('output', type=Path)
    c.add_argument('names', nargs='*')
    c.add_argument('--profile', choices=('core', 'native', 'all', 'selected'), default='core')
    c.add_argument('--cache', type=Path)
    c.add_argument('--local-git', action='append', default=[], metavar='NAME=PATH')
    c.add_argument('--fetch', action='store_true', help='Allow Git fetch of missing pinned commits')
    c.add_argument('--timeout', type=float, default=180)
    a = p.parse_args()
    if a.mode == 'list':
        print(json.dumps(list(registry().values()), indent=2))
    elif a.mode == 'verify':
        print(json.dumps({'verified_source_members': verify(a.archive, a.names), 'execution_qualified': False}, indent=2))
    elif a.mode == 'collect':
        from collect_sources import collect, parse_local
        print(json.dumps(collect(a.output, profile=a.profile, names=a.names, cache=a.cache,
                                 local=parse_local(a.local_git), fetch=a.fetch, timeout=a.timeout), indent=2))
    else:
        print(json.dumps({'unpacked_sources': unpack(a.archive, a.destination, a.names), 'execution_qualified': False}, indent=2))
