# Small-case overhead diagnostic

This is a short attribution experiment, not a calibrated performance result.
The tested candidate is identified by `builds-bounded` metadata in
[`small-case-profile.json`](small-case-profile.json). The current working
implementation may differ. No production code was changed by this experiment.

## Reproduce

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python benchmarks/dijkstra_optimization/experiments/profile_small_cases.py \
  --build-dir /absolute/path/to/builds-bounded \
  --output benchmarks/dijkstra_optimization/experiments/small-case-profile.json \
  --cpu 4 --count 20
```

The recorded run used Python 3.12.14, NumPy 2.3.5, support SciPy 1.17.0, and
CPU affinity 4. Baseline and candidate binary hashes are verified against
their build metadata, and their compilation configurations must match.

Each operation has three unprofiled samples of 20 calls. A separate cProfile
record covers another 20 calls. There is no minimum-duration calibration.
Profiling adds substantial overhead, native Cython detail is not fully
attributed, and cumulative parent/child times overlap. Standalone component
timings also cannot be added to reconstruct a complete-call latency. These
records identify candidates for further work, not an attainable-speedup bound.

## Short unprofiled observations

Median microseconds per call:

| Original benchmark case | Baseline | Candidate | Candidate with prevalidated float64 CSR input |
| --- | ---: | ---: | ---: |
| Dijkstra, n=30, min_only=True, star | 98.71 | 72.88 | 24.50 |
| Dijkstra, n=900, min_only=True, random LIL | 3,020.00 | 2,227.18 | 1,433.42 |
| DijkstraDensity, n=10, density=0.1 | 82.96 | 41.52 | 39.88 |

Prevalidated inputs preserve returned distances in these checks, but change
the measured representation and conversion work. They are diagnostic controls,
not replacements for the original benchmark inputs.

For the small star, conversion from its int64 CSR data to float64 invokes
`astype`, two `_with_data` calls, and two sparse-container constructions.
The standalone original-input validator measured 25.81 microseconds, versus
1.11 microseconds for already-float64 CSR. Source normalization measured
8.64 microseconds; output allocation measured 1.27 microseconds. The profile
also attributes substantial work to dtype selection and sparse-format checks.

For the n=900 random input, LIL-to-CSR/float64 validation measured about
1,018.83 microseconds and direct transpose preparation about 1,084.99
microseconds. The profile independently identifies LIL conversion, dtype
conversion, and the CSR-to-CSC kernel. This explains why a faster graph
traversal alone has limited effect on this particular end-to-end case. It is
not a proof of a maximum achievable speedup.

## Concrete low-risk candidate: explicit-D dispatch

The tiny density benchmark calls:

```python
shortest_path(graph, method='D', directed=False)
```

The current `shortest_path` entry point first calls
`validate_graph(..., copy_if_sparse=not overwrite)`, discards the result, and
then calls `dijkstra`, which validates the original graph again. With the
default `overwrite=False`, this creates and discards a full CSR copy even
when the input is already float64 CSR.

The profile records **two validator calls and one sparse copy per query** for
both variants. Calling the candidate's public `dijkstra(graph,
directed=False)` directly on the same graph produces exactly the same
distances and measured 20.32 microseconds in this short diagnostic, compared
with 41.52 microseconds through `shortest_path`. This is not a measured
twofold speedup of an integrated patch.

A narrow early dispatch for explicit `method='D'` could preserve Dijkstra's
own validation while avoiding the redundant outer validation/copy. Keep
`auto` and other methods unchanged. The relevant source is
[`_shortest_path.pyx`](../../../scipy/sparse/csgraph/_shortest_path.pyx),
with validation behavior in
[`_validation.py`](../../../scipy/sparse/csgraph/_validation.py).

Before integrating such a change, verify distance and predecessor behavior,
dense/masked/CSR/CSC and read-only inputs, invalid graph/source errors,
negative-weight warnings, and the documented irrelevance of `overwrite` to
method D. Removing a duplicated conversion can also remove duplicate
conversion warnings, such as complex-to-real warnings; inspect that behavior
explicitly rather than claiming identical warning counts without evidence.
Measure the actual patched public entry point using the fixed primary suite.

## Other findings

A Cython source-normalization loop could avoid several small NumPy allocations
and reductions. The current Python sequence takes approximately 7–9
microseconds in these two source-index cases, but no replacement was compiled
or timed. Preserving all coercion, shape, negative-index, overflow, and error
behavior would require care. The explicit-D dispatch removes a clearly
redundant operation and is the more focused first experiment.

Optimizing generic sparse dtype conversion could help the integer star and
Boolean LIL cases, but it reaches beyond the shortest-path kernel. Existing
`astype` behavior also canonicalizes duplicates after casting, so blindly
borrowing index buffers or summing duplicates before conversion would risk
input mutation or changed numeric behavior. No such change is recommended
without a separate design and validation effort.
# Integrated explicit-D dispatch

The candidate now dispatches explicit `method='D'` directly to Dijkstra after
the initial optional sparse-format conversion. Dijkstra still performs its
normal graph and index validation. The automatic and other-method routes are
unchanged. The removed validation's result was discarded, so the selected
algorithm receives the same graph. This also removes an unintended mutation
of dense and masked input data when `overwrite=True`; the documented overwrite
option applies only to Floyd-Warshall.

The combined masked-queue and explicit-D revision passed 1,583 graph tests,
including 75 wrapper regressions, and 5,200 differential cases. The wrapper
tests check supported formats, argument forwarding, errors, required warnings,
input preservation and read-only arrays. Redundant complex-cast warning counts
are not treated as part of the API.

Calibrated full-API results for the four original n=10 density cases are in
[`streamlined-tiny.json`](../results/streamlined-tiny.json):

| Density | Upstream microseconds | Candidate microseconds | Speedup |
| --- | ---: | ---: | ---: |
| 0.1 | 100.664 | 22.270 | 4.520x |
| 0.3 | 98.550 | 26.655 | 3.697x |
| 0.5 | 96.548 | 28.374 | 3.403x |
| 0.9 | 99.579 | 32.026 | 3.109x |

These ratios compare the combined revision against the pinned upstream source,
not the validation change in isolation. The original diagnostic below isolates
the reason for investigating the wrapper and remains a historical measurement.
