# POLARIS-M1 final qualification report

The frozen patch meets the original descriptive speed targets on this host:
**11.295986x** geometric-mean speedup over the exact 24 primary cases, with
several suitable large cases above 100x. Complete ordinary GCC and Clang
builds and the recorded runtime correctness gates pass. The additional M1 regression
certificate is **not satisfied**. The dedicated 30-block cycle result remains
6.795% more time than baseline, and both original material endpoints miss the
separately registered 2% precision margin. No criterion was waived and no
additional timing samples were taken after seeing these results.

## Source and build identity

The exact pinned upstream baseline is
`18418aeb2af9430bf4ef8c644202b8bb48d5f73e`. The preserved initial candidate is
the fork merge `7c5b12b5315e94d0c35f8b79400e0ff2d51a1659`. Final production
source is recorded in `results/m1-final-source-freeze-v3.json`:

| Production input | SHA-256 |
| --- | --- |
| `_shortest_path.pyx` | `fa62ff1a44dfdc1056f5515cc111a634a7b820aa8bf453b53b6c6b7a6cc2a8dd` |
| `dijkstra_radix_heap.h` | `ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede` |
| `test_shortest_path.py` | `eec816bf9d8750e04383390f30798a325b0b725a4c140be6839e7f353fc6b49b` |

`m1-production.patch` applies to the exact baseline and contains only the four
production paths, including the benchmark additions. Patch SHA-256 is
`67638e48249227cb1082db965b15cd25a2305c46e06e55b0510df33887277fe3`.
A temporary-index application checks every resulting production blob.
GitHub publication may use different commit metadata; the source, patch and
binary hashes remain authoritative.

Both configurations are ordinary complete-package Meson release builds. The
verified installed-target closure contains 111 installed targets, 116 outputs
and 1,039 commands. Only the unused, uninstalled second HiGHS archive is
omitted after checking that it has no consumer except Ninja's phony `all`.
The builds are not labeled literal default-Ninja-all completion. Installation
uses normal Meson installation, and actual imports include unrelated compiled
SciPy subpackages. No shortest-path extension is rebound into an older SciPy.

The reference environment is Linux x86-64 on a reported AMD EPYC 9V74,
CPython 3.12.16, NumPy 2.3.5 runtime, NumPy 2.2.4 build headers, Cython 3.3.2
and scoped OpenBLAS 0.3.34.481.6. Compilers are GCC/G++ 14.2 and Clang 19.1.7.
Both compiler builds use the same final source; performance is measured only
with the matched GCC pair. A second compiler on the same host is not an
independent hardware reproduction.

## Original benchmark inventory and estimators

The upstream merge renamed `random_state=42` to `rng=42`. The current and
historical benchmark ASTs are therefore not identical. The final runner loads
the exact historical module from `d55149bd3b96a72eaa85b8c0fe542cbf8596e3ee`
and validates all 88 input records against the frozen historical buffers.
The LIL representation used by the original public call remains inside the
endpoint. Conversion, validation, allocation, output work and disposal are
included; setup and correctness checks are outside the timer.

The full inventory uses three fresh process blocks, three paired samples,
a 0.05-second target and two warmups. The preserved initial candidate is a
third implementation in the same run. Execution order is counterbalanced;
workers use CPU 2 and single-thread BLAS/OMP/MKL settings. Compilation, tests,
other project timing and heavy I/O were paused. Small metadata and publication
bookkeeping continued. The raw run preserves every sample and process boundary.

The descriptive estimator is the ratio of median process mean call times.
The primary aggregate equally weights the original 24 per-case speedups.
The separate inferential estimator averages paired log time ratios inside
each process block and performs inference across blocks, preserving
within-block dependence. Its interval belongs to that paired-log estimate,
not to the descriptive ratio of medians.

## Final descriptive results

| Inventory | Cases | Geometric mean | Median | Minimum | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| primary | 24 | 11.295986x | 4.157342x | 1.423832x | 3432.545649x |
| additional | 64 | 5.431702x | 2.724178x | 1.018051x | 2630.000430x |
| all | 88 | 6.632237x | 2.856759x | 1.018051x | 3432.545649x |

All 24 primary descriptive point estimates exceed 1. Eight exceed 10x and five exceed 100x. The primary median is 4.157x, so the geometric-mean result does not mean every case is 10x faster. Large gains from zero-cost structure and repeated sources coexist with modest gains on general weighted searches. The retained initial candidate's primary descriptive geometric mean is 11.031206x; the final incremental primary aggregate is 1.024003x.

The primary paired-log speedup is **11.093867x**, with one-sided 95% lower bound **10.355422x** and two-sided 95% interval **[10.023108, 12.279013]x**. This conditional, three-block interval is host- and protocol-specific; it is not an independent-machine guarantee.

### Workload families

