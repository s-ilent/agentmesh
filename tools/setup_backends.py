"""Provision the original pinned upstream dependencies from a local archive."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from zipfile import ZipFile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from acquisition import read_pinned, read_locked_source
from acquire_sources import registry, unpack


def setup(archive, destination, *, native=False, uv_archive=None, extra_toolkits=(), specialist_only=False):
    archive = Path(archive).resolve(strict=True)
    destination = Path(destination).resolve()
    if destination.exists():
        raise FileExistsError(f"Use a fresh setup directory: {destination}")
    if specialist_only:
        if native or uv_archive or not extra_toolkits:
            raise ValueError("Specialist-only setup requires explicit toolkits and excludes core/native/UV setup")
        names = list(dict.fromkeys(extra_toolkits))
        unpack(archive, destination / "upstream", names)
        try:
            env = {"AGENTMESH_SRC": str(ROOT), "AGENTMESH_UPSTREAM_SRC": str(destination / "upstream")}
            report = {"schema": 1, "status": "provisioned_not_qualified", "specialist_only": True,
                      "environment": env, "additional_source_toolkits": names,
                      "verified_source_members": [registry()[n]["archive"] for n in names],
                      "native_requested": False, "uv_requested": False,
                      "host_python": sys.executable, "host_requirements_installed": False}
            (destination / "setup.json").write_text(json.dumps(report, indent=2) + "\n")
            (destination / "env.sh").write_text("".join(f"export {k}={shlex.quote(v)}\n" for k,v in env.items()))
            return report
        except BaseException:
            shutil.rmtree(destination)
            raise
    # Verify every required snapshot before running any extractor or compiler.
    from prepare_native import PINS
    construction = json.loads((ROOT / 'config/construction-lock.json').read_text())
    required = [('blender-asset-pipeline-6907ccf268e4.tar.gz',
                 'ae3e4c3c4758600d268950e2ca4d3e0e6cc1061ee762340add6502f9d95c1605')]
    required.extend((Path(row['archive']).name, row['sha256']) for row in construction.values())
    if native:
        required.extend((filename, digest) for filename, digest, _ in PINS.values())
    # UV Toolkit is independently useful without the optional UV-engine bundle.
    extra_toolkits = list(dict.fromkeys(['uv-toolkit', *extra_toolkits]))
    records = registry()
    required.extend((records[n]['archive'], records[n]['archive_sha256']) for n in extra_toolkits)
    with ZipFile(archive) as z:
        for filename, digest in required:
            read_locked_source(z, filename, digest)
    if uv_archive:
        uv_archive = Path(uv_archive).resolve(strict=True)
        with ZipFile(uv_archive) as z:
            for row in json.loads((ROOT / 'config/uv-backends-lock.json').read_text()):
                read_pinned(z, row['name'], row['actual_sha256'])
    destination.mkdir(parents=True)
    env = {'AGENTMESH_SRC': str(ROOT),
           'AGENTMESH_PIPELINE_SRC': str(destination / 'pipeline'),
           'AGENTMESH_CONSTRUCTION_SRC': str(destination / 'construction'),
           'AGENTMESH_UPSTREAM_SRC': str(destination / 'upstream')}
    try:
        def run(name, *args):
            subprocess.run([sys.executable, str(ROOT / 'tools' / name), *map(str, args)], check=True)
        run('prepare.py', archive, destination / 'pipeline')
        run('prepare_construction.py', archive, destination / 'construction')
        unpack(archive, destination / 'upstream', extra_toolkits)
        if native:
            from prepare_native import build
            env.update(build(archive, destination / 'native'))
        if uv_archive:
            run('prepare_uv_backends.py', uv_archive, destination / 'uv')
            env['AGENTMESH_XATLAS'] = str(destination / 'uv/xatlas_cli')
            autouv = next((destination / 'uv').glob('AutoUV-*'))
            env['PYTHONPATH'] = os.pathsep.join([str(destination / 'uv/wheel'), str(autouv)])
        report = {'schema': 1, 'status': 'provisioned_not_qualified', 'environment': env,
                  'verified_source_members': list(dict.fromkeys(name for name, _ in required)),
                  'additional_source_toolkits': extra_toolkits,
                  'native_requested': native, 'uv_requested': uv_archive is not None,
                  'host_python': sys.executable, 'host_requirements_installed': False}
        (destination / 'setup.json').write_text(json.dumps(report, indent=2) + '\n')
        lines = ['# Source this file in a shell; no global configuration changes.']
        for key, val in env.items():
            suffix = '${PYTHONPATH:+:$PYTHONPATH}' if key == 'PYTHONPATH' else ''
            lines.append(f'export {key}={shlex.quote(val)}{suffix}')
        (destination / 'env.sh').write_text('\n'.join(lines) + '\n')
        return report
    except BaseException:
        shutil.rmtree(destination)
        raise


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('destination', type=Path)
    p.add_argument('--native', action='store_true')
    p.add_argument('--uv-archive', type=Path)
    p.add_argument('--extra-toolkit', action='append', choices=list(registry()), default=[],
                   help='Unpack an additional verified source snapshot; not an execution qualification.')
    p.add_argument('--specialist-only', action='store_true', help='Provision only explicitly selected standalone upstream toolkits.')
    args = p.parse_args()
    print(json.dumps(setup(args.archive, args.destination, native=args.native, uv_archive=args.uv_archive,
                           extra_toolkits=args.extra_toolkit, specialist_only=args.specialist_only), indent=2))
