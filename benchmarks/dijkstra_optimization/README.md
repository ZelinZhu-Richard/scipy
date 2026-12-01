# Dijkstra optimization experiment

## Current status

**The complete robust checkpoint improves all 24 original primary cases, with
an 8.731x geometric mean, a 1.393x minimum, and a 2,624.002x maximum.** Seven of
24 cases reach 10x and four reach 100x. The requested 10x primary target remains
unmet both as an aggregate and as a requirement on every case.
([Results](results/robust-all.json))

All 76 cases are complete: 24 original primary cases and 52 separately
reported additional cases. Suitable additional workloads exceed 100x,
including the 100,000-vertex repeated-source star with unit weights
(1,927.508x) or varying positive weights (156.587x). Three additional medians
are slower: wide-key single source adds 2.20% time, its 16-source counterpart
adds 1.89%, and the large cycle control adds 14.26%. The small wide-key
differences are point estimates, not statistically established percent-level
regressions. The additional-suite geometric mean is 5.035x; no uniform
improvement across arbitrary weighted graphs is claimed.

The current run used an **AMD EPYC 9V74**, while historical `release-*` results
used an **Intel Xeon Platinum 8573C**. Current baseline and candidate builds
were paired on the AMD host. The change from the historical 8.337x aggregate
to 8.731x cannot be attributed solely to the implementation change. Earlier
results remain intact, with their original provenance.

The measured source is frozen in commit
`645de0ca07a2fd2f59f832c1787dc6aa436a7282`. Its source, header, and binary hashes
match the validation and differential records: **1,615 passing tests, 58
optional-dependency skips, and 6,000 differential cases**, including 1,200
zero-component and 800 forest cases. The matching queue-header sanitizer
runs cover 262,116 extractions and 53 queue-reuse runs each in native and
forced portable modes.
([Validation](results/robust-validation.json),
[differential checks](results/robust-fuzz.json),
[sanitizers](experiments/robust-sanitizers.json),
[benchmark verification](results/robust-benchmark-verification.json))

The branch now also includes a separately validated active-component scan
and a narrower dense policy: at most two adjacency elements per stored edge
for unlimited calls, retaining the previous bound for finite limits. It
passes 54 paired controls, 1,618 csgraph tests with 58 skips, and 6,000
differential cases. The 8.731x aggregate above belongs to the preceding
robust checkpoint; this next change still requires its complete matched run.
The additional ASV coverage brings the next complete suite to 88 cases,
including the unchanged 24 primary cases.
The branch also includes a full-loop reduction for explicit-source
normalization. It preserves coercion and large-dimension behavior while
avoiding temporary masks; the first scalar attempt was rejected after a
large-source regression. The combined source passes 1,624 csgraph tests,
58 optional skips, and 6,000 differential cases.
([Dense crossover](experiments/dense-crossover.md),
[accepted policy](experiments/component-policy.md),
[normalization evidence](experiments/index-normalization.md))

The final source also defers the independent-row infinity fill until the
component shortcuts have been excluded. Those shortcuts overwrite every
element, so this removes one complete output write. The frozen combined
source passes the full gate above and a separate Cython 3.2.0 compilation
and csgraph runtime gate. Its complete 88-case upstream measurement is in
progress; the displayed 8.731x result still refers to the earlier checkpoint.
([Initialization proof and controls](experiments/output-initialization.md),
[delivery validation](results/delivery-validation.json),
[minimum Cython](results/delivery-cython32-validation.json))

Read [REPORT.md](REPORT.md) for all 24 primary results, mathematical arguments,
exact provenance, slower controls, and support/platform limitations. Earlier
`release-*` files preserve stage 9 on Intel; `final-*` files preserve stage 5
and its documented timing/validation hash distinction. This is a complete
measured checkpoint, not a claim of final target achievement or upstream
acceptance. No upstream PR description or submission is included.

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
bring the robust additional suite to 52. Ten component-policy controls and
two source-normalization controls now bring it to 64. Earlier stage totals
remain unchanged.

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

To reproduce this checkpoint's source, use a clean checkout of
`645de0ca07a2fd2f59f832c1787dc6aa436a7282`. Running the same commands from a later
checkout measures that later source. From the chosen repository root:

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
additional suite currently contains 64, making 88 in `--suite all`. Large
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
runs may have different transient machine conditions, and the robust run
uses AMD while the earlier stages used Intel. These are recorded observations,
not precise attribution of each stage's incremental contribution.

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
| Robust | Earlier binary selection and native binary reuse, on AMD | 76 | 8.731x | [robust-all.json](results/robust-all.json) |
| Active components | Shrinking scans and bounded unlimited-query dispatch | 54 focused cases | Full primary pending | [component-policy.md](experiments/component-policy.md) |
| Source normalization | Full-loop integer reduction; scalar attempt rejected | 15 focused cases | Full primary pending | [index-normalization.md](experiments/index-normalization.md) |
| Output initialization | Remove a complete write before component shortcuts | 16 focused cases | Full primary pending | [output-initialization.md](experiments/output-initialization.md) |

The stage-5 validation record contains 1,495 passing csgraph tests, 58 skips
for optional `pydata/sparse`, and 5,200 differential cases. Its timing and
validation identify different candidate hashes, as documented in the report.
Subsequent bounded-queue and component records contain 1,496 and 1,508 passing
tests respectively, each with 58 optional-dependency skips. These historical
snapshots are separate evidence, not additional tests to add to stage 9.

The complete robust run uses the same candidate binary as its 1,615-test
validation and 6,000-case differential record. Its target queue header matches
the native and portable sanitizer experiment. A separate verification record
checks all 76 case identities, original class ASTs, raw samples, medians,
ratios, aggregates, and preservation of the historical release result.

The [implementation arguments](REPORT.md#optimizations-and-correctness-arguments)
cover why component compression preserves positive-edge addition order, why
the dense adjacency allocation is limited by the input edge count, why
redistribution work is bounded by 16 credits per successful insertion, and
why the occupancy mask selects the same minimum bucket. The dispatch change
retains Dijkstra's own validation and documented warnings while removing a
discarded validation/copy; it does not promise duplicate conversion-warning
count parity.

Earlier fallback for persistently small frontiers or two poorly splitting
rebases preserves the queued multiset and retains the 16-credit bound.
Borrowing the owned native binary heap after a drained source row removes
redundant wrapper work while preserving its lifetime and truthful state.
The [robustness note](experiments/robust.md) includes the proof, fresh paired
controls, delayed-branch tradeoff, and remaining focused regressions.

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
| Complete robust paired medians and raw samples | [robust-all.json](results/robust-all.json) |
| Robust benchmark and provenance checks | [robust-benchmark-verification.json](results/robust-benchmark-verification.json) |
| Matched robust test/build manifest | [robust-validation.json](results/robust-validation.json) |
| Matched robust differential checks | [robust-fuzz.json](results/robust-fuzz.json) |
| Robust queue proof and focused controls | [robust.md](experiments/robust.md) |
| Matched robust header sanitizers | [robust-sanitizers.json](experiments/robust-sanitizers.json) |
| Dense-selection crossover with adverse controls | [dense-crossover.md](experiments/dense-crossover.md) |
| Accepted active-component policy and validation | [component-policy.md](experiments/component-policy.md) |
| Historical stage-9 paired medians and raw samples | [release-all.json](results/release-all.json) |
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
