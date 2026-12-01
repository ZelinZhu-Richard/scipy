# Dijkstra optimization experiment

## Current status

**The complete stage-9 run improves all 24 original primary cases, with an
8.337x geometric mean, a 1.230x minimum, and a 1,473.800x maximum.** Seven of
24 cases reach 10x and four reach 100x. The requested 10x primary target is
unmet both as an aggregate and as a requirement on every case.
([Results](results/release-all.json))

All 76 cases are complete: 24 original primary cases and 52 separately
reported additional cases. Suitable additional workloads exceed 100x,
including the 100,000-vertex repeated-source star with unit weights
(1,774.274x) or varying positive weights (147.773x). Three additional cases
regress: the wide-key single-source and 16-source workloads take 80.18% and
11.28% longer, and the 100,000-vertex cycle control takes 71.20% longer. The
additional-suite geometric mean is 5.007x. These results do not establish a
uniform improvement across arbitrary weighted graphs.

**A robustness correction is validated; its complete-suite measurement is
pending.** Earlier binary fallback and direct binary-heap reuse pass 1,615
csgraph tests, 58 optional skips, and 6,000 differential cases. Fresh focused
controls bring the wide-key single-source case to 1.008x upstream, but the
16-source wide-key and cycle cases remain at 0.929x and 0.841x. These are
separate measurements, not revisions to the stage-9 primary aggregate.
The preserved `release-*` files will not be overwritten. See the
[robustness argument and controls](experiments/robust.md) and
[fresh validation manifest](results/robust-validation.json).

The stage-9 source is frozen in commit
`28e62b4234f114942c28ecd2dd90c52b9309b6d3`. The measured candidate's source,
header, and binary hashes match the validation and differential manifests:
**1,614 passing tests, 58 optional-dependency skips, and 6,000 differential
cases**, including 1,200 zero-component and 800 forest cases. These are focused
source builds with the support-environment limitations described below.
([Validation](results/release-validation.json),
[differential checks](results/release-fuzz.json))

Read [REPORT.md](REPORT.md) for all 24 primary results, the mathematical
arguments, exact provenance, regressions, and validation limitations. Earlier
`final-*` files are historical stage-5 evidence, including their documented
timing/validation hash distinction. No upstream PR description or submission
is included.

## Contract fixed before optimization

Baseline: official SciPy commit
`9b093b82af8ffbc0ef8256af5ef57482c46e8926`.

The primary benchmark is the complete original
`benchmarks/benchmarks/sparse_csgraph_dijkstra.py` module: all 12 `Dijkstra`
cases and all 12 `DijkstraDensity` cases, including the extra-slow size-1,000
cases. Both original class ASTs remain identical to the baseline.
([Integrity record](results/primary-benchmark-integrity.txt))

The result contract is unchanged: preserve the public API, nonnegative
shortest-path behavior, source/predecessor conventions and shapes, explicit
sparse zeros, duplicate edges, read-only/strided inputs, finite limits, and
multi-source behavior. Johnson and Yen are tested when their shared machinery
changes. Tied predecessor choices may differ when both are valid.

Keep every primary case, including slowdowns. Report per-case median wall
times, raw samples, and the geometric mean of all 24 speedup ratios. Assess
the 10x target both per case and in aggregate. Report new workloads separately;
their inclusion does not redefine the primary benchmark. The added suite grew
from 39 to 46 cases by stage 5, then to 48 with the discovered wide-key
adversary's single- and multiple-source cases. Four forest/control cases now
bring the additional suite to 52. Earlier stage totals remain unchanged.

Both implementations use the same machine, build settings, Cython version,
input objects, public entry points, and return options. Timed calls include
validation, conversion, transpose preparation, output allocation, computation,
and output disposal. Graph construction is excluded. The paired driver warms
up, calibrates batches, alternates call order, and verifies distances outside
timing.

Working branch: `perf/dijkstra-20261130` in `ZelinZhu-Richard/scipy`.
The implementation, private queue header, regression tests, and ASV additions
form the prospective upstream patch. This directory contains the separate
experiment, reproduction scripts, and evidence history.

## Reproduce the current checkout

