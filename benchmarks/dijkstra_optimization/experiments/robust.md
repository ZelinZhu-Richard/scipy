# Radix robustness correction

## Scope and decision

The complete release benchmark exposed wide-key and narrow-frontier regressions.
The correction adds two earlier uses of the existing binary fallback and removes
its redundant wrapper work on subsequent source rows. It changes the internal
queue and Cython specialization only; the public API is unchanged.

All measurements in this note were made after the runtime restart, using fresh
matched builds. The earlier release evidence remains unchanged. Unpreserved
prototype timings from before the restart are not used here.

The measured core hashes are:

- `_shortest_path.pyx`:
  `c488b21c6be090e6ffa2d61d7e0ca8fa3df595f079cd65d19ffdd768d527c5cd`.
- `dijkstra_radix_heap.h`:
  `ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede`.

## Earlier binary selection

The first condition is a persistently small queue: its peak size has never
exceeded four and at least 256 actual radix extractions have completed. The
counter is updated by `pop()`, but checked by `top()` only when another bucket
rebase is needed. A sequence already at its final equal-distance bucket does
not need to migrate for this condition alone.

The second condition is two consecutive poorly splitting rebases. Each must
move at least 64 entries and leave at least 7/8 of those entries in one nonzero
destination bucket. A smaller or adequately splitting rebase resets the streak.
Bucket zero is excluded because its entries have reached their extraction key.
The implementation compares against `moved - moved/8`, equal to
ceil(7*moved/8), without an overflowing multiplication.

The source is the first nonempty radix bucket, so every lower bucket is empty
before redistribution. Destination sizes therefore count exactly the entries
moved in this rebase. The extra inspection scans occupied destination-mask bits
only for source buckets containing at least 64 entries. It adds no per-entry
counter to redistribution.

These are measured selection heuristics, not predictions of future topology.
The delayed-branch control below exposes their limitation explicitly: a long
narrow prefix can be followed by a large frontier.

## Correctness and exception handling

Both queues return an entry of globally minimum distance. Migration copies each
live `(distance, vertex)` pair exactly once into a vector and performs linear
binary heapification. For the poorly splitting condition, migration occurs
after the redistributed source bucket is cleared; this prevents duplicate
entries. All remaining buckets together still contain the original live
multiset. Strict relaxation and obsolete-entry rejection are unchanged.
Consequently queue selection preserves Dijkstra's distances and valid
predecessors. Equal-distance tie order may change, as already allowed by the API.

Migration allocates and stays inside `top()`, whose Cython declaration translates
C++ exceptions. `pop()` remains allocation-free and `noexcept`; it only removes
an entry and updates the narrow counter. The binary choice persists across
source rows in the same call.

In binary mode, `size()` and `empty()` query the native heap, and binary push/pop
return without modifying radix counters. Migration resets the radix-only size.
The wrapper therefore remains truthful even while its native heap is accessed
directly. The `binary_mode()` and `binary_heap()` accessors are `noexcept`.

Each successful independent source search drains its queue. Once fallback has
been selected, the fused multi-row runner invokes the native binary specialization
for later rows using the same owned heap. The reference remains valid for the
whole call; it refers to a member of the still-live radix wrapper. Exceptions
propagate out of the whole search and destroy its heap rather than continuing
with a partially completed row. The first source and `min_only` retain their
existing execution paths.

The 16-credit-per-successful-push budget and retained-capacity cap remain in
force. Thus radix redistribution before migration is still bounded by 16 times
the number of successful radix pushes, and empty radix buckets cannot retain a
full queue allocation at every level. The new conditions do not claim a stronger
general complexity bound. After migration, the usual binary-heap complexity
and storage bounds apply.

## Fresh focused measurements

`robust-focused.json` records source/header/binary hashes, build configurations,
graph hashes, calibration counts, and all raw samples. The driver verifies that
upstream, frozen release, and robust builds have identical configurations.
Each output is compared exactly with upstream before timing.

The run used CPU 2, six rotating samples per implementation and case, a 25 ms
minimum calibration target, and disabled garbage collection during timing.
The table reports median milliseconds per public call. Graphs have approximately
100,000 vertices. Multiple-source cases contain 16 source rows in one call.