| Family | Cases | Descriptive geometric mean |
| --- | ---: | ---: |
| `Dijkstra` | 12 | 2.945628x |
| `DijkstraComponentPolicy` | 10 | 3.035097x |
| `DijkstraDensity` | 12 | 43.318209x |
| `DijkstraDuplicateSources` | 3 | 3.472898x |
| `DijkstraForests` | 4 | 2.593167x |
| `DijkstraIndexNormalization` | 2 | 50.957712x |
| `DijkstraLimited` | 9 | 1.509567x |
| `DijkstraRepeatedSources` | 2 | 551.092352x |
| `DijkstraSparse` | 27 | 4.828833x |
| `DijkstraUnitFrontier` | 2 | 35.989744x |
| `DijkstraWideKeys` | 2 | 1.021204x |
| `DijkstraZeroWeightConnectivity` | 3 | 189.950194x |

### Suitable large workloads

| Unchanged case | Baseline median process mean | Final median process mean | Speedup |
| --- | ---: | ---: | ---: |
| `DijkstraDensity.time_test_shortest_path(n=1000, density=0.5)` | 3.16311 s | 0.000921504 s | 3432.546x |
| `DijkstraDensity.time_test_shortest_path(n=1000, density=0.9)` | 4.97453 s | 0.0018316 s | 2715.950x |
| `DijkstraZeroWeightConnectivity.time_all_pairs(kind='connected')` | 0.619284 s | 0.000235469 s | 2630.000x |
| `DijkstraDensity.time_test_shortest_path(n=1000, density=0.3)` | 2.00793 s | 0.000877462 s | 2288.335x |
| `DijkstraRepeatedSources.time_min_only(weights='unit', repeats=10000)` | 1.37304 s | 0.000710391 s | 1932.793x |

These are supported by the same public-call measurements and exact input/output
checks as the other cases. They are specialized workload gains. The final
all-88 descriptive summary has all medians faster, but that does not supersede
the dedicated, longer regression campaign below.

## Dedicated regression confirmation: failed joint gate

The four-block pilot selected exactly 30 final process blocks for both
original material endpoints. The final run uses three paired samples per
block, a 0.10-second target and two warmups. Each endpoint requires both an
individual one-sided 95% upper candidate/baseline time ratio at most 1.05 and
a relative one-sided margin at most 2%. No familywise 95% claim is made.

| Original endpoint | Paired time ratio | One-sided 95% upper | Relative margin | 5% time certificate | 2% precision | Joint result |
| --- | ---: | ---: | ---: | --- | --- | --- |
| 100,000-vertex cycle, 16 sources | 1.06795292 | 1.10445483 | 3.4179% | not met | not met | not qualified |
| Positive all-pairs, cutoff 0.5 | 0.06337641 | 0.06652831 | 4.9733% | met | not met | not qualified |

The cycle's point estimate is 6.795% extra time and its upper bound is 10.445%
extra time. Compared with the preserved initial candidate, the final cycle
time ratio is 0.939811, so the repair reduces that candidate's cycle time by
about 6.0%; it does not meet the baseline regression certificate.

The bounded-positive speedup is 15.778742x, with one-sided 95% lower speedup
bound 15.031195x. Its non-regression time certificate is met, but the separately
registered precision requirement is not. A large gain does not waive that
requirement. Both endpoint bootstrap sensitivity bounds agree with the
substantive directions. All 30 blocks were retained; there was no adaptive
extension, favorable stopping or threshold change.

The all-88 three-block cycle point estimate is faster than baseline, whereas
the dedicated 30-block point estimate is slower. Both are retained. The
dedicated registered run governs the regression decision. Process context
and timing variation are possible explanations; they have not been isolated
as causes. It would be misleading to use the favorable full-inventory point
estimate to claim that the cycle regression is solved.

## Causal work and retained repairs

Four fixed attributions examined forest recognition, zero-component
preparation, queue choice and push exception translation. A phase profile
locates about 2.067 ms in rejected forest recognition on the cycle and only
0.065 ms in zero-component preparation on the bounded-positive case.
The latter cannot explain its material penalty. Forcing the binary queue
does not establish a useful bounded-query improvement. Removing exception
translation improves the bounded diagnostic but is unsafe on allocation
failure and is never part of the production patch.

The zero-component-disabled cycle is a negative control and also changes
short-run timing. Therefore the entire forest-ablation point difference is
not attributed to recognition. Exact raw records and intervals remain in
`M1_CAUSAL_RESULTS.md` and its linked JSON records.

The H1 repair counts distinct finite non-self neighbors in CSR and transpose.
Every finite forest has a vertex of degree at most one. If every vertex has
at least two distinct neighbors, no component is a tree and the existing
forest recognizer would reject the query. The precheck can avoid that walk
and its scratch allocations. Opposite arcs and duplicates to one neighbor
count once, preserving symmetric leaves. Its global O(N+E) prepass can still
cost time on disconnected queries; this is a measured dispatch tradeoff.