The recorded environment used Python 3.12.14, NumPy 2.3.5, support SciPy 1.17.0,
Cython 3.3.2, and GNU g++ 14.2.0. The scripts additionally need setuptools,
pytest, and ASV's Python support package; plotting needs Matplotlib.
A C++17 compiler is required. Review `build.json` when comparing a different
environment rather than assuming the recorded timings transfer.

From the repository root:

```sh
python benchmarks/dijkstra_optimization/build.py \
    --build-dir /tmp/dijkstra-build --only both

python benchmarks/dijkstra_optimization/build_support.py \
    --build-dir /tmp/dijkstra-support

OPENBLAS_NUM_THREADS=1 python benchmarks/dijkstra_optimization/check.py \
    --build-dir /tmp/dijkstra-build \
    --support-dir /tmp/dijkstra-support --all-csgraph

OPENBLAS_NUM_THREADS=1 python benchmarks/dijkstra_optimization/fuzz.py \
    --build-dir /tmp/dijkstra-build \
    --output benchmarks/dijkstra_optimization/results/reproduction-fuzz.json \
    --seed 20261130 --iterations 500 --zero-iterations 300 \
    --forest-iterations 200

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    python benchmarks/dijkstra_optimization/measure.py \
    --build-dir /tmp/dijkstra-build --suite all \
    --output benchmarks/dijkstra_optimization/results/reproduction-all.json

python benchmarks/dijkstra_optimization/plot_results.py \
    --input benchmarks/dijkstra_optimization/results/reproduction-all.json \
    --output benchmarks/dijkstra_optimization/results/reproduction-primary.png \
    --svg benchmarks/dijkstra_optimization/results/reproduction-primary.svg
```

On Linux, add `--cpu N` to the measurement command to pin it to an available
CPU. Avoid concurrent builds or other timing workloads on that CPU. The driver
retains at least seven samples per implementation, with a 0.05-second batch
target and independently calibrated batch sizes. It rejects stale binaries,
changed candidate source, incomplete provenance, and mismatched build settings
before timing, then records completion separately from incremental checkpoints.

The benchmark driver supports `--suite primary`, `--suite sparse`,
`--case-regex`, and `--list`. The primary suite always contains 24 cases. The
additional suite currently contains 52, making 76 in `--suite all`. Large
stress graphs need about 1 GB of available memory before extra headroom and
can take several minutes. Regular ASV runs gate them with `SCIPY_XSLOW=1`;
the paired driver enables that gate itself.

Rebuilding the current checkout does not recreate an older working-tree
snapshot automatically. Each report identifies the actual compiled source,
private headers, and binary hashes. Preserve historical reports before
recording new candidate results.

### Full SciPy build and ASV

With SciPy's complete build dependencies installed, run the regular workflow:

```sh
spin test -s sparse.csgraph
SCIPY_XSLOW=1 spin bench -t sparse_csgraph_dijkstra \
    --compare 9b093b82af8ffbc0ef8256af5ef57482c46e8926
```

The focused build is useful when a complete SciPy build is unavailable. Its
support-build option compiles the pinned csgraph modules while retaining
installed sparse containers and other dependencies. The test runner bypasses
root pytest plugins. Neither this setup nor the recorded header sanitizers
replace a complete SciPy platform build and CI.

## Recorded stages

Primary statistics below always refer to the original 24 cases. Separate
runs may have different transient machine conditions; these are recorded
observations, not precise attribution of each stage's incremental contribution.

| Stage | Change | Measured case count | Primary geometric mean | Evidence |
| --- | --- | ---: | ---: | --- |
| 1 | FIFO traversal and exact unit-weight detection | 63 | 1.218x | [step1-bfs.json](results/step1-bfs.json) |
| 2 | Weighted seed deduplication and bounded-query dispatch | 16 targeted additional cases | Not rerun | [step2-targeted.json](results/step2-targeted.json) |
| 3 | Monotone radix queue and weighted workspace reuse | 70 | 1.518x | [radix-all.json](results/radix-all.json) |
| 4 | Zero-cost component row reuse | 24 | 3.429x | [zero-primary.json](results/zero-primary.json) |
| 5 | Direct CSR transpose preparation | 70 | 4.339x | [historical final-all.json](results/final-all.json) |
| 6 | Bounded radix retention and adaptive16 fallback | Focused queue diagnostics | Not rerun | [radix-adaptive.md](experiments/radix-adaptive.md) |
| 7 | Disjoint-set discovery and bounded dense component graph | 12 density cases | Full primary not rerun | [components-density.json](results/components-density.json) |
| 8 | Occupancy mask and explicit method-D dispatch | Focused small cases | Full primary not rerun | [streamlined-tiny.json](results/streamlined-tiny.json) |
| 9 | Combined candidate with independent-row forest traversal | 76 | 8.337x | [release-all.json](results/release-all.json) |

