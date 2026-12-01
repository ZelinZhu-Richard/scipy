# Dijkstra optimization report

## Status and result

**The complete robust checkpoint improves all 24 original primary cases, with
an 8.731x geometric mean and a 1.393x minimum. It exceeds 100x on suitable
workloads, but the requested 10x primary target remains unmet, both as a
geometric mean and as a requirement on every primary case. Three additional
cases have slower measured medians.**

Against official SciPy commit
`9b093b82af8ffbc0ef8256af5ef57482c46e8926`, the complete measurement contains
all 24 original primary cases and 52 additional cases. The primary geometric
mean is **8.731311401022161x**, its minimum is **1.3933116838180446x**, and its
maximum is **2624.0020864114936x**. Seven primary cases reach 10x and four reach
100x. The original benchmark classes and parameter combinations remain
unchanged.
([Paired results](results/robust-all.json),
[measurement verification](results/robust-benchmark-verification.json))

The large gains include existing all-pairs graphs with zero-cost components
and additional repeated-source queries. A 100,000-vertex unit-weight star
with 10,000 repeated source pairs reaches 1927.508x; the same workload with
varying positive weights reaches 156.587x. These results establish improvements for
those structures, not a general 100x improvement for nonnegative weighted
graphs.

Across the additional 52 cases, the geometric mean is 5.035x. The wide-key
single-source and 16-source cases take 2.20% and 1.89% longer, while the
100,000-vertex cycle control takes 14.26% longer. These are ratios of measured
medians. In particular, the small wide-key differences are point estimates,
not statistically established percent-level regressions. All three remain
visible in the result set. The combined 76-case geometric mean is 5.991x;
it does not replace the fixed primary statistic.

The measured source is frozen in commit
`645de0ca07a2fd2f59f832c1787dc6aa436a7282`. The complete benchmark, **1,615
passing tests with 58 skips**, and **6,000 passing differential cases** identify
the same source, header, and compiled candidate. The result has
`run_complete=true` and all 76 planned cases. These are focused source-build
results with the platform and support limitations described below.
([Validation manifest](results/robust-validation.json),
[differential record](results/robust-fuzz.json))

The restored runtime uses an **AMD EPYC 9V74**; the historical stage-9 release
run used an **Intel Xeon Platinum 8573C**. Both current variants were freshly
built and measured on the AMD host. The aggregate change from 8.337x to
8.731x cannot be attributed solely to the code change. The preserved
`release-*` records remain historical evidence on their own hardware.

The branch now includes a separately validated active-component scan and
bounded policy, supported by 54 paired controls, 1,618 passing csgraph tests
with 58 optional skips, and 6,000 differential cases. Its complete matched
88-case run is still pending, so the 8.731x primary aggregate above continues
to describe the preceding robust checkpoint. The original 24-case primary
contract is unchanged. A separately validated integer reduction for explicit
source normalization is also integrated; the combined source passes 1,624
csgraph tests, 58 optional skips, and 6,000 differential cases.
([Separate crossover](experiments/dense-crossover.md),
[accepted component policy](experiments/component-policy.md),
[normalization evidence](experiments/index-normalization.md))

The final source additionally defers a redundant infinity fill on component
shortcut routes. It passes the same 1,624-test/6,000-case gate and a separate
Cython 3.2.0 compilation and csgraph runtime gate. Its complete 88-case
measurement is in progress; no new overall speedup is assumed here.
([Initialization proof](experiments/output-initialization.md),
[delivery gate](results/delivery-validation.json),
[minimum-Cython gate](results/delivery-cython32-validation.json))

## Benchmark contract

The primary benchmark was fixed before optimization. It is the complete
pre-existing `sparse_csgraph_dijkstra` benchmark module:

- `Dijkstra`: sizes 30, 300, and 900; `min_only=True/False`; random and star
  graphs. This gives 12 cases.
- `DijkstraDensity`: sizes 10, 100, and 1,000; densities 0.1, 0.3, 0.5, and
  0.9. This gives another 12 cases, including the normally extra-slow
  size-1,000 cases.

The original classes were not simplified or replaced. An AST comparison
against the pinned commit verifies that both class definitions, their setup
code, timing methods, and parameter values remain identical. The comparison
excludes comments and source locations.
([Integrity record](results/primary-benchmark-integrity.txt),
[benchmark source](../benchmarks/sparse_csgraph_dijkstra.py))

New random, grid, star, bounded-query, duplicate-source, broad-frontier,
zero-component, wide-key, and forest cases are reported separately. The
original added suite had 39 cases; stage 5 included 46. Two subsequent wide-key
adversarial cases and four forest/control cases bring the release suite
to 76 cases: the same original 24 and 52 additional cases. Ten component-policy
and two source-normalization controls now bring the next complete suite to
88 cases. Earlier stage totals retain their original meaning. An aggregate
over the expanded suite is not a replacement for the primary benchmark.

For each case, speedup is the baseline median divided by the candidate median.
The primary aggregate is the geometric mean of those 24 ratios, assigning
equal weight to each case. Setup and graph construction are excluded; public
entry-point validation, CSR conversion, transpose preparation, result
allocation, computation, and disposal of the returned output are included.

## All 24 primary results, robust checkpoint

Times below are milliseconds per public call, rounded for display. The JSON
contains the unrounded medians and every timing sample. These are point
estimates from the current AMD host, not confidence bounds.
([Source](results/robust-all.json))

