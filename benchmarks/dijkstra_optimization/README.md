# Dijkstra optimization experiment

## Delivery result

**All 24 original primary cases improve. Their geometric-mean speedup is
10.771x, with a 1.382x minimum and a 3,242.435x maximum. The 10x target is met
as a primary geometric mean; a 10x minimum for every primary case is not met.**
Eight primary cases reach 10x and five reach 100x. The complete 88-case run has
finished, with every planned case present and verified.
([Results](results/delivery-all.json),
[measurement verification](results/delivery-benchmark-verification.json))

The 64 separately reported additional cases have a 4.549600208x geometric
mean; the complete 88-case geometric mean is 5.755059268x. Suitable large
workloads exceed 100x: on a 100,000-vertex star with 199,998 stored arcs, one
aggregated `min_only=True` call containing 20,000 source entries, two distinct
vertices each repeated 10,000 times, improves by 2,034.589x with unit weights
and 162.580x with varying positive weights. These are repeated seeds in a
single call, not independent source rows. The 1,000-vertex, 20,982-arc all-pairs
controls improve by 2,703.741x with one zero-cost component and 2,111.278x with
two zero-cost components joined by positive edges.

All six slower added medians are retained:

| Added case | Speedup | Additional elapsed time |
| --- | ---: | ---: |
| Wide keys, 100,062 vertices, one source | 0.971836x | 2.90% |
| Cycle, 100,000 vertices, 16 source rows | 0.857069x | 16.68% |
| Component policy, positive, n=384, limit=0.5 | 0.855036x | 16.95% |
| Component policy, sparser, n=384, limit=0.5 | 0.968416x | 3.26% |
| Component policy, disconnected, n=384, limit=0.5 | 0.949581x | 5.31% |
| Component policy, duplicates, n=384, limit=0.5 | 0.984564x | 1.57% |