| Case | Upstream ms | Release ms | Robust ms | Upstream / robust |
| --- | ---: | ---: | ---: | ---: |
| Wide keys, single source | 6.777 | 10.384 | 6.723 | 1.008 |
| Wide keys, 16 rows | 112.397 | 116.350 | 120.991 | 0.929 |
| Undirected cycle, 16 rows | 33.962 | 49.593 | 40.406 | 0.841 |
| Directed chain, single source | 1.944 | 2.292 | 2.229 | 0.872 |
| Random, single source | 30.447 | 18.330 | 20.777 | 1.465 |
| Random, 16 rows | 493.492 | 315.698 | 311.377 | 1.585 |
| Random, minimum of 16 sources | 32.562 | 24.009 | 20.788 | 1.566 |
| Grid, single source | 10.756 | 7.505 | 7.623 | 1.411 |
| Grid, 16 rows | 201.471 | 144.233 | 146.793 | 1.372 |
| Grid, minimum of 16 sources | 13.622 | 9.048 | 9.028 | 1.509 |
| Star, single source | 15.342 | 5.943 | 6.111 | 2.510 |
| Star, 16 rows | 257.006 | 100.265 | 102.576 | 2.506 |
| Star, minimum of 16 sources | 15.856 | 6.008 | 6.067 | 2.613 |
| Delayed branch, single source | 15.078 | 5.146 | 15.179 | 0.993 |

The nine normal weighted cases retain a 1.775 geometric-mean speedup over
upstream and run at 0.993 times the frozen release's speed. The change improves
the wide-key single-source and cycle regressions, but does not eliminate every
regression: wide16, cycle16, and the directed chain remain slower than upstream.
Wide16 is also slower than the frozen release in this run. These results do not
justify a universal no-regression claim.

The delayed-branch graph has a 512-vertex narrow prefix followed by a large
star. It returns to approximately upstream speed but loses the release queue's
later radix advantage. This observed cost of persistent fallback is part of
the evidence. A matched final integrated benchmark remains necessary; these
focused timings are not a substitute for the primary suite.

## Validation

`robust-sanitizers.json` records native and forced-portable AddressSanitizer and
UndefinedBehaviorSanitizer runs. Each passed 262,116 extractions across 53 queue
runs, with no diagnostics. New assertions verify the exact 256-pop timing,
migration on the second poor rebase while budget credit remains, persistence
across sources, exclusion of equal-key bucket-zero clusters, retention of an
earlier wide-frontier observation, and truthful size/minimum/empty behavior
while borrowing the native heap. An independent binary-heap oracle checks all
normal extraction, vertex-association, size, duplicate, and missing-entry
invariants.

LeakSanitizer was attempted again in the restored runtime. Queue assertions
passed, but LeakSanitizer reported its ptrace limitation. The exact diagnostic
is preserved in `robust-leak-check.txt`; the recorded successful sanitizer run
explicitly disables leak detection. The portable mode tests bucket indexing on
the host compiler, not MSVC or a 32-bit target.

The fresh integrated gate also passed 1,615 csgraph tests with 58 optional skips
and 6,000 differential cases. Evidence is in `../results/robust-validation.json`,
`robust-csgraph-tests.txt`, and `robust-fuzz.json`. The added directed-chain
regression triggers migration in its first source row, then checks exact
distances and predecessors for a terminal source, a partial traversal, and a
repeated full traversal through the native binary specialization.

## Reproduction

Create an isolated reference build at commit
`5e62c063689f1cfdd07268d6721a0c591d4391c5` using `build.py --only both` with its
pinned upstream baseline. Build the robustness checkout with the same Python,
compiler, and dependency environment. The helper reads the frozen reference
metadata and verifies its snapshots before building a separately named candidate.

```bash
python benchmarks/dijkstra_optimization/experiments/build_robust_radix.py \
  --reference-build-dir /absolute/path/to/builds-release-restored \
  --build-dir /absolute/path/to/builds-focused-robust --cpu 4
python benchmarks/dijkstra_optimization/experiments/measure_robust_radix.py \
  --reference-build-dir /absolute/path/to/builds-release-restored \
  --robust-build-dir /absolute/path/to/builds-focused-robust \
  --output /absolute/path/to/robust-focused.json --cpu 2
python benchmarks/dijkstra_optimization/experiments/run_radix_sanitizers.py \
  --build-dir /absolute/path/to/robust-sanitizers \
  --output /absolute/path/to/robust-sanitizers.json \
  --expect-binary-row-bypass --cpu 4
```

The build helper accepts `--source-dir` for a frozen candidate csgraph directory
or candidate-source snapshot. Choose available CPUs. Add `--no-leak-detection`
only when the sanitizer environment requires it.
