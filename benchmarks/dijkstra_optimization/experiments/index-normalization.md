# Explicit-source index normalization

## Decision

Accept the full-loop integer reduction variant for integration. Reject the
initial early-exit scalar loop because its million-nonnegative-index control ran
at only 0.854 times the baseline speed. Both variants and their evidence remain
reproducible through `build_index_loop.py`; `--reduction` selects the accepted
variant.

The accepted source-only patch is generated at
`builds-index-reduce/index-normalization.patch`. The production source snapshot
without its test hook has SHA-256
`0a27fd894458648a877fd44fdd7db4945d7ae626387151b003ed279b88d73273`.
The compiled isolated source includes a test-only normalization entry point and
has SHA-256
`26488a36def9c7702a34debe5af7534b88f048a3d68840ded18db702fac663b7`.
Its binary SHA-256 is
`c8281f3cfba2486d57565e34372ccf79f91a0e34d8c34646f9145b3ab4caee3e`.
The patch excludes the Python test hook and adds no public API.

## Change and proof

The patch preserves `np.array(indices, order='C', dtype=ITYPE, copy=True)`,
return-shape calculation, and `np.atleast_1d(...).reshape(-1)` exactly. Thus
coercion, dtype conversion, warning/error behavior from conversion, and source
order remain unchanged. The loop receives an owned contiguous int32 copy.

For a validated graph, N is a nonnegative integer. When N <= INT_MAX, every
source value x is int32. If x is negative, x+N lies between -2^31 and N-1, so
the addition is representable as int32. Nonnegative values remain unchanged.
The loop therefore computes exactly the same normalization as the original
masked addition, without signed overflow.

After normalization, it accumulates
`invalid |= (value < 0) | (value >= N)`. The accumulator is nonzero exactly when
the original two `np.any` checks would reject an entry. Every normalized value
is stored, and rejection happens only after the loop. The buffer is an owned
copy, so these stores cannot mutate the user's input or expose a partial result.
Invalid inputs raise the same `ValueError` message. When N exceeds INT_MAX,
the original NumPy mask and reductions are retained verbatim, including their
large-integer conversion and overflow behavior.

The loop releases the GIL while it performs only typed integer operations on
that owned buffer. It takes O(S) time for S sources and constant additional
workspace beyond the unchanged source copy. It avoids the original O(S)
temporary Boolean masks. A full-loop OR reduction allows compiler vectorization;
the early-exit prototype prevented this opportunity.

`index-reduce-assembly.txt` records the actual binary hash and disassembly command.
The normalization test entry point contains packed integer comparisons,
addition, and OR reduction over 16-byte chunks. This is evidence for the GNU
14.2.0 build used here, not a claim that every compiler will produce the same
instructions.

## Public-API measurements

The comparison uses the frozen robust pair at commit `645de0ca`. Both variants
use identical compiler, Python, NumPy, supporting SciPy, and Cython configuration.
The build helper verifies the actual compiler version, not only the CXX
environment string. All results are compared exactly before timing.

`index-reduce.json` preserves eight alternating samples with a minimum 50 ms
calibration target on CPU 2. The table gives median microseconds per public
call. The twelve primary cases use the original unchanged ASV class, inputs,
and selected source indices.

| N | Graph | min_only | Robust us | Reduction us | Speedup |
| ---: | --- | --- | ---: | ---: | ---: |
| 30 | Random | True | 65.954 | 59.766 | 1.104 |
| 30 | Star | True | 48.143 | 39.453 | 1.220 |
| 30 | Random | False | 76.904 | 68.962 | 1.115 |
| 30 | Star | False | 49.761 | 42.873 | 1.161 |
| 300 | Random | True | 210.892 | 204.750 | 1.030 |
| 300 | Star | True | 65.746 | 58.687 | 1.120 |
| 300 | Random | False | 384.205 | 318.296 | 1.207 |
| 300 | Star | False | 111.686 | 109.141 | 1.023 |
| 900 | Random | True | 1284.724 | 1277.522 | 1.006 |
| 900 | Star | True | 94.230 | 88.763 | 1.062 |
| 900 | Random | False | 3134.172 | 3068.969 | 1.021 |
| 900 | Star | False | 552.952 | 543.713 | 1.017 |

