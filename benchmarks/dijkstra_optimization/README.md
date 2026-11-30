# Dijkstra optimization experiment

## Contract recorded before optimization

Baseline: official SciPy commit `9b093b82af8ffbc0ef8256af5ef57482c46e8926`.

The primary benchmark is the entire pre-existing
`benchmarks/benchmarks/sparse_csgraph_dijkstra.py` module: the 12 `Dijkstra`
cases and all 12 `DijkstraDensity` cases, including the extra-slow size 1000
cases. Do not delete slowdowns, redefine the baseline, or count graph
construction as computation. Report per-case median wall time, all samples,
and the geometric mean of speedups. The requested 10x target is checked both
per case and in aggregate. Separate new large sparse workloads from this
primary benchmark. A 100x result on a specialized workload does not establish
a general 100x improvement.

All comparisons use the same machine, compiler options, Cython version,
input objects, public entry points, and output options. Build unmodified
baseline and candidate Cython modules separately, without changing the
installed SciPy. Include validation, CSR conversion, and result allocation in
timed calls. Warm up, alternate baseline/candidate order, and collect repeated
samples. Compare distances before timing; validate predecessor paths rather
than expecting identical choices among tied paths.

## Scope and validation

Preserve the public API and nonnegative shortest-path semantics, source and
predecessor conventions, output shapes, sparse explicit zeros, duplicate
edges, read-only/strided inputs, finite distance limits, and multi-source
behavior. Test Johnson and Yen when touching their shared weighted kernel.
Use existing tests, independent small-graph reference algorithms, and
adversarial regressions. State the limits of any partial build or platform
coverage. Do not claim upstream acceptance or speed targets not measured.

Working branch: `perf/dijkstra-20261130` in `ZelinZhu-Richard/scipy`.
Implementation, regression tests, and ASV benchmarks are intended for an
upstream patch. This directory retains the reproducible experiment and
progress evidence separately from that patch. The work uses AI assistance;
any future upstream PR must include SciPy's required AI declaration.

## Reproduction

From this checkout, using Python with SciPy, NumPy, Cython >= 3.2,
setuptools, pytest, and a C++17 compiler installed:

```sh
python benchmarks/dijkstra_optimization/build.py --build-dir /tmp/dijkstra-build
OPENBLAS_NUM_THREADS=1 python benchmarks/dijkstra_optimization/check.py \
    --build-dir /tmp/dijkstra-build
OPENBLAS_NUM_THREADS=1 python benchmarks/dijkstra_optimization/fuzz.py \
    --build-dir /tmp/dijkstra-build --output /tmp/dijkstra-fuzz.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    python benchmarks/dijkstra_optimization/measure.py \
    --build-dir /tmp/dijkstra-build --suite all --output /tmp/dijkstra-results.json
```

On Linux, add `--cpu N` to the measurement command to pin it to an available
CPU. The driver retains seven paired samples with calibrated batch sizes,
checks distances outside timing, and rejects stale binaries, changed source,
or mismatched baseline/candidate build settings. Large stress cases require
about 1 GB of available memory and can take several minutes. They are gated
by `SCIPY_XSLOW=1` in regular ASV use; the paired driver enables that gate.

For normal full-checkout validation with SciPy's build dependencies installed:

```sh
spin test -s sparse.csgraph
SCIPY_XSLOW=1 spin bench -t sparse_csgraph_dijkstra --compare main
```

The focused extension build uses installed SciPy support modules and bypasses
the root pytest plugins. It verifies the modified compiled module and the
checkout's shortest-path tests, including Johnson and Yen. It does not claim
to replace a complete SciPy build or platform CI.

## Recorded stages

1. **FIFO traversal and exact unit-weight detection.** Original 24-case
   primary geometric mean: 1.218x; maximum: 12.974x. Additional 39 cases:
   maximum 51.810x. All 157 then-collected shortest-path tests passed.
   Raw paired results: `results/step1-bfs.json`.
2. **Weighted duplicate-source suppression and bounded-query dispatch.**
   All 187 then-collected shortest-path tests and 4,000 differential cases
   passed. Automatic unit detection now runs only for unlimited queries;
   explicit `unweighted=True` always uses FIFO. The targeted 16-case run
   has no measured slowdown larger than 2.1%. A 100,000-vertex unit star
   with 10,000 repeated source pairs improved 1701.7x; the weighted version
   improved 70.2x. A separate 20,000-vertex high-degree unit graph with 64
   distinct sources improved 40.1x. These are specialized results, not the
   primary benchmark. See `results/step2-targeted.json`,
   `results/step2-fuzz.json`, and `results/step2-tests.txt`.

The primary 10x requirement remains unmet at this stage.