| Benchmark | n | Parameters | Baseline ms | Robust ms | Speedup |
| --- | ---: | --- | ---: | ---: | ---: |
| Dijkstra | 30 | random, min_only=True | 0.0942 | 0.0628 | 1.501x |
| Dijkstra | 30 | star, min_only=True | 0.0715 | 0.0416 | 1.719x |
| Dijkstra | 30 | random, min_only=False | 0.1040 | 0.0655 | 1.589x |
| Dijkstra | 30 | star, min_only=False | 0.0803 | 0.0479 | 1.677x |
| Dijkstra | 300 | random, min_only=True | 0.3093 | 0.2138 | 1.446x |
| Dijkstra | 300 | star, min_only=True | 0.0935 | 0.0606 | 1.544x |
| Dijkstra | 300 | random, min_only=False | 2.4031 | 0.3256 | 7.380x |
| Dijkstra | 300 | star, min_only=False | 0.4100 | 0.1110 | 3.692x |
| Dijkstra | 900 | random, min_only=True | 1.7777 | 1.2111 | 1.468x |
| Dijkstra | 900 | star, min_only=True | 0.1238 | 0.0889 | 1.393x |
| Dijkstra | 900 | random, min_only=False | 47.6086 | 3.1566 | 15.082x |
| Dijkstra | 900 | star, min_only=False | 2.8727 | 0.5129 | 5.601x |
| DijkstraDensity | 10 | density=0.1 | 0.0577 | 0.0228 | 2.526x |
| DijkstraDensity | 10 | density=0.3 | 0.0603 | 0.0217 | 2.780x |
| DijkstraDensity | 10 | density=0.5 | 0.0707 | 0.0242 | 2.919x |
| DijkstraDensity | 10 | density=0.9 | 0.0659 | 0.0262 | 2.513x |
| DijkstraDensity | 100 | density=0.1 | 3.0103 | 1.3281 | 2.267x |
| DijkstraDensity | 100 | density=0.3 | 4.7587 | 1.6414 | 2.899x |
| DijkstraDensity | 100 | density=0.5 | 5.8921 | 0.4443 | 13.260x |
| DijkstraDensity | 100 | density=0.9 | 7.6034 | 0.0475 | 160.238x |
| DijkstraDensity | 1,000 | density=0.1 | 886.9103 | 9.2788 | 95.584x |
| DijkstraDensity | 1,000 | density=0.3 | 1,462.2806 | 1.2265 | 1,192.244x |
| DijkstraDensity | 1,000 | density=0.5 | 2,107.4927 | 0.8496 | 2,480.461x |
| DijkstraDensity | 1,000 | density=0.9 | 2,995.5012 | 1.1416 | 2,624.002x |

The strongest existing-suite gains come from avoiding redundant all-pairs
searches. The density benchmark samples integer weights from 0 through 99, so
stored zero-cost edges are present. For example, the size-1,000 graphs at
densities 0.5 and 0.9 each form one undirected zero-cost component; their
distance matrices are all zero. This is a property of the existing workload,
not a changed benchmark input. General positive-weight shortest paths still
require traversal and queue work.

Seventeen primary cases remain below 10x. Several small or aggregated-source
cases improve by roughly 1.4x to 1.7x. Their public calls still pay validation,
input conversion, transpose preparation, and output costs even when the search
itself is small. The separate profile identifies these costs, including
LIL-to-CSR conversion in the aggregated random case; it is diagnostic evidence
rather than a formal upper bound on possible improvement. The observed
shortfall does not prove that 10x is impossible.
([Overhead diagnostic](experiments/small-case-profile.md))

## Additional workloads and the scope of large gains

These selected additional cases include every slower median in the complete
robust run. They do not enter the 24-case primary statistic.
([All 52 additional results](results/robust-all.json))

| Workload | Baseline ms | Robust ms | Speedup |
| --- | ---: | ---: | ---: |
| 100,000-vertex unit star, 10,000 repeated source pairs, min_only | 1,088.7887 | 0.5649 | 1,927.508x |
| Same repeated-source topology, varying positive weights | 1,052.0740 | 6.7188 | 156.587x |
| 20,000-vertex unit graph, degree 512, 64 distinct sources | 1,365.6610 | 48.7661 | 28.004x |
| 20,000-vertex unit graph, degree 2,048, 64 distinct sources | 3,676.6571 | 75.8594 | 48.467x |
| 1,000-vertex all-pairs graph, one zero-cost component | 517.2596 | 0.3442 | 1,502.580x |
| Same topology, two zero-cost components | 509.9390 | 0.5960 | 855.577x |
| Same topology, strictly positive weights | 276.6661 | 196.9716 | 1.405x |
| Wide-key adversary, 100,062 vertices, 16 source rows | 110.0882 | 112.1664 | 0.981x |
| Wide-key adversary, 100,062 vertices, one source | 6.8215 | 6.9717 | 0.978x |
| 100,000-vertex chain, 16 distinct sources | 32.5278 | 12.2639 | 2.652x |
| 100,000-vertex random tree, 16 distinct sources | 214.5050 | 23.7833 | 9.019x |
| 100,000 vertices in ten-vertex trees, 16 distinct sources | 0.5724 | 0.5447 | 1.051x |
| 100,000-vertex cycle control, 16 distinct sources | 35.4364 | 40.4889 | 0.875x |

Repeated source pairs intentionally stress redundant seed processing. The
broad-frontier cases use distinct sources and test another mechanism;
neither reaches 100x. The strictly positive control shows that large
zero-component gains do not transfer to the same topology without zero-cost
connections. Forest gains vary with topology and reachable component size.

Across the 52 additional cases, the geometric mean is 5.035448870929506x,
12 cases reach 10x, and four reach 100x. Forty-nine additional medians improve.
The wide-key single-source case has a 0.978457960624185x ratio, its 16-source
variant has a 0.9814726003280074x ratio, and the cycle control has a
0.8752124979789222x ratio. Those correspond to 2.20%, 1.89%, and 14.26%
additional elapsed time. The smaller two differences should be interpreted
with the raw samples and the absence of confidence bounds, not presented as
precisely established regression sizes.

The robustness change uses earlier binary selection and direct binary-heap
reuse, while retaining the existing storage and redistribution bounds. It
does not promise that every adverse workload beats the original binary heap.
The separately paired focused study on the AMD host documents the change
against both upstream and a freshly rebuilt stage-9 reference, including a
delayed-branch cost. Historical Intel medians are not used to attribute the
improvement to this change.
([Focused robustness controls](experiments/robust.md))

## Method and execution environment

Both variants were compiled from the actual Cython implementation, with the
baseline source extracted from the pinned SciPy commit. They were imported
under different module names and called against the same prepared input
objects. No installed SciPy implementation was overwritten.

