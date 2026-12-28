"""Add verified optional upstream source snapshots to an existing workspace.

This is source provisioning, not operation qualification. Existing files,
compiled backends and the launch environment are left untouched.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from agentmesh.workspace import environment
from acquire_sources import registry, unpack


def _replace_json(path, content):
    """Replace a metadata file atomically within its own directory."""
    fd, name = tempfile.mkstemp(prefix=".agentmesh-", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.chmod(tmp, path.stat().st_mode & 0o777)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _json_bytes(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()


def extend(archive, workspace, names):
    """Stage all requested snapshots before changing the existing workspace."""
    workspace = Path(workspace).resolve(strict=True)
    archive = Path(archive).resolve(strict=True)
    selected = list(dict.fromkeys(names))
    records = registry()
    if not selected or any(n not in records for n in selected):
        raise ValueError("Select known upstream toolkit names")
    # Only names that form a single safe directory component are accepted.
    if any(Path(n).name != n or n in (".", "..") for n in selected):
        raise ValueError("Invalid toolkit name")
    environment(workspace, inherited={})
    lock = workspace / ".extend-lock"
    lock.mkdir()  # refuse a second cooperating writer
    try:
        upstream = workspace / "upstream"
        setup_path = workspace / "setup.json"
        inventory_path = upstream / "sources.json"
        if any(p.is_symlink() for p in (upstream, setup_path, inventory_path)):
            raise ValueError("Refusing symlinked workspace inventory")
        before = {p: p.read_bytes() for p in (setup_path, inventory_path)}
        setup = json.loads(before[setup_path])
        inventory = json.loads(before[inventory_path])
        installed = setup.get("additional_source_toolkits")
        members = setup.get("verified_source_members")
        if (not isinstance(installed, list) or any(not isinstance(n, str) for n in installed)
            or len(installed) != len(set(installed)) or not isinstance(members, list)
            or not isinstance(inventory, list) or any(not isinstance(r, dict) for r in inventory)
            or [r.get("name") for r in inventory] != installed):
            raise ValueError("Inconsistent setup and upstream inventories; inspect workspace")
        for row in inventory:
            n = row["name"]
            current = records.get(n)
            if current is None or any(row.get(k) != current.get(k) for k in
                    ("archive", "archive_sha256", "archive_bytes", "resolved_commit")):
                raise ValueError(f"Existing source pin differs: {n}; provision a new workspace")
            target = upstream / n
            if (Path(n).name != n or n in (".", "..") or target.is_symlink()
                or not target.is_dir() or not any(target.iterdir()) or row["archive"] not in members):
                raise ValueError(f"Incomplete recorded source: {n}")
        new = [n for n in selected if n not in installed]
        for n in new:
            target = upstream / n
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"Unrecorded source exists; refusing to overlay: {target}")
        result = {"added": new, "already_provisioned": [n for n in selected if n in installed],
                  "status": "provisioned_not_qualified", "execution_qualified": False}
        if not new:
            return result
        # unpack verifies every requested member against the current registry
        # before extraction, and applies the existing safe tar filter.
        with tempfile.TemporaryDirectory(prefix=".extend-", dir=workspace) as stage:
            staging = Path(stage) / "sources"
            unpack(archive, staging, new)
            additions = json.loads((staging / "sources.json").read_text())
            setup["additional_source_toolkits"] = installed + new
            setup["verified_source_members"] = list(dict.fromkeys(members + [r["archive"] for r in additions]))
            moved, replaced = [], []
            try:
                for n in new:
                    dest = upstream / n
                    if dest.exists() or dest.is_symlink():
                        raise FileExistsError(dest)
                    (staging / n).rename(dest)
                    moved.append(dest)
                for path, value in ((inventory_path, inventory + additions), (setup_path, setup)):
                    _replace_json(path, _json_bytes(value))
                    replaced.append(path)
            except BaseException:
                for path in reversed(replaced):
                    _replace_json(path, before[path])
                for path in reversed(moved):
                    shutil.rmtree(path)
                raise
        return result
    finally:
        lock.rmdir()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("workspace", type=Path)
    p.add_argument("names", nargs="+", choices=list(registry()))
    a = p.parse_args()
    print(json.dumps(extend(a.archive, a.workspace, a.names), indent=2))