The geometric mean for these twelve cells is 1.088. This is an incremental
comparison against the robust stage and is not the full primary-suite result.

| Control | Robust us | Reduction us | Speedup |
| --- | ---: | ---: | ---: |
| All pairs, no explicit sources | 49.640 | 50.877 | 0.976 |
| One million nonnegative indices | 1551.600 | 1446.540 | 1.073 |
| One million mixed-sign indices | 7177.526 | 1510.817 | 4.751 |

The all-pairs control does not execute the new normalization. The large-index
controls use a ten-vertex unit-weight cycle, `min_only=True`, and
`np.arange(1_000_000, dtype=np.int32) % 10`. The mixed version subtracts ten at
even positions. All ten vertices are seeded, so BFS scans no graph edges. These
controls include the public source-copy and source-seeding costs.

The initial scalar measurements remain separately in `index-loop.json`, with
their validation in `index-loop-verification.json`. Its nonnegative-index slowdown
is the reason it was rejected, despite improvements on most primary cells.
The reduction variant's measurements are a separate paired run; comparisons
between their absolute timings should account for ordinary host variation.

## Validation and limits

`index-reduce-verification.json` records 384 public-API comparisons and 161
normalization-only cases. Checks cover exact values, shapes and dtypes; warning
types/messages; exception types/messages; input contents, strides and
writability; scalar, multidimensional, empty and read-only sources; signed,
unsigned, floating, complex, object and nonnative-endian input; NaN/infinity;
and int32 boundary values.

Normalization-only cases include N=INT_MAX and larger N through 2^63-1. They
exercise the retained NumPy fallback without allocating enormous graph or
distance buffers. These are targeted tests on one environment.

The combined active-component and normalization source has now passed
1,624 csgraph tests with 58 optional skips and 6,000 differential cases.
Its source SHA-256 is
`29199dd7937b096dbe68da7abbc2782434d464a152e83c69ee73aeee64c4b5f1`.
Six new public regressions check invalid entries at the beginning, middle,
and end of a longer read-only strided source array, for both positive and
negative bounds. The complete performance measurement remains pending.
([Integrated validation](../results/active-index-validation.json))

## Reproduction

Build the robust-stage reference from commit `645de0ca` with `build.py`, using
the pinned upstream baseline. Keep that build directory immutable. Then run:

```bash
# Rejected early-exit scalar variant.
python benchmarks/dijkstra_optimization/experiments/build_index_loop.py \
  --reference-build-dir /absolute/path/to/builds-robust \
  --build-dir /absolute/path/to/builds-index-loop --cpu 4

# Accepted full-loop reduction variant.
python benchmarks/dijkstra_optimization/experiments/build_index_loop.py \
  --reference-build-dir /absolute/path/to/builds-robust \
  --build-dir /absolute/path/to/builds-index-reduce --reduction --cpu 4
python benchmarks/dijkstra_optimization/experiments/verify_index_loop.py \
  --reference-build-dir /absolute/path/to/builds-robust \
  --index-build-dir /absolute/path/to/builds-index-reduce \
  --output /absolute/path/to/index-reduce-verification.json --cpu 4
python benchmarks/dijkstra_optimization/experiments/measure_index_loop.py \
  --reference-build-dir /absolute/path/to/builds-robust \
  --index-build-dir /absolute/path/to/builds-index-reduce \
  --output /absolute/path/to/index-reduce.json --cpu 2 \
  --repeats 8 --sample-time .05
```

Choose available CPUs. The builders read frozen source snapshots and preserve
their input hashes, so later main-branch changes do not alter either experiment.