| Item | Recorded robust setting |
| --- | --- |
| Host CPU model | AMD EPYC 9V74 80-Core Processor |
| Execution environment | Linux 6.18.64, x86-64, glibc 2.41 |
| CPU visibility and affinity | 9 logical CPUs exposed; timed process pinned to CPU 2 |
| Python | 3.12.14 |
| NumPy | 2.3.5 |
| Installed support SciPy | 1.17.0 |
| Cython | 3.3.2 |
| C++ compiler | GNU g++ 14.2.0 |
| Added compiler arguments | `-O3 -DNDEBUG -std=c++17` |
| Samples | 7 per implementation and case |
| Calibration target | 0.05 seconds per batch |
| Warmup | 1 explicit call before calibration |
| Ordering | Baseline/candidate order alternates between samples |
| Timer | `time.perf_counter_ns` |
| Other settings | GC disabled inside timed batches; `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1` |

Full compiler environment, Python build flags, Cython directives, binary
hashes, and raw samples are embedded in the result JSON. The two variants'
build configurations must match. The driver rejects stale candidate source,
wrong binary hashes, or missing provenance before timing. Each implementation
has its own calibrated repetition count, which is also recorded.
([Build driver](build.py), [measurement driver](measure.py),
[robust metadata](results/robust-all.json))

Before timing, the driver checks output shapes and dtypes and compares
distances with relative tolerance `1e-13` and zero absolute tolerance. It does
not require identical predecessor choices when paths tie. Dedicated
correctness checks impose stronger exact-distance comparisons and validate
the returned predecessor/source paths.

CPU affinity does not establish exclusive ownership of a physical core or
fixed CPU frequency. This current paired measurement uses one host, with no
claim of cross-platform speedup
or statistically established percent-level regressions. Raw samples should be
used to judge stability; no confidence intervals are fabricated here.

### Matched robust provenance

The robust timing, test manifest, and differential record identify the same
candidate artifacts:

| Artifact | SHA-256 |
| --- | --- |
| Candidate `_shortest_path.pyx` | `c488b21c6be090e6ffa2d61d7e0ca8fa3df595f079cd65d19ffdd768d527c5cd` |
| Candidate queue header | `ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede` |
| Candidate compiled extension | `703ef445c7b36f691ba228593fa8475f3c54c656bc1241a1060801fed4f7acf1` |
| Baseline compiled extension | `092917a9b54dae22efdef9b0a751337871751aefd04c5b2ff39448e4ed1c2923` |
| Completed `robust-all.json` | `1f7c445320f86150205f90f10461e678ff4c670cc99170c271d4eca3f94ec59f` |

The recorded candidate source, header, and `parameters.pxi` hashes match the
corresponding blobs in frozen commit
`645de0ca07a2fd2f59f832c1787dc6aa436a7282`. Source hashes identify the compiled
working tree independently of a build-time Git HEAD. Measurement completed
on December 1, 2026 at 02:22:29 UTC. A separate verification record recomputes
all sample/count relationships, medians, ratios, and aggregates; checks all
76 case identities and both original class ASTs; and matches both binaries
to the test and differential manifests.
([Benchmark verification](results/robust-benchmark-verification.json))

Timing and differential runs load installed SciPy 1.17.0 support modules.
The csgraph pytest run instead loads unmodified csgraph extensions and Python
support modules from the pinned official source before loading the same
candidate shortest-path extension. Installed SciPy still supplies sparse
containers and other dependencies in both contexts. The manifest distinguishes
these support environments instead of presenting either as a complete SciPy
build.
([Robust timing](results/robust-all.json),
[test and support manifest](results/robust-validation.json),
[differential provenance](results/robust-fuzz.json))

### Historical stage-9 evidence on Intel

The complete 76-case stage-9 record is preserved in `release-all.json`, from
source commit `28e62b4234f114942c28ecd2dd90c52b9309b6d3`. Its original Intel
Xeon Platinum 8573C run had an 8.337074684150656x primary geometric mean,
1.2298413737552327x minimum, and 1473.7996178388173x maximum. Its three added
regressions were 80.18% additional time for wide-key single source, 11.28% for
16 wide-key rows, and 71.20% for the large cycle. The full source, binary,
and validation provenance remains in the historical files.

| Historical artifact | SHA-256 prefix |
| --- | --- |
| Stage-9 source | `d141315e92384372` |
| Stage-9 header | `1a53e7eb227f27d2` |
| Stage-9 candidate binary | `fbfa754a64a8b9bf` |

The unchanged `release-all.json` SHA-256 is
`df85e6fab35bc71d6dacae43149d77db7a81ed204834d22d2f73a2fd091f4d9e`.
Its measured binary matched 1,614 passing tests with 58 skips and 6,000
differential cases. The later AMD run is a new paired experiment, not an
isolated before/after comparison on the same host. The separately rebuilt
AMD focused controls are the relevant evidence for attributing effects to
the robust queue correction.
([Historical timing](results/release-all.json),
[historical validation](results/release-validation.json),
[historical fuzzing](results/release-fuzz.json),
[paired correction controls](experiments/robust.md))

### Historical stage-5 evidence

The earlier 70-case measurement remains in `final-all.json`; the historical
filename does not designate the release candidate. Its primary geometric mean
was 4.3390799578540165x, its minimum 0.9302959486717312x, and its maximum
396.12081923672207x. Six primary cases reached 10x and three reached 100x.
Its 46 additional cases had a 5.568x geometric mean and a 0.929x minimum.
This history records the observed intermediate regressions as well as gains.
The file's SHA-256 remains
`036e6c628df809fb9b0a3d6b9f1fec7bfff4db3f73369166de2b5506b3197b90`.

Stage-5 timing and validation refer to different working-source snapshots
around the transpose dimension-boundary change:

| Evidence | Candidate source SHA-256 prefix | Candidate binary SHA-256 prefix |
| --- | --- | --- |
| `final-all.json` timing run | `78696af5158213b2` | `ebedaddb61d7bc01` |
| `final-validation.json` and `final-fuzz.json` | `d6fab740cfaf37a1` | `a83d1d58550a7f3a` |

The latter source is the stage-5 commit
`75929f4` (`PERF: transpose validated CSR buffers directly with dimension fallback`).
The recorded Git HEAD during compilation preceded the working-tree changes,
so source and binary hashes, not that HEAD alone, identify what ran. The
stage-5 validation counts must not be presented as certification of its exact
timed binary. The separately built and hash-matched release records above
close that gap for the stage-9 candidate without rewriting the historical files.

## Optimizations and correctness arguments