The separately registered H5 prototype finds the minimum usable nonnegative
weight m for finite-cutoff all-pairs calls. Binary64 addition is monotone:
if the actual rounded `d + m` exceeds the cutoff, no outgoing edge from label
d can relax an allowed path. The improved distance and predecessor are still
stored. A later shorter label is enqueued when it can extend. The comparison
uses addition, not `d > limit - m`: the chain weights 1 and 2**-53 at cutoff 1
is a counterexample to that subtraction. Zero minima disable pruning; NaNs
and infinities retain their existing semantics. Explicit sources, min-only,
unweighted, negative-weight and nonfinite-cutoff calls retain their routes.
Allocation exceptions continue to be translated. The separate bounded kernel
avoids an extra condition in the common relaxation loop, at an explicit cost
of duplicated private implementation that future maintenance must keep aligned.

The 33 original neighboring controls and four added leaf controls were frozen
before their screen. Four adverse exploratory point controls remain visible:
random degree 8 at n=1024, tree plus edge at n=100000, positive density 0.49
unlimited, and symmetric tree. Their three-block intervals are wide and include
no change, but they prevent a universal non-regression claim. None was dropped
or used to change the original benchmark denominator.

## Correctness, portability and memory

| Gate | GCC final | Clang final |
| --- | --- | --- |
| Complete ordinary installed package and actual imports | passed | passed |
| Full csgraph suite | 1,673 passed; 29 existing xfails | 1,673 passed; 29 existing xfails |
| Failures / ordinary skips | 0 / 0 | 0 / 0 |
| Independent source-order numerical paths | 3,216 passed | 3,216 passed |
| Bounded numerical witnesses | 192 passed | 192 passed |
| Long bounded queue-transition witness | passed | passed |
| Full-install differential families | 6,000 passed | not repeated; numerical/runtime gates above |

The supplemental 513-vertex directed half-weight chain proves the current
narrow-frontier transition is reached in its first row, then checks all later
bounded native-binary rows against closed-form distances and predecessors.
Both full binary hashes and the threshold argument are recorded. Read-only
inputs are preserved. Existing shared-input thread tests pass in both suites;
GCC's suite is pinned to one CPU and Clang's to two CPUs. No full-extension
sanitizer or independent-architecture claim is made. Historical minimum-Cython
coverage applies to its recorded earlier source, not automatically to this
new final source; the current complete builds use Cython 3.3.2.

Final GCC binary is
`3401fe4da54e4e492c00cef837b91f103bdf267974d5582ba461dfc91424e4d0`;
Clang binary is
`3baddbf14ad20c2003da44f46ccaaf6e28d3d35cc313ae68d753f03b4c41e501`.
The compiler gate uses identical production bytes and no extension rebinding.

Clang's complete selected build takes 851.98 seconds and peaks at
2,040,262,656 bytes of sampled descendant RSS. The conservative sum with the
concurrent M4 archive's reported sampled peak is 2,643,849,216 bytes. The final
88-case timing peak is 2,044,076,032 bytes; the 30-block endpoint peak is
238,415,872 bytes. These are sampled process-RSS observations, not hard
physical-memory bounds, and exclude unsampled transients and kernel page cache.
The early GCC candidate monitor missed Ninja child groups; that historical
aggregate compiler RSS remains UNKNOWN. It is not retroactively certified.

## Delivery status and next revision

The original descriptive speed targets and full build/correctness gates are
met on the measured host. The additional regression/precision certificate
is not met, so M1 is partially qualified. Preserve that distinction in a PR,
release note or external reproduction request. `M1_REPRODUCE.md` and
`reproduce_gcc.py` provide clean full-build commands and a fixed paired run.
External human observations remain blank; no message was sent to a reviewer.
A new independent hardware result is pending.

The complete raw measurements are `results/final-m1-all88.json` and
`results/final-m1-regression-confirmation.json`. Their `-analysis.json`
companions contain the paired-log estimates and individual intervals.
`results/final-m1-gate-matrix.json` collects the decisions and evidence hashes.
The final driver record is `results/final-m1-measurement-run.json`; build,
runtime and numerical provenance is in `results/final-gcc-validation.json`
and `results/final-clang-validation.json`. The independent parent review
recomputed all 2,398 reported arithmetic quantities and checked application
of the four-path production patch. That is an independent calculation within
this shared campaign, not a separate-machine reproduction.

`M1_NEXT_REVISION.md` records the failed gate and a finite, unexecuted next
revision. The current source, 30-block result and original 88-case result are
immutable. The close-out extension to 03:00 UTC authorizes packaging and the
other frozen milestones, not additional optimization or favorable resampling.
