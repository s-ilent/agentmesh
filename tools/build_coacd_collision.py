"""Generate approximate convex collision candidates with bundled CoACD."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.coacd_cli import decompose


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mesh", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--threshold", type=float, default=.05)
    p.add_argument("--max-hulls", type=int, default=32)
    p.add_argument("--max-vertices", type=int, default=256)
    p.add_argument("--iterations", type=int, default=60)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--timeout", type=int, default=120)
    a = p.parse_args()
    s = json.loads(a.mesh.read_text())
    if s.get("schema") != 1 or s.get("units") != "m":
        raise ValueError("Expected metre triangle mesh schema")
    result = decompose(s["vertices"], s["faces"], a.out,
                       threshold=a.threshold, max_hulls=a.max_hulls,
                       max_vertices=a.max_vertices, iterations=a.iterations,
                       seed=a.seed, threads=a.threads, timeout=a.timeout)
    pieces = result.pop("pieces")
    result["pieces"] = []
    for i, piece in enumerate(pieces):
        name = f"hull-{i:03d}.json"
        (a.out / name).write_text(json.dumps(piece, separators=(",", ":"), allow_nan=False))
        result["pieces"].append({"file": name, "volume_m3": piece["volume_m3"],
                                 "triangle_count": piece["triangle_count"]})
    (a.out / "collision-report.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