The public signature and return contract are preserved. The implementation
changes dispatch and private data structures, adds no required dependency,
and does not introduce a public parallelism option.
([Implementation](../../scipy/sparse/csgraph/_shortest_path.pyx),
[queue header](../../scipy/sparse/csgraph/dijkstra_radix_heap.h))

The arguments below cover the combined robust candidate. Focused experiments
remain labeled by the intermediate revision they measured; their ratios must
not be multiplied together or attributed independently to the combined result.

### 1. FIFO traversal for exact unit weights

Explicit `unweighted=True` queries use breadth-first traversal. Unlimited
weighted queries also take this route when every stored weight is exactly
one. Automatic detection is restricted to unlimited queries because scanning
all edge weights can dominate a small bounded search.

All sources enter a FIFO queue at distance zero. Whenever an undiscovered
vertex is reached from a vertex at distance `d`, it is assigned distance
`d + 1` and marked before insertion. Queue layers therefore have nondecreasing
integer distance. Any hypothetical shorter path to a newly discovered vertex
would have a predecessor in an earlier layer, which would already have
discovered it. First discovery is consequently final.

Marking on insertion ensures every vertex appears at most once, including
with duplicate sources, duplicate edges, and cycles. An `N`-entry queue is
sufficient. Once all vertices have been discovered, their distances and
predecessors are already valid, so remaining adjacency scans can stop.
The traversal costs `O(N + E)` per source before accounting for output
initialization; early completion may scan substantially fewer than `E` arcs.

The supported index range makes these integer hop counts exactly representable
in binary64. No multiplication by an arbitrary constant weight is used:
replacing repeated floating addition by a multiplication could change rounding
and a finite-limit comparison. Fractional limits and NaN limits retain their
ordinary floating comparisons; a NaN limit suppresses relaxation. Undirected
queries scan both adjacency directions. Source ownership and predecessors are
written at discovery, and tie choices may differ while remaining valid.

### 2. Suppress duplicate weighted seeds

For public `min_only=True` calls, distances initially equal infinity. During
seed insertion, a source is assigned zero and inserted only if it has not
already been initialized. At that point no edges have been traversed, so a
zero source label identifies a previously inserted seed rather than a path
discovery. Removing duplicate initial entries cannot remove a distinct source
or change the minimum over the source set.

This avoids the old behavior in which equal-distance copies of the same
source repeatedly scan its adjacency list. It does not remove legitimate
decrease-key replacements for ordinary vertices. Johnson and Yen do not opt
into this initialization rule because their callers can preinitialize source
distances; their binary-heap behavior is retained.

### 3. Monotone radix queue and workspace reuse

For nonnegative finite binary64 values, unsigned bit representations have the
same order as numeric values. A radix queue groups keys by their highest bit
differing from the last extracted key. Bucket zero contains exactly that key.
When it is empty, the first nonempty bucket contains the global minimum.
Rebasing to that minimum and redistributing preserves queue order; each
redistributed entry moves to a lower bucket and can move at most 64 times.

Dijkstra supplies the monotonicity condition: a settled distance `d` relaxed
through a nonnegative weight produces a floating result at least `d`.
Rounding can make it equal but cannot make it smaller. NaN candidates fail the
comparison tests, and infinite candidates cannot strictly improve an
infinite label, so neither is inserted. Signed zero is normalized. Binary64
layout and representation checks guard the specialization; other layouts and
negative-weight cases use the binary heap. Johnson and Yen retain the binary
path because their internal labels and reweighting require separate care.

Changing extraction order among equal keys can change the chosen shortest-path
tree. It does not invalidate distances or predecessor chains under the stated
nonnegative assumptions. The implementation continues to reject stale queued
labels before scanning. Allocation-taking C++ operations translate exceptions
through Cython rather than relying on a nonthrowing declaration.

Independent source searches drain their queue, allowing storage and the
one-element source view to be reused. These arguments establish queue
correctness, not universally superior performance. The stage-5 version retained
the capacity of its 65 bucket vectors; the adversarial issue below exposed why
that policy needed an explicit bound.

#### Bounded retention and redistribution work

The subsequent queue releases a drained nonzero bucket when its capacity
exceeds `max(64, peak_size / bucket_count)`, where `peak_size` is the greatest
logical occupancy over the queue's lifetime. Every entry has already moved to
its correct destination before the empty allocation is released. This changes
storage ownership, not the multiset of queued keys or their order. With `B`
buckets and peak occupancy `Q`, the cached capacity of empty nonzero buckets
is at most `(B - 1) * max(64, floor(Q / B))`. Bucket zero, live entries, and
temporary redistribution space are separate. The bound is on retained slots,
not on exact process RSS or allocator behavior.

Each successful radix insertion grants 16 work credits; redistribution spends
one per moved entry. Credit addition saturates instead of overflowing. If the
next bucket exceeds the remaining credit, all remaining `(distance, vertex)`
pairs are decoded into an ordinary binary heap and every radix allocation is
released. The conversion preserves the complete multiset, and decoding is
exact. Both representations return a minimum, so Dijkstra's invariant survives
the transition. Binary mode persists for subsequent source rows in that call.

If `P` successful radix insertions precede fallback and `R` entries have been
redistributed, the rule gives `R <= 16 * P`. Saturation can only reduce the
available credit. Moving and heapifying `H` remaining entries costs `O(H)`;
later operations have ordinary binary-heap costs. This bounds repeated radix
work even for broad key ranges. It does not guarantee that every adversarial
call beats a binary heap.
([Adaptive design and evidence](experiments/radix-adaptive.md))

#### A 64-bit mask for nonempty buckets

Finite nonnegative binary64 keys, including normalized zero, have a clear
sign bit. Their XOR with the last key also has a clear sign bit. Therefore
only buckets 0 through 63 are needed. A 64-bit unsigned occupancy mask can
replace the linear search for the first nonempty bucket.

Insertion sets its destination bit after successful insertion. Redistribution
clears the drained source bit and marks all destination buckets. Destinations
are strictly lower than the source bucket. Popping the last entry from bucket
zero clears bit zero; binary migration clears the mask. When bucket zero is
empty but the queue is not, the mask is nonzero. For unsigned `m`, `m & -m`
isolates its lowest set bit, with unsigned negation defined modulo `2**64`.
The existing bit-index helper then selects exactly the bucket chosen by the
linear scan. Key selection, rebasing, fallback decisions, and returned
distances are unchanged. The retention threshold uses 64 buckets instead of
65, preserving its stated bound.
([Mask experiment and sanitizer evidence](experiments/radix-masked.md))

