# Bounded redistribution work with binary fallback

**Recommendation: retain the capacity cap and use a redistribution budget of
16 entries per successful insertion.** Budget eight reduces the adversarial
single-source cost further but removes most of the normal weighted speedup.

The proposed production-header patch is `radix-capped-adaptive16.patch`. It
combines bounded empty-bucket retention with the adaptive queue. The header
grows from 137 to 189 lines; the public and Cython queue interfaces are unchanged.

## Mechanism and correctness

Each successful radix insertion grants 16 work credits. Redistribution spends
one credit per entry moved, not one per bucket event. Credit addition saturates
at `size_t` maximum, preventing arithmetic overflow. If the next bucket does
not fit the remaining credit, the queue copies every remaining entry into a
vector, moves that vector into `std::priority_queue` for linear-time heapify,
and releases all radix bucket allocations. Binary mode persists when the
queue is emptied and reused for subsequent source rows in the same call.

The transition preserves the complete multiset of `(distance, vertex)` pairs.
Decoding a finite nonnegative binary64 key is exact. Both queue representations
return a minimum distance, so the existing strict relaxation and stale-entry
checks preserve Dijkstra's invariant. Equal-distance extraction order may
change, which the public API permits. No tentative distances or predecessor
records are recomputed during conversion.

Let `P` be successful radix insertions and `R` the total entries redistributed
before fallback. The credit rule ensures `R <= 16*P`; saturation can only cause
an earlier fallback. If `H` entries remain at conversion, migration and heapify
cost `O(H)`. Later operations use the ordinary binary heap. This bound applies
across all source queries sharing the queue. The capacity cap separately bounds
cached empty buckets, and migration temporarily requires another `O(H)` vector.

## Reproduce

First build the capped prototype as described in `radix-adversarial.md`, then:

```bash
python benchmarks/dijkstra_optimization/experiments/build_adaptive_radix.py \
  --source-build-dir /absolute/path/to/capped-build \
  --build-dir /absolute/path/to/adaptive-build --cpu 2
python benchmarks/dijkstra_optimization/experiments/measure_adaptive_radix.py \
  --baseline-build-dir /absolute/path/to/uncapped-build \
  --capped-build-dir /absolute/path/to/capped-build \
  --adaptive-build-dir /absolute/path/to/adaptive-build \
  --output benchmarks/dijkstra_optimization/experiments/radix-adaptive.json \
  --cpu 2
```

The report checks binary hashes and matching recorded build configurations.
All variants produce identical result hashes. These measurements are three
fresh-process calls per variant and workload, rotated in order. They are
diagnostic single-call timings, not calibrated ASV results.

## Results

| Workload | Binary baseline | Capped radix | Budget 8 | Budget 16 |
| --- | ---: | ---: | ---: | ---: |
| Adversarial star, one source | 15.9 ms | 36.6 ms | 17.3 ms | 22.2 ms |
| Adversarial star, 16 sources in one call | 199.3 ms | 531.2 ms | 226.1 ms | 212.0 ms |
| Random graph, 16 sources in one call | 726.8 ms | 435.0 ms | 700.8 ms | 458.8 ms |

Budget 16 preserves approximately 1.58x the binary baseline's throughput on the
normal random case in this experiment. The adversarial single-source case is
still approximately 1.4x slower than binary, but no longer pays for every radix
level. Its 16-source diagnostic time is within approximately 6% of binary.

Observed incremental resident memory for budget 16 was 5.29 MiB for the
single-source adversary, 16.67 MiB for the 16-source adversary, and 15.84 MiB for
the normal 16-source graph. Corresponding binary values were 2.91, 15.40, and
15.47 MiB. The uncapped queue's approximately 98 MiB single-source increase is
therefore avoided. Resident-memory accounting and allocator limitations are
documented in the preceding experiment.

## Validation

The isolated budget-16 module passed 320 public-API differential cases with
exact baseline distances and independently checked predecessor/source
invariants. Thirty negative DAG cases matched baseline distances and
predecessors exactly, exercising binary-only dispatch. Both newly added
`DijkstraWideKeys` ASV workloads returned their exact direct-edge distances.
The two original primary benchmark classes remain AST-identical to the pinned
upstream version.

The reusable sanitizer runner now supports an explicit fallback assertion:

```bash
python benchmarks/dijkstra_optimization/experiments/run_radix_sanitizers.py \
  --header /absolute/path/to/adaptive-build/16/dijkstra_radix_heap.h \
  --build-dir /absolute/path/to/adaptive-sanitizers \
  --output benchmarks/dijkstra_optimization/experiments/radix-adaptive16-sanitizers.json \
  --cpu 6 --no-leak-detection --expect-fallback
```

It injects a nonmutating state accessor only into isolated test header copies.
Assertions verify that the prefix adversary triggers binary fallback and that
binary mode persists when the next source begins. Native and forced-portable
bucket indexing each passed 248,478 extractions and 46 reused-queue runs under
AddressSanitizer and UndefinedBehaviorSanitizer, with no diagnostics. Leak
checking is explicitly disabled for the traced execution environment. The
accessor is absent from the proposed production header.