All four finite-limit component-policy cases retain the sparse queue route;
the new unlimited-query dense selection does not execute on them. Small
percent-level differences remain point estimates, with no confidence bounds
claimed. [REPORT.md](REPORT.md#every-slower-added-case) gives the unrounded
medians and ratios, all 24 primary rows, mathematical arguments, exact
provenance, and platform limitations.

The final production source is frozen in
`d55149bd3b96a72eaa85b8c0fe542cbf8596e3ee`. Its source and header hashes match
the timed candidate and validation artifacts: **1,624 passing csgraph tests,
58 optional-dependency skips, and 6,000 differential cases**, including 1,200
zero-component and 800 forest cases. The same source compiles with Cython
3.2.0 and passes the same test count, reusing six support extensions compiled
with Cython 3.3.2. The matching queue-header sanitizer runs cover 262,116
extractions and 53 queue-reuse runs each in native and forced portable modes.
These are focused source-build checks; no complete Meson SciPy build or
cross-platform performance result is claimed.
([Validation](results/delivery-validation.json),
[differential checks](results/delivery-fuzz.json),
[minimum-Cython gate](results/delivery-cython32-validation.json),
[sanitizers](experiments/robust-sanitizers.json))

The recorded build and measurement Git HEAD is the earlier
`a7492e781cc636e3dcd6442cb10530b6dbbbc525`, when the final source was still a
working-tree change. That metadata remains intact. Source SHA-256
`c58a847e1764842c8876d953562ccde1ecba3ecef3beb7c1aa80bf3e990cf3e1`, header SHA-256
`ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede`, and measured
candidate binary SHA-256
`623878802e172e8ac07c71eeb101d3b3755447450476c47c95606f7b877d881d` establish the
match to the final source commit and correctness gate.

The delivery and preceding robust runs used an **AMD EPYC 9V74**. Historical
`release-*` results used an **Intel Xeon Platinum 8573C**. Each baseline and
candidate pair was built and measured on its own host, but a change between
Intel and AMD aggregates cannot be attributed solely to the implementation.
Earlier `release-*`, `robust-*`, and stage-5 `final-*` records remain intact.

## Deliverables

- [Production patch](scipy-dijkstra.patch) and [blob/hash manifest](scipy-dijkstra.json).
  The patch contains the implementation, private queue header, regression tests,
  and ASV additions. The experiment dossier is separate.
- [Complete report](REPORT.md), [88-case raw evidence](results/delivery-all.json),
  and [measurement/provenance verification](results/delivery-benchmark-verification.json).
- [Primary plot PNG](results/delivery-primary.png) and
  [SVG](results/delivery-primary.svg), generated from the final JSON.
- [Successful SciPy lint](results/delivery-lint.txt) and
  [patch export verification](results/delivery-patch-export-verification.json).

The patch was checked against the measured baseline and
`b23c958d40f0433ba13a3c1151efae657f72c7ab`, with identical resulting production
blobs. This verifies applicability, not a full build of that second base.
No upstream PR description, submission, or acceptance is claimed.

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
adversary's single- and multiple-source cases. Four forest/control cases brought the robust additional suite to 52. Ten
component-policy controls and two source-normalization controls bring the
delivery additional suite to 64. Earlier stage totals
remain unchanged.

Both implementations use the same machine, build settings, Cython version,
input objects, public entry points, and return options. Timed calls include
validation, conversion, transpose preparation, output allocation, computation,
and output disposal. Graph construction is excluded. The paired driver warms
up, calibrates batches, alternates call order, and verifies distances outside
timing.

Working branch: `perf/dijkstra-20261130` in `ZelinZhu-Richard/scipy`.
The implementation, private queue header, regression tests, and ASV additions
form the exported production patch. This directory contains the separate
experiment, reproduction scripts, and evidence history.

## Reproduce the delivery

The recorded AMD/Linux environment used Python 3.12.14, NumPy 2.3.5, support SciPy 1.17.0,
Cython 3.3.2, and GNU g++ 14.2.0. The scripts additionally need setuptools,
pytest, and ASV's Python support package; plotting needs Matplotlib.
A C++17 compiler is required. Review `build.json` when comparing a different
environment rather than assuming the recorded timings transfer.

To reproduce this checkpoint's source, use a clean checkout of
`d55149bd3b96a72eaa85b8c0fe542cbf8596e3ee`. Running the same commands from a later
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

### Export the production patch

From the dossier checkout, whose four production files match the frozen source,
run:

```sh
python benchmarks/dijkstra_optimization/export_patch.py \
    --code-ref d55149bd3b96a72eaa85b8c0fe542cbf8596e3ee \
    --verify-ref b23c958d40f0433ba13a3c1151efae657f72c7ab \
    --output-dir /tmp/scipy-dijkstra-export
```

The baseline defaults to
`9b093b82af8ffbc0ef8256af5ef57482c46e8926`. The script creates
`scipy-dijkstra.patch` and `scipy-dijkstra.json`, applies the patch in temporary
Git indexes for both target commits, and checks the changed paths, modes, Git
blobs, and SHA-256 bytes against the chosen source commit. The user's index,
checkout, and branch references are untouched. Existing export files are
retained until all target checks succeed. The final patch has 92,518 bytes and
SHA-256 `25ae2d322ac4e3392e48f11f11379bb98bcda75e31ee68677f857115f4f0b22f`.
([Manifest](scipy-dijkstra.json),
[export verification](results/delivery-patch-export-verification.json))

## Recorded stages

Primary statistics below always refer to the original 24 cases. Separate
runs may have different transient machine conditions. The robust and delivery
runs use AMD while the earlier stages used Intel. These are recorded observations,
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
| Active components | Shrinking scans and bounded unlimited-query dispatch | 54 focused cases | Focused comparison only | [component-policy.md](experiments/component-policy.md) |
| Source normalization | Full-loop integer reduction; scalar attempt rejected | 15 focused cases | Focused comparison only | [index-normalization.md](experiments/index-normalization.md) |
| Output initialization | Remove a complete write before component shortcuts | 16 focused cases | Focused comparison only | [output-initialization.md](experiments/output-initialization.md) |
| Delivery | Combined frozen source, all controls retained | 88 | 10.771x | [delivery-all.json](results/delivery-all.json) |

The stage-5 timing and validation records identify different candidate hashes
around the transpose dimension-boundary change, as documented in the report.
Later stage-9, robust, and delivery measurements each have their own matched
source, binary, test, and differential evidence. Historical counts and focused
candidate-to-candidate ratios are not added to the final test count or multiplied
into the final upstream speedup.

## Implementation and proof guide

The [correctness arguments](REPORT.md#optimizations-and-correctness-arguments)
cover the combined delivery implementation:

- FIFO traversal for explicit unweighted queries and exact unit weights, with
  marking at discovery, bounded queue storage, and early completion.
- Duplicate-source suppression for aggregated weighted queries, keeping the
  same source set and valid predecessor/source ownership.
- Ordered nonnegative binary64 radix keys, a 64-bit occupancy mask, bounded
  empty-bucket retention, and total redistribution work `R <= 16*P` for `P`
  successful radix insertions before multiset-preserving binary migration. Earlier fallback
  and native binary reuse retain those bounds and queue ownership.
- Undirected zero-cost component row reuse, disjoint-set discovery, and
  quotient graphs with minimum crossing edges. Mapping and lifting walks
  preserves minimum rounded labels. Active dense scans use at most `E`
  adjacency elements for finite limits and `2*E` for unlimited calls.
- Direct transposition of validated CSR arrays, with duplicate/value
  preservation, input immutability, and the large-dimension fallback.
- Explicit method-D dispatch that retains Dijkstra's own validation and
  documented warnings while removing the wrapper's discarded validation/copy.
- Shared discovery and two ordered passes for multiple independent rows on
  eligible undirected forests, with cycle rejection before output writes and
  source-to-target floating addition order retained.
- Full-loop source-index normalization in an owned copy, retaining coercion,
  bounds errors, and the large-dimension fallback without temporary masks.
- Deferred infinity initialization only where complete-write component
  shortcuts would overwrite it, with every other route initialized before use.

The [robustness controls](experiments/robust.md),
[dense crossover](experiments/dense-crossover.md),
[accepted component policy](experiments/component-policy.md),
[index-normalization study](experiments/index-normalization.md), and
[output-initialization study](experiments/output-initialization.md) retain
both accepted and rejected experiments. None is presented as a substitute for
the completed upstream comparison. The six slower added medians remain part
of the delivery evidence and need consideration in review.

## Evidence map

| Evidence | Location |
| --- | --- |
| Production patch and file/hash manifest | [scipy-dijkstra.patch](scipy-dijkstra.patch), [scipy-dijkstra.json](scipy-dijkstra.json) |
| Export checks and failure-preservation verification | [delivery-patch-export-verification.json](results/delivery-patch-export-verification.json) |
| Interpretation, complete primary table, and correctness arguments | [REPORT.md](REPORT.md) |
| Fixed original-class verification | [primary-benchmark-integrity.txt](results/primary-benchmark-integrity.txt) |
| Complete delivery medians and raw samples | [delivery-all.json](results/delivery-all.json) |
| Delivery benchmark, provenance, and preserved-history checks | [delivery-benchmark-verification.json](results/delivery-benchmark-verification.json) |
| Matched delivery test/build manifest | [delivery-validation.json](results/delivery-validation.json) |
| Matched delivery differential checks | [delivery-fuzz.json](results/delivery-fuzz.json) |
| Minimum Cython compilation and runtime gate | [delivery-cython32-validation.json](results/delivery-cython32-validation.json) |
| Successful SciPy lint | [delivery-lint.txt](results/delivery-lint.txt) |
| Final primary figures | [PNG](results/delivery-primary.png), [SVG](results/delivery-primary.svg) |
| Queue proof and fresh focused controls | [robust.md](experiments/robust.md) |
| Matching queue-header sanitizers | [robust-sanitizers.json](experiments/robust-sanitizers.json) |
| Dense-selection crossover with adverse controls | [dense-crossover.md](experiments/dense-crossover.md) |
| Accepted active-component policy | [component-policy.md](experiments/component-policy.md) |
| Index reduction and rejected scalar loop | [index-normalization.md](experiments/index-normalization.md) |
| Complete-write output initialization | [output-initialization.md](experiments/output-initialization.md) |
| Historical robust timing and verification | [robust-all.json](results/robust-all.json), [verification](results/robust-benchmark-verification.json) |
| Historical stage-9 timing, tests, and fuzzing | [release-all.json](results/release-all.json), [validation](results/release-validation.json), [fuzzing](results/release-fuzz.json) |
| Stage-5 timing and its distinct validation snapshot | [final-all.json](results/final-all.json), [validation](results/final-validation.json), [fuzzing](results/final-fuzz.json) |
| Header sanitizer and ordinary memory experiments | [experiments/README.md](experiments/README.md) |
| Discovered uncapped radix failure | [radix-adversarial-uncapped.json](experiments/radix-adversarial-uncapped.json) |
| Capacity cap and adaptive fallback | [radix-adaptive.md](experiments/radix-adaptive.md) |
| Nonempty-bucket occupancy mask | [radix-masked.md](experiments/radix-masked.md) |
| Direct transpose investigation | [transpose.md](experiments/transpose.md) |
| Small-case overhead and explicit-D validation | [small-case-profile.md](experiments/small-case-profile.md) |
| Forest proof, controls, and rejected broad dispatch | [forest.md](experiments/forest.md) |
| Forest focused correctness checks | [forest-components-final-verification.json](experiments/forest-components-final-verification.json) |
| Rejected combined weight classifier | [weight-classification.md](experiments/weight-classification.md) |

This work uses AI assistance. SciPy's policy requires a human to understand
and review the code, submit it themselves, disclose the assistance, and write
their own explanation and maintainer communication. These files retain the
engineering evidence; they are not an AI-generated upstream PR description.
Full SciPy CI and supported-platform review remain necessary before merge.
([SciPy AI policy](../../doc/source/dev/conduct/ai_policy.rst))