#### Earlier binary selection and native reuse

The robust checkpoint retains the 16-credit bound and capacity cap, adding
two earlier uses of the same binary migration. First, a queue whose lifetime
peak never exceeded four switches once at least 256 actual radix extractions
have completed, when the next rebase would be needed. Equal-distance entries
already in bucket zero do not force that migration. Second, two consecutive
rebases trigger migration if each moves at least 64 entries and leaves at
least seven eighths in one nonzero destination bucket. Any smaller or
adequately splitting rebase resets that streak. The threshold is computed as
`moved - moved/8`, avoiding an overflowing multiplication.

These are measured heuristics. A narrow prefix may later branch widely; no
future-topology prediction is assumed. When redistribution is inspected, the
first nonempty source bucket has no occupied lower buckets, so the observed
destination sizes count the entries moved by that rebase. Bucket zero is
excluded from the poor-split test because those entries have reached their
extraction key.

Both triggers preserve correctness through the existing multiset-preserving
migration and linear heapification. The poor-split trigger runs only after
the source bucket is cleared, preventing copied entries from being duplicated.
Migration remains in `top()`, which translates allocation exceptions through
Cython; `pop()` stays allocation-free and nonthrowing. Earlier migration can
only shorten the radix phase, so `R <= 16*P` remains valid.

Binary mode delegates `size`, `empty`, insertion, and extraction to the owned
binary heap. After an independent source row drains the queue, later rows can
borrow that member and invoke the native binary specialization directly.
The owning wrapper remains alive for the entire call, and its state queries
remain truthful while the member is borrowed. An exception leaves the whole
call rather than continuing a partially computed row. This removes redundant
wrapper work without changing entries or source initialization. The first
source and `min_only` retain their existing execution paths.
([Correctness argument and focused controls](experiments/robust.md))

### 4. Reuse rows within undirected zero-cost components

This route is limited to implicit all-pairs queries (`indices=None`,
`min_only=False`), undirected nonnegative weighted graphs, distance-only
output, and a nonnegative, non-NaN limit. It is disabled for unweighted mode
and does not rewrite Johnson's reweighted graph.

If vertices `u` and `v` are connected by zero-cost arcs, prepend a zero-cost
path from `u` to `v` to any path from `v` to a target. This creates a path from
`u` with the same cost. Interchanging `u` and `v` proves equality of their
distance rows. The argument also holds for the floating arithmetic used here:
the prepended additions leave the accumulator at zero, and the remaining
positive additions retain their original order. Each source can reproduce
the other's walk after a zero-cost prefix. Nonnegative floating addition is
monotone, so removing an unnecessary nonnegative cycle cannot increase the
accumulated result.

This does **not** justify reflecting a computed row into a column or imposing
floating symmetry.
For example, adding binary64 weights `2**53, 1, 1` in that order can give
`2**53`, while the reversed order gives `2**53 + 2`. The implementation only
copies already computed rows from the minimum-index representative, never
reverses a positive-weight path or replaces an edge sequence by a new summed
weight. A finite limit retains the same reachable-distance cutoff for every
source in the component. NaN limits are excluded explicitly.

If `C=1`, every pair has a zero-cost path and nonnegative weights rule out a
smaller distance, so filling the output with zeros is sufficient. The dense
return API still imposes an `O(N**2)` output cost.

#### Discover components without a transpose

The subsequent implementation uses a disjoint-set structure with union by
rank and path halving. It scans each original CSR arc and unions the endpoints
exactly when the stored weight equals zero. Because the query is undirected,
one stored zero arc permits traversal in either direction; a transpose is not
needed for this connectivity calculation. Zero-cost paths generate exactly
the equivalence classes formed by these unions.

After all unions, vertices are scanned in ascending order to assign the
minimum vertex index as each component's representative, independently of
which root union by rank selected. A representative row is consequently
computed before any later member copies it. Discovery uses `O(N)` scratch
and `O((N + E) * alpha(N))` disjoint-set work, including the edge scan, where
`alpha` is the inverse Ackermann factor. Queries resolved by components can
return before allocating a transpose.

#### A dense component graph only when its size is bounded

The measured robust checkpoint uses `C*C <= E`. The accepted active-scan
revision retains that bound for finite limits and uses `C*C <= 2*E` for
unlimited calls. A selected call allocates a dense `C`-by-`C` adjacency array.
Between two distinct components, it stores the minimum original
crossing-edge weight in either direction. Parallel arcs are alternatives, not
weights to sum. Internal positive arcs can be omitted because every pair of
vertices within that component is already connected at zero cost. NaNs and
infinities cannot improve the initially infinite component-edge value.

This compression preserves the floating computation as well as the real
shortest-path value. An original path maps to a component walk by deleting
zero-cost steps. Conversely, consecutive chosen crossing edges can be joined
inside a component by zero-cost paths. The positive-edge additions retain their
order. Replacing a parallel crossing edge by a smaller one cannot increase
any subsequent label, because nonnegative floating addition is monotone.
No positive path segments are summed into shortcut edges.

The component searches use ordinary Dijkstra with linear minimum selection,
not a Floyd-Warshall recurrence or a reflected triangular distance matrix.
Every representative row is computed independently, preserving addition order
and the finite-limit test. Component distances are expanded to the original
columns, then identical rows are copied for nonrepresentative sources.
Expanding a component distance to its destination vertices appends only
zero-cost steps; it does not reverse a positive-edge sequence.

The dense scratch is `O(C**2 + N)`. Adjacency uses at most `8*E` bytes for finite
limits and `16*E` bytes for the accepted unlimited policy, and at most the size
of one existing `N*N` output. Searching all components takes `O(C**3)` work, and
expansion takes `O(N**2)`. If the size test fails, the sparse implementation
still computes representative rows and reuses them without allocating this
dense adjacency. These guards avoid an unconditional dense graph expansion.
The active prefix contains every unsettled component once. Swapping its minimum
out shrinks subsequent scans; no later nonnegative extension can improve that
settled label. Every useful relaxation remains, including finite cutoffs and
floating-point addition order. The dedicated policy note records the exact
boundary regression, independent adverse controls, and memory tradeoff.
([Active policy and proof](experiments/component-policy.md),
[current component validation](results/component-policy-validation.json))

