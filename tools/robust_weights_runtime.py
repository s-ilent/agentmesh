"""Compatibility launcher for the Fitting Lab runtime installer."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from specialists.fitting.weights.robust_weights_runtime import install, main

if __name__ == "__main__":
    main()