The stage-5 validation record contains 1,495 passing csgraph tests, 58 skips
for optional `pydata/sparse`, and 5,200 differential cases. Its timing and
validation identify different candidate hashes, as documented in the report.
Subsequent bounded-queue and component records contain 1,496 and 1,508 passing
tests respectively, each with 58 optional-dependency skips. These historical
snapshots are separate evidence, not additional tests to add to stage 9.

The completed stage-9 run uses the same candidate binary as its 1,614-test
validation and 6,000-case differential record. Its queue header matches the
native and portable sanitizer experiment that exercises fallback activation
and reuse. The robustness correction has its own matched focused measurements
and validation. Its complete-suite measurement remains pending.

The [implementation arguments](REPORT.md#optimizations-and-correctness-arguments)
cover why component compression preserves positive-edge addition order, why
the dense adjacency allocation is limited by the input edge count, why
redistribution work is bounded by 16 credits per successful insertion, and
why the occupancy mask selects the same minimum bucket. The dispatch change
retains Dijkstra's own validation and documented warnings while removing a
discarded validation/copy; it does not promise duplicate conversion-warning
count parity.

The forest route applies only to multiple independent, unlimited, weighted
queries on sufficiently sparse undirected graphs with nonnegative weights.
It discovers source-queried components once, merges parallel and opposite
edges by their minimum weight, and rejects a queried cycle before changing
outputs. Reverse and forward passes over each component follow the unique
source-to-target path in its original floating-point addition order.
Component ranges keep queries on small disconnected trees from scanning the
whole graph per source. The report gives the dispatch guards, correctness
argument, work bound, and focused regression controls.

## Evidence map

| Evidence | Location |
| --- | --- |
| Interpretation, full primary table, and correctness arguments | [REPORT.md](REPORT.md) |
| Fixed original-class verification | [primary-benchmark-integrity.txt](results/primary-benchmark-integrity.txt) |
| Complete stage-9 paired medians and raw samples | [release-all.json](results/release-all.json) |
| Matched stage-9 test/build manifest | [release-validation.json](results/release-validation.json) |
| Matched stage-9 exact-distance differential checks | [release-fuzz.json](results/release-fuzz.json) |
| Stage-5 paired medians and raw samples | [final-all.json](results/final-all.json) |
| Stage-5 test/build manifest | [final-validation.json](results/final-validation.json) |
| Stage-5 exact-distance differential checks | [final-fuzz.json](results/final-fuzz.json) |
| Header sanitizer and ordinary memory experiments | [experiments/README.md](experiments/README.md) |
| Newly discovered uncapped radix failure | [radix-adversarial-uncapped.json](experiments/radix-adversarial-uncapped.json) |
| Capacity cap and adaptive fallback | [radix-adaptive.md](experiments/radix-adaptive.md) |
| Nonempty-bucket occupancy mask | [radix-masked.md](experiments/radix-masked.md) |
| Component implementation checks | [components-validation.json](results/components-validation.json) |
| Direct transpose investigation | [transpose.md](experiments/transpose.md) |
| Small-case overhead and redundant explicit-D validation | [small-case-profile.md](experiments/small-case-profile.md) |
| Forest proof, reproduction, and rejected broad dispatch | [forest.md](experiments/forest.md) |
| Forest traversal, incremental timings, and cycle controls | [forest-components.json](experiments/forest-components.json) |
| Forest focused correctness checks | [forest-components-final-verification.json](experiments/forest-components-final-verification.json) |
| Rejected combined weight classifier | [weight-classification.md](experiments/weight-classification.md) |

This work uses AI assistance. SciPy's policy requires a human to understand
and review the code, submit it themselves, disclose the assistance, and write
their own explanation and maintainer communication. These files retain the
engineering evidence; they are not an AI-generated upstream PR description.
([SciPy AI policy](../../doc/source/dev/conduct/ai_policy.rst))