### 5. Transpose the validated CSR arrays directly

For undirected queries, the existing sequence constructs temporary CSC and
CSR objects, chooses index dtypes, converts, and then casts the transpose
indices again. The replacement calls the same sparse-tools conversion kernel
using the original arrays that were already validated and cast.

The kernel copies every stored arc into the transpose, retaining duplicates,
explicit zeros, and values; no arithmetic on edge weights is introduced.
Its wrapper accepts read-only inputs and handles strided inputs through its
normal contiguous conversion. Dedicated comparisons verified byte-identical
outputs and unchanged inputs in 18 cases. The committed dimension guard keeps
the original conversion when `N >= INT_MAX`, including the converter's final
loop increment beyond `N`.
([Transpose experiment and source references](experiments/transpose.md))

The preparation microbenchmark showed substantial small-input savings and no
material large-input timing change. Its estimated complete-call factors were
screening estimates only. The robust public-call table above measures the
combined implementation, rather than isolating this preparation change.

### 6. Explicit method-D dispatch without discarded validation

The explicit-D change keeps the initial PyData sparse
conversion in `shortest_path`, then calls `dijkstra` before the wrapper's
general validation step. `dijkstra` still validates and converts the graph,
checks source indices and limits, and emits its documented warnings. The
`auto`, Floyd-Warshall, Bellman-Ford, and Johnson routes retain their existing
dispatch and validation flow. `overwrite` remains relevant to Floyd-Warshall,
not to method D.

Previously, explicit method D validated and, by default, copied the graph,
discarded that result, and validated the original graph again inside Dijkstra.
Removing the discarded result does not change the graph traversed or the
requested output options. It must preserve errors, documented warnings, and
no-input-mutation behavior. It need not preserve a duplicated warning caused
solely by converting and discarding the same complex-valued input twice;
exact warning-count parity is not asserted here.

The short diagnostic recorded two validator calls and one CSR copy per tiny
density query. Direct Dijkstra and explicit method-D wrapper calls produced
identical distances on that input. Their observed 20.32 versus 41.52
microsecond diagnostic medians identify an opportunity, not an integrated
twofold performance claim. The fixed-suite robust result measures the
combined implementation with the dispatch change present.
([Diagnostic and limitations](experiments/small-case-profile.md))

### 7. Independent source rows on undirected forests

When a connected component is a tree, each pair of vertices has one simple
path. A priority queue is unnecessary for independent distance rows once the
tree structure is known. The implementation takes this route only for
undirected, nonnegative, non-unit-weight queries with an infinite limit,
at least two requested source rows, `min_only=False`, `nnz <= 2*N`, and
`N <= INT_MAX`. It preserves the existing zero-component route when an
implicit all-pairs query already has fewer than `N` zero-cost components.
The density guard limits speculative preprocessing, while the integer guard
ensures that component range offsets fit the internal index type.

#### Establish the forest before changing outputs

A traversal shared by all source rows constructs a parent array, one weight
per tree edge, and a parent-before-child order. It scans only components that
contain a requested source, using both the original CSR and its transpose to
implement undirected edges. Repeated sources do not repeat discovery of the
same component. Each discovered component occupies a contiguous range in the
order array; its vertices record that range's start and end offsets.

Parallel entries and opposite-direction entries between a parent and child
update the stored tree-edge weight to their minimum. Self-loops are ignored:
adding a nonnegative loop cannot improve a distance. NaN and positive-infinite
edges are also ignored because they cannot satisfy the strict improvement
test used by the ordinary Dijkstra implementation. Finite zero-weight edges
remain valid tree edges. The dispatch guard excludes negative weights before
this reasoning is applied.

An edge between two already discovered vertices that are neither parent nor
child proves that a queried component contains a cycle. The helper then
returns failure before touching any distance or predecessor row, and the
ordinary shortest-path path computes the complete result. Cycles in a
component containing no queried source are irrelevant because that component
is unreachable from every source. This distinction avoids rejecting useful
forest queries merely because an unrelated component has a cycle.

#### Two passes preserve path order and floating-point behavior

For each source, the output row starts at infinity except for its zero
diagonal entry. A pass over the component's order in reverse propagates the
source distance through its ancestors. A forward pass then propagates those
distances into descendant branches. Parent-before-child order is sufficient
for these passes; a special depth-first ordering is not required.

For a target in another branch, the additions follow the source-to-ancestor
path and then the ancestor-to-target path. This is precisely the order of
edges along the unique source-to-target path. The algorithm does not compute
root distances and subtract them, reverse a previously computed sum, or
multiply a hop count by an arbitrary weight. Each successful relaxation uses
the same double-precision `distance + edge_weight` operation as Dijkstra.

Deleting a detour from a nonnegative walk cannot increase its computed value:
each addition of a nonnegative finite weight is monotone in the accumulated
distance, and inserting extra such additions cannot lower that distance.
Therefore the simple tree path attains the shortest value even under the
existing sequential floating-point arithmetic. Choosing the minimum parallel
edge is valid for the same monotonicity reason. Overflow remains infinity
and cannot create a finite downstream distance. Strict improvements alone
update predecessor entries, so they point toward the source on its unique
path, while the source and unreachable vertices retain the null sentinel.
The proof allows ties between duplicate edges without requiring one specific
equal-cost predecessor choice in the general fallback.

If `V_Q` and `E_Q` are the vertices and stored edges in source-queried
components, successful discovery costs `O(N + V_Q + E_Q + k)` including workspace
initialization. The two passes for source `s` cost `O(|C_s|)`, where `C_s` is
its component. Auxiliary memory is `O(N)`. The public dense output still
requires `O(k*N)` initialization and space for `k` rows. Restricting each pair
of passes to its component range prevents an avoidable full-graph scan for
every source in a collection of small trees.

