# Radix retained-capacity adversary and bounded retention

**Finding:** retaining every emptied bucket can multiply radix queue memory by
almost the number of bucket levels. The proposed cap reduces the observed
public-API memory blowup, while the underlying wide-key workload remains slower
than a binary heap.

## Reproducer

Let `B = 0x7fefffffffffffff`, the unsigned binary64 encoding of the largest
finite double. Construct a directed star with 100,000 edges of that weight,
plus one edge for each distinct proper high-bit prefix of `B`:

```python
prefixes = sorted({B & ~((1 << bit) - 1) for bit in range(62, 0, -1)})
```

There are 61 such prefixes. The star has 100,062 vertices and 100,061 edges.
All edge weights are finite and nonnegative. Each prefix minimum moves the
100,000-entry maximum-weight cluster to a lower radix bucket. The previous
bucket's `clear()` destroys entries but keeps its capacity. Approximately 63
vectors can retain large allocations; uncommitted spare capacity explains why
resident memory is smaller than total reserved vector capacity.

Every returned leaf distance is exactly its incident edge weight, giving an
independent correctness oracle without another shortest-path implementation.

## Proposed correction

The isolated header adds `peak_size_`, the greatest logical queue occupancy
observed during the lifetime of the queue, including reuse across source rows.
After a nonzero bucket has been fully redistributed and cleared, it releases
that bucket's allocation if its capacity exceeds:

```cpp
std::max<std::size_t>(64, peak_size_ / buckets_.size())
```

Small allocations remain cached. Bucket zero keeps its storage, avoiding an
allocation per minimum extraction.

This changes ownership of empty storage only. Every entry has already been
copied to its correct destination before the source allocation is released.
It cannot change distances, predecessor decisions, source ownership, or queue
order. An empty nonzero bucket now retains at most
`max(64, peak_size_/65)` slots. Summing over at most 64 such buckets bounds
cached empty storage by `O(peak_size_ + 64**2)`. Live vectors, transient
redistribution storage, and bucket zero add the ordinary linear queue-storage
term under the standard library's geometric vector growth.

The cap does not remove the radix algorithm's possible repeated redistribution
across a broad key range. No hybrid queue fallback is included in this proposal.

## Reproduce

Use a build directory containing the comparable baseline and **uncapped** radix
extension snapshots. The capped builder verifies matching compiler, Python,
NumPy, SciPy support, Cython, build flags, and environment settings. It copies
the complete candidate source snapshot and changes only the isolated header.

To obtain that historical snapshot without modifying the current checkout:

```bash
git worktree add --detach /absolute/path/to/uncapped-source \
  75929f41319e7fb1aa70515e70afd41b050b36f5
python /absolute/path/to/uncapped-source/benchmarks/dijkstra_optimization/build.py \
  --build-dir /absolute/path/to/uncapped-build --only both
```

```bash
python benchmarks/dijkstra_optimization/experiments/build_capped_radix.py \
  --source-build-dir /absolute/path/to/uncapped-build \
  --build-dir /absolute/path/to/capped-build --cpu 2
python benchmarks/dijkstra_optimization/experiments/radix_adversarial.py \
  --build-dir /absolute/path/to/uncapped-build \
  --capped-build-dir /absolute/path/to/capped-build \
  --output benchmarks/dijkstra_optimization/experiments/radix-adversarial-capped.json \
  --include-multisource --cpu 2
```

The original uncapped header is present in repository history. Applying the
builder to an already capped snapshot is not the intended experiment.

The report contains three independent process samples for each variant and
workload, rotated in order. Linux peak RSS is reset after constructing inputs;
resident snapshots use `smaps_rollup`. Outputs stay live during memory capture.
Graph and result hashes must match across variants. Memory includes Python,
libraries, graph/output arrays, and allocator effects.

## Results

Medians from 27 fresh processes, with CPU 2 affinity:

| Workload | Variant | Total peak MiB | Increase after setup MiB | Diagnostic call time |
| --- | --- | ---: | ---: | ---: |
| Adversarial star, one source | Binary baseline | 53.78 | 2.93 | 14.3 ms |
| Adversarial star, one source | Uncapped radix | 148.56 | 98.49 | 115.8 ms |
| Adversarial star, one source | Capped radix | 56.25 | 5.14 | 37.5 ms |
| Adversarial star, 16 sources in one call | Binary baseline | 66.24 | 15.40 | 198.9 ms |
| Adversarial star, 16 sources in one call | Uncapped radix | 160.73 | 109.87 | 462.2 ms |
| Adversarial star, 16 sources in one call | Capped radix | 69.21 | 18.06 | 533.5 ms |
| Random graph, 16 sources in one call | Binary baseline | 74.78 | 15.47 | 729.9 ms |
| Random graph, 16 sources in one call | Uncapped radix | 78.09 | 18.98 | 390.4 ms |
| Random graph, 16 sources in one call | Capped radix | 74.78 | 15.95 | 453.9 ms |

The adversarial 16-source call repeats source zero deliberately, exercising
queue storage reuse while producing 16 independently computed output rows.
The random graph has 100,000 vertices, degree eight, continuous weights, and
16 distinct sources. This directly covers the one-call reuse case omitted by
the earlier 16-successive-call memory experiment.

The cap removes most of the adversarial resident-memory increase. It also
reduces memory on the random 16-source case, at an observed time cost relative
to the uncapped radix queue. Timings here are single fresh-process calls,
recorded for diagnosis; they are not calibrated ASV measurements and should
not be used as a broad speedup claim. Earlier diagnostic samples varied
substantially in timing while reproducing the memory blowup.

## Sanitizers

The isolated capped header can be tested without modifying production code:

```bash
python benchmarks/dijkstra_optimization/experiments/run_radix_sanitizers.py \
  --header /absolute/path/to/capped-build/dijkstra_radix_heap.h \
  --build-dir /absolute/path/to/capped-sanitizers \
  --output benchmarks/dijkstra_optimization/experiments/radix-capped-sanitizers.json \
  --cpu 6 --no-leak-detection
```

The explicit leak-detection opt-out is required only for this traced execution
environment. AddressSanitizer and UndefinedBehaviorSanitizer remain enabled.
The report records both the tested isolated header and production-header hashes.
