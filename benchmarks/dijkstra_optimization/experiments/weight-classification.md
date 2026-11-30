# Combined weight-classification experiment

**Decision: reject an unconditional combined scan.** It reduces classifier cost
on tiny inputs and on unit-weight graphs, but regresses large general-weight
and negative-only scans. No production source was changed.

The proposed result is a two-bit mask:

- Bit 0 is the OR of every `weight < 0` comparison.
- Bit 1 is the OR of every `weight != 1` comparison.

The disjoint bits make these reductions equivalent to the existing negativity
and exact-unit predicates, including NaN, infinities, signed zero, and empty
input. Neither implementation uses fast-math. Both release the GIL. One is a
Cython strided loop; the other is C++ with a contiguous branch and a strided
fallback.

```bash
python benchmarks/dijkstra_optimization/experiments/build_weight_classification.py \
  --build-dir /absolute/path/to/classification-build --cpu 2
python benchmarks/dijkstra_optimization/experiments/measure_weight_classification.py \
  --build-dir /absolute/path/to/classification-build \
  --output benchmarks/dijkstra_optimization/experiments/weight-classification.json \
  --cpu 2
```

Validation passed 18 read-only input cases across contiguous, positive-stride,
and reversed views, and 16 numeric dtypes after actual SciPy float64 graph
validation. Complex-to-real conversion warnings are recorded rather than
suppressed from the report. All three implementations agree.

The timing matrix contains 15 arrays: lengths 0, 10, 1,000, 400,000, and
40,000,000, each with unit, random nonnegative, and final-entry-negative values.
Each array is measured with and without the unit check. The latter represents
both bounded weighted queries and explicit unweighted queries. Six samples
rotate implementation order. Arrays are read-only and contiguous during timing.

Selected classifier-only results, in microseconds per call:

| Length / input / policy | Existing | Combined C++ | Speedup |
| --- | ---: | ---: | ---: |
| 10 / random / unit check | 2.986 | 0.226 | 13.21x |
| 1,000 / random / unit check | 3.414 | 0.630 | 5.42x |
| 400,000 / unit / unit check | 470.238 | 170.170 | 2.76x |
| 400,000 / random / unit check | 149.399 | 191.252 | 0.78x |
| 40,000,000 / unit / unit check | 80,057.393 | 42,269.609 | 1.89x |
| 40,000,000 / random / unit check | 30,721.026 | 43,745.675 | 0.70x |
| 40,000,000 / unit / negative only | 30,174.566 | 41,425.616 | 0.73x |

The Cython implementation shows the same unfavorable large-weighted behavior.
These measurements include a Python wrapper and isolate classification; they
do not establish end-to-end Dijkstra speedups. NumPy's optimized reductions are
a plausible explanation for the large-input crossover, but instruction-level
attribution was not established.
