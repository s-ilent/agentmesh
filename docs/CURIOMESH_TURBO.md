# Native CurioMesh and guarded topology refinement

Install the official matching native release into the existing pinned CurioMesh
addon. The installer verifies the entire release archive's SHA-256 and length,
checks the release Python wrapper against the provisioned source, extracts only
the appropriate native library and records its digest. The release tag points
to the same source commit as the existing lock; no upgrade or upstream code
replacement is involved.

```sh
python am.py --workspace workspace curiomesh-turbo --fetch
python am.py --workspace workspace exec /path/to/blender -b --factory-startup --python-exit-code 1 -P examples/curiomesh_refine.py -- model.obj refine-output --native
```

Alternatively supply `--archive` with the exact official release ZIP. For a
verified explicit Git checkout, supply `--source /path/to/CurioMesh` and set
the loader's source environment as in the workflow. Source archive recollection
remains blocked by the existing tar mismatch; use the exact Git route documented
in [the organic workflow](CURIOMESH_ORGANIC.md) or a verified existing archive.
The native installer does not silently accept a mismatched source snapshot.

The upstream loader may fall back to Python if a native library fails to load.
Check `turbo.available()` and `turbo.status()`; use `CURIOMESH_TURBO=0` to
force the Python path. The example verifies actual native calls. GPU is disabled
for the comparison; only Linux x86-64 was executed here.

## Guarded local refinement

Preview with `tools.preview` before applying `tools.run`. Set
`tools.scope` to SELECTION with result face IDs when whole-mesh relaxation
would compromise thin or irregular details. Honor refusals instead of setting
allow_worse. The example tries spatially coherent patches and preserves the
original donor and accepted all-quad result. Upstream history undo and redo
are checked against exact position and face-index hashes.

## Execution evidence

[Run 52491249154](https://github.com/s-ilent/agentmesh/actions/runs/52491249154)
compared the original Python and native Auto operations on Spot.

| Measure | Python | Native |
|---|---:|---:|
| Auto wall time | 10.82 s | 2.93 s |
| Output quads | 850 | 950 |
| Upstream view change | 5.85% | 5.77% |

Native calls included 35 reducers, 49 picture operations, 51 face trees,
two triangle-pairing calls, and a quad reducer. Native Auto was about 3.7
times faster in this single run, but output topology differed: this is not
an equal-output benchmark. Both results had closed, nondegenerate all-quad
topology.

Whole-mesh Source Relax and Square Up were rejected for introducing bad faces
in the earlier run. A selected 78-face patch accepted Source Relax at
strength 0.25, improving the upstream loop-quality metric from 23.6 to 24.3,
with no new bad faces and approximately +0.23 percentage points of preview
look change. Undo and redo exactly reproduced the pre/post geometry hashes.
The native refined result's sampled 95th-percentile surface distances were
1.39 and 1.38 mm at a 400 mm working scale. This is a geometry-only workflow,
not a rendered, baked or animation-qualified runtime receiver.

See [receipt](../reports/qualification-curiomesh-turbo.json).