The focused prototype measured 4.590x and 9.127x incremental improvements for
the original independent-source star cases of sizes 300 and 900, compared
with the preceding component revision, not with official SciPy. Sixteen-source
chains of 10,000 and 100,000 vertices measured 5.719x and 6.233x. Collections
of small trees measured 0.997x to 1.166x, while independent-source cycle
controls measured 0.961x and 1.012x. These eight-sample, 0.025-second-target
experiments on CPU 4 identify both the opportunity and rejection overhead;
they do not replace the complete 76-case comparison. The focused verification
record contains 417 queries over 200 forest graphs and four cycle graphs,
including 67 strided/read-only forest inputs, plus all-pairs and four new ASV
input checks. It identifies the prototype snapshot separately from stage-9
integration.
([Forest proof and reproduction](experiments/forest.md),
[forest experiment](experiments/forest-components.json),
[focused verification](experiments/forest-components-final-verification.json))

An earlier broad forest prototype also changed `min_only`. Its modest star
gains of 1.090x and 1.208x accompanied cycle-control ratios of 0.769x and
0.768x. That dispatch was rejected; the integrated version keeps `min_only`
on its existing path. The rejected prototype and its raw measurements remain
available in the experiment record.

### 8. Normalize explicit sources with a full-loop integer reduction

The existing C-order int32 source copy, coercion, shape handling, and source
order are retained. For `0 <= N <= INT_MAX`, adding N to a negative int32
value stays between `-2**31` and `N-1`, so it cannot overflow. The helper writes
each normalized value into that owned copy and ORs together the lower/upper
bounds checks. The flag is nonzero exactly when the previous NumPy reductions
would reject the input. An invalid value cannot be hidden by a later valid
one, and no write reaches the user's array.

The full-loop reduction permits compiler vectorization while avoiding temporary
Boolean masks. It uses O(S) work and constant additional scratch beyond the
unchanged source copy, for S sources. The loop releases the GIL. Dimensions
above INT_MAX retain the original NumPy normalization and error behavior.
The first early-exit scalar prototype was rejected after its million-positive-
source control regressed; the accepted reduction passes that control and the
mixed-sign control. Focused validation covers 384 public calls and 161
normalization boundary cases, with six new public strided/read-only error
regressions in the integrated suite.
([Proof, rejected variant, and all timings](experiments/index-normalization.md),
[integrated validation](results/active-index-validation.json))

### 9. Fill distance storage only when a route needs infinity

Independent-row output is allocated with `np.empty`. A one-component shortcut
fills every element with zero. The dense solver writes every column of each
representative row from an initialized component-distance vector, then copies
only a smaller-index representative that is already complete. Induction over
row indices therefore excludes any uninitialized output read on those routes.

All remaining independent-row routes perform the common infinity fill before
their first distance read. This includes rejected component guards, directed
and explicit-source calls, predecessors, finite limits, and NaN limits.
`min_only` retains its existing initialization. An exception returns no partial
result, and empty outputs contain no elements to initialize. No arithmetic,
comparison, shape, or predecessor behavior changes.

This removes one complete N-by-N output write where the component result
overwrites it anyway. Output storage and the final N-squared writes remain
necessary. Focused controls use outputs up to 128 MiB and include unreachable
components, finite bridges, reused allocator memory, and other query modes.
([Proof, 1,361 checks, and all 16 timings](experiments/output-initialization.md))

## Correctness and validation evidence

The robust validation snapshot recorded **1,615 passing csgraph tests and 58
skips**. The skips are attributed to the unavailable optional `pydata/sparse`
dependency. The pytest run compiled or copied unmodified csgraph extensions
and relevant Python support modules from the pinned source; installed SciPy
still supplied sparse containers and other dependencies. The exact tested
candidate binary is used in the completed robust measurements.
([Validation manifest](results/robust-validation.json),
[test output](results/robust-csgraph-tests.txt))

The differential driver recorded **6,000 passing cases**, including **1,200
zero-component cases and 800 forest cases**. It compared exact distances with
the baseline, checked predecessor chains and source ownership, and exercised
raw duplicate CSR, CSC, COO, dense and masked input, strided read-only arrays,
nonfinite and subnormal weights, overflow, exact and adjacent-to-unit weights,
source-shape variants, duplicate and empty sources, both directions, both
weighted modes, both `min_only` modes, and finite, fractional, infinite, and
NaN limits. Zero-component cases included interleaved and isolated components,
parallel entries, and broad-exponent bridges. Forest cases included queried
and unrelated cycles, asymmetric parallel edges, self-loops, nonfinite
bridges, and source-order sums with subnormal and overflow weights. The fuzz
run used installed SciPy 1.17.0 support modules, as distinguished in the
manifest.
([Fuzz report](results/robust-fuzz.json), [driver](fuzz.py))

The robust queue header passed AddressSanitizer and UndefinedBehaviorSanitizer
stress runs with **262,116 extractions and 53 queue-reuse runs** in each of the
native and forced portable bucket-index implementations. The target header
hash matches the measured header; instrumentation hashes are recorded
separately. An independent binary heap checked minima, vertex associations,
size, duplicates, and missing entries. New assertions exercise the exact
256-pop trigger, the second poor rebase while credit remains, persistence
across sources, exclusion of bucket-zero clusters, earlier wide-frontier
observations, and truthful operations while borrowing the native heap.

LeakSanitizer was attempted again after the runtime restart and reported its
ptrace limitation. The successful recorded run explicitly disabled leak
detection. This tested the queue header, not a sanitizer build of the entire
Cython extension; the portable mode is not a Windows/MSVC or 32-bit result.
([Matched sanitizer record](experiments/robust-sanitizers.json),
[leak-check diagnostic](experiments/robust-leak-check.txt),
[interpretation and reproduction](experiments/robust.md))

Historical validation remains separate: stage 5 recorded 1,495 passing tests,
58 skips, and 5,200 differential cases; bounded-queue integration recorded
1,496 passing tests and 58 skips; the component revision recorded 1,508 and
58; and stage 9 recorded 1,614 and 58 plus 6,000 differential cases. These
counts identify separate snapshots and must not be added to the current gate.
([Stage-5 validation](results/final-validation.json),
[bounded validation](results/bounded-validation.json),
[component validation](results/components-validation.json),
[stage-9 validation](results/release-validation.json))

All 76 robust benchmark cases, all raw medians and ratios, the original
benchmark class ASTs, matched test/fuzz binaries, and preservation of the
historical release result are checked in a separate verification record.
([Verification](results/robust-benchmark-verification.json))

## Radix regression, bounded correction, and rejected optimization

### The historical adversary and its correction

