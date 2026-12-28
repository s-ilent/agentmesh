"""Compare finished GLB exports with explicit preservation exceptions."""
import argparse
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.runtime_compare import compare_runtime


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--allow-image", action="append", default=[], metavar="NAME=RGB",
                   help="Permit edits to only these channels of an exact embedded image name")
    p.add_argument("--allow-ao", action="store_true",
                   help="Permit ORM red edits and valid shared AO binding")
    p.add_argument("--report", type=Path, help="Write a new JSON receipt (never replace)")
    a = p.parse_args()
    allowed = {}
    for entry in a.allow_image:
        name, sep, channels = entry.rpartition("=")
        if not sep or not name or not channels or name in allowed:
            p.error("Use unique --allow-image NAME=CHANNELS")
        allowed[name] = channels
    try:
        report = compare_runtime(a.before, a.after, allow_images=allowed, allow_ao=a.allow_ao)
    except (OSError, ValueError, KeyError, IndexError, TypeError, struct.error) as exc:
        report = {"schema": 1, "passed": False, "error": str(exc),
                  "before": str(a.before), "after": str(a.after)}
    payload = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if a.report:
        with a.report.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    print(payload, end="")
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
