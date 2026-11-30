# Nonempty-bucket mask experiment

## Decision

Keep the 64-bucket occupancy mask. On nine normal weighted public-API workloads,
the prototype is 1.151–1.291 times as fast as the capped adaptive16 queue,
with a geometric mean of 1.208. The source extension is identical between
variants; only the queue header changes. These are additional improvements
over adaptive16, not speedups against upstream SciPy or claims about the full
primary benchmark.

The reviewed header is `weighted_work/masked/dijkstra_radix_heap.h` in the
experiment workspace. Its SHA-256 is
`1a53e7eb227f27d24d5d1ebd7618bfa106939e286db169cf351822ac4a2ac663`.
`nonempty-bucket-mask.patch` applies to the capped adaptive16 header with hash
`07f440a3153765558a3e72b2b0646fabc74f5377d8346b7ba69828e1a4b02a9f`.

## Change and correctness

All keys admitted by this queue are finite nonnegative binary64 values, with
signed zero normalized to positive zero. Their sign bit is therefore clear.
The exclusive-or of a key and the last extracted key also has a clear sign
bit. The highest differing bit is at most 62, so only buckets 0 through 63
are needed. Bucket 0 contains keys equal to the last extracted key.

A 64-bit unsigned mask records which buckets are nonempty. Insertion sets the
destination bit after successful allocation. Redistribution clears the drained
source bit and sets every destination bit. Destinations are strictly lower
than the source bucket, as in the original radix invariant. Removing the last
entry from bucket 0 clears bit 0. Migration to the binary fallback clears the
mask and leaves subsequent operations in binary mode.

When bucket 0 is empty, the mask is nonzero because `top()` requires a nonempty
queue. For unsigned mask `m`, `m & -m` selects its least significant set bit.
Unsigned negation is defined modulo 2^64, including when bit 63 is selected.
The existing highest-set-bit helper gives its bucket index after subtracting
one. This selects exactly the first nonempty bucket that the original linear
scan selected. The set of entries, extraction order, rebased key, binary
fallback decision, and returned distances are unchanged. Replacing 65 buckets
with 64 changes only a small retained-capacity threshold in the storage cap;
it preserves the linear memory bound.

## Measurement

`radix-masked.json` preserves every sample, graph hash, source/header/binary
hash, configuration, calibration count, and measurement setting. Both modules
were compiled with identical settings. Each case uses 100,000 vertices,
continuous random weights, and the existing `_sparse_graph` benchmark
generator. Multiple-source cases contain 16 source rows in one call;
`min_only` uses those same 16 sources. Public-API results were compared exactly
before timing.

The run used CPU 2, six samples in alternating implementation order, disabled
garbage collection during timing, and a minimum calibration target of 25 ms.
The table reports median milliseconds per call.

| Graph | Query | Adaptive16 ms | Masked ms | Speedup |
| --- | --- | ---: | ---: | ---: |
| Random | Single source | 24.207 | 19.798 | 1.223 |
| Random | 16 sources | 371.420 | 322.696 | 1.151 |
| Random | Minimum of 16 sources | 23.801 | 20.493 | 1.161 |
| Grid | Single source | 12.180 | 10.272 | 1.186 |
| Grid | 16 sources | 218.340 | 179.836 | 1.214 |
| Grid | Minimum of 16 sources | 13.558 | 11.620 | 1.167 |
| Star | Single source | 10.502 | 8.135 | 1.291 |
| Star | 16 sources | 168.256 | 131.758 | 1.277 |
| Star | Minimum of 16 sources | 10.119 | 8.374 | 1.208 |

This is a focused comparison on one host. It does not establish performance
on other compilers, architectures, all weight distributions, or small graphs.
The final primary benchmark must still be run against the integrated patch.

## Validation

The masked extension passed 320 randomized public-API cases with exact
distances and independent predecessor/source invariants, plus 30 negative DAG
cases matching the binary baseline exactly. Cases include directed and
undirected calls, finite limits, multi-source queries, nonfinite edge values,
signed zero, and strided CSR storage.

`radix-masked-sanitizers.json` records AddressSanitizer and UndefinedBehaviorSanitizer
results for the native and forced-portable bucket-index implementations. Both
passed 248,478 extractions across 46 queue runs, with no diagnostics. Assertions
check the independent binary-heap minimum, vertex associations, missing or
duplicate entries, queue size, repeated `top()`, broad binary64 values, signed
zero, reuse, adaptive fallback activation, and persistence across the next
source run. The finite maximum key exercises bucket 63. LeakSanitizer was
disabled explicitly because the traced environment does not support it, as
documented by the earlier sanitizer experiment.

## Reproduction

First build the capped adaptive16 extension using the steps in
`radix-adaptive.md`. Then, from the repository root:

```bash
python benchmarks/dijkstra_optimization/experiments/build_masked_radix.py \
  --source-build-dir /absolute/path/to/adaptive/16 \
  --build-dir /absolute/path/to/masked --cpu 6
python benchmarks/dijkstra_optimization/experiments/measure_masked_radix.py \
  --adaptive-build-dir /absolute/path/to/adaptive/16 \
  --masked-build-dir /absolute/path/to/masked \
  --output /absolute/path/to/radix-masked.json --cpu 2
python benchmarks/dijkstra_optimization/experiments/run_radix_sanitizers.py \
  --build-dir /absolute/path/to/masked-sanitizers \
  --header /absolute/path/to/masked/dijkstra_radix_heap.h \
  --output /absolute/path/to/radix-masked-sanitizers.json \
  --cpu 6 --expect-fallback
```

Choose available CPUs and avoid concurrent timed workloads. Add
`--no-leak-detection` only when the sanitizer environment requires it.