After the broad suite completed, a graph with 100,062 vertices, 100,061 stored
edges, 100,000 dominant equal keys, and 61 prefix keys exposed retained bucket
capacity and repeated redistribution. The recorded uncapped candidate had a
median incremental RSS increase of **98.49 MiB**, compared with **2.92 MiB**
for the baseline. Diagnostic fresh-process single-call medians were 95.9 ms
and 22.5 ms respectively. Those times are not calibrated ASV measurements and
must not be mixed into the primary aggregate; the large memory difference and
clear slowdown nevertheless identify a concrete defect in the performance
design. Compared graph/result hashes match.
([Raw adversarial records](experiments/radix-adversarial-uncapped.json))

Earlier ordinary-workload memory measurements showed much smaller differences.
They did not bound the worst case. The later capacity cap and adaptive16
fallback address the two mechanisms separately. In the adaptive experiment,
single-source adversarial incremental RSS was 5.29 MiB versus 2.91 MiB for the
binary baseline; the 16-source figures were 16.67 and 15.40 MiB. Diagnostic
single-call medians were 22.2 versus 15.9 ms for one source and 212.0 versus
199.3 ms for 16 sources. The correction substantially reduces the memory
blowup, but the diagnostic still shows an adversarial time cost. These are
fresh-process observations, not calibrated primary results.
([Adaptive records](experiments/radix-adaptive.json),
[interpretation](experiments/radix-adaptive.md))

The additional mask experiment compared nine normal weighted workloads
against the capped adaptive16 queue, keeping the rest of the extension
unchanged. It recorded 1.151x to 1.291x speedups, with geometric mean 1.208x,
using six alternating samples and a 25 ms calibration target. These ratios
are relative to adaptive16, not upstream SciPy. They cannot be multiplied into
the historical primary statistic. The new `DijkstraWideKeys` single- and
multiple-source cases keep the discovered adversary in the complete benchmark
suite.
([Mask samples](experiments/radix-masked.json),
[benchmark source](../benchmarks/sparse_csgraph_dijkstra.py))

The later robustness study freshly rebuilt upstream, stage 9, and the robust
candidate on the AMD host. Its 14 focused cases found that the nine normal
weighted workloads retained a 1.775x geometric mean over upstream and ran at
0.993 times the rebuilt stage-9 reference's speed. The wide-key single-source
case and cycle improved relative to that reference, while the directed chain
and wide-key multiple-source controls remained slower than upstream. A
512-vertex narrow prefix followed by a large star demonstrates the cost of
persistent early fallback: it returned to approximately upstream speed but
lost the stage-9 queue's later radix advantage. These focused observations
complement the complete 76-case result; they are not blended into its aggregate.
([Fresh robustness study](experiments/robust.md),
[raw focused samples](experiments/robust-focused.json))

### Unconditional combined weight classification was rejected

A combined Cython/C++ scan computing negativity and exact-unit status passed
semantic checks and was faster on tiny inputs and large unit arrays. It
regressed large general-weight and negative-only scans. For example, the
C++ variant took 43,745.7 microseconds versus 30,721.0 microseconds for the
existing path on 40 million random nonnegative values with unit checking,
giving a 0.70x speedup. A 40-million-entry negative-only check similarly
measured 0.73x. These are classifier-only timings, not public Dijkstra
speedups. The unconditional combined classifier was not integrated.
([Experiment and decision](experiments/weight-classification.md))

## Separate dense crossover investigation

A completed 47-case isolated experiment compares heap searches, the existing
dense scan, and an active-vertex dense scan against a freshly rebuilt stage-9
reference on AMD. It preserves all original primary inputs and all slower
controls. Its forced algorithm switches are experimental and are not part of
the measured robust checkpoint or proposed public API.

The controls reject a broad density threshold based only on `O(E)` scratch.
For example, at 1,024 strictly positive vertices and density 0.125, active
dense scanning takes 1,112.496 ms versus 583.185 ms for heap searches. At 384
vertices, density 0.125, and limit 0.5, it takes 6.786 ms versus 1.617 ms.
Disconnected and duplicate-heavy controls also expose unfavorable crossovers.
These observations rule out adopting factors 4, 8, or 16 solely to improve
selected primary cases.

The accepted policy narrows selection to `C*C <= 2*E` for unlimited calls while
retaining `C*C <= E` for finite limits, and uses an active set that skips settled
components. It passes a separate 54-case paired comparison against the robust
queue, then the 1,618-test and 6,000-case integrated gate. The current report's
24-case table and 76-case aggregate still describe the preceding robust
checkpoint; a complete matched 88-case run is pending. The original crossover
record preserves its 2,190 exact comparisons, all 47 timings, hashes,
environment, and reproduction commands.
([Dense crossover and controls](experiments/dense-crossover.md),
[raw observations](experiments/dense-crossover.json),
[correctness record](experiments/dense-crossover-correctness.json),
[accepted policy](experiments/component-policy.md))

## Build, platform, and submission limitations

The measured and tested builds are focused source builds using installed
SciPy support outside csgraph. They are not a complete Meson build of SciPy.
The focused test runner bypasses root pytest plugin configuration; optional
dependency coverage is incomplete. No Windows/MSVC, macOS, ARM, 32-bit,
free-threaded Python, or full-extension sanitizer result is claimed.
Releasing the GIL and a read-only concurrency regression test do not substitute
for those platform checks.

The original benchmark classes remain unchanged, but the added cases are
synthetic and cannot represent every graph family or weight distribution.
The discovered radix failure is direct evidence of that limit. Speedups depend
on structure, density, sources, limits, output options, and machine behavior.

The robust checkpoint has a frozen source snapshot, matching test and
differential manifests, a matching sanitized queue header, and a complete
76-case measurement against the same compiled extension. That establishes
its recorded result, not production readiness on untested platforms or
achievement of the unmet 10x primary target. The three slower additional
medians remain visible. Any further accepted dense-scan or loop change must
receive its own matched correctness and performance evidence.

This report is engineering evidence, not an upstream pull-request description.
SciPy's AI policy requires a human to understand and review the contribution,
submit it themselves, provide the required AI disclosure, and write their own
communication with maintainers. No upstream acceptance or submission is
claimed. ([Repository AI policy](../../doc/source/dev/conduct/ai_policy.rst))
