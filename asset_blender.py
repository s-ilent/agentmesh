"""Compatibility entry point for existing Blender production generators.

The implementation lives in tools/asset_blender.py. Preserve native Blender
arguments, including everything following --, and propagate failures.
"""
import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / "tools" / "asset_blender.py"),
                   run_name="__main__")
