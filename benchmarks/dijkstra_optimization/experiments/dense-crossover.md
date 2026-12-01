# Dense component scan and crossover experiment

This is an isolated algorithm-selection experiment. It keeps the original
primary benchmark unchanged and does not supply a new primary aggregate.
All 47 cases and every slower control are retained in
[dense-crossover.json](dense-crossover.json).

The reference is the freshly rebuilt source from commit
`5e62c063689f1cfdd07268d6721a0c591d4391c5`. The probe uses that same source and
header, with private experimental switches that force either heap searches,
the existing dense scan, or an active-vertex dense scan. These switches are
not proposed public API. A final policy must also be compared against the
newer robust queue.

## Active-vertex recurrence

Keep the IDs of unsettled components in a compact active prefix. Select the
minimum finite tentative distance from that prefix, replace its entry by the
last active ID, and shorten the prefix. Relax only edges to the remaining
active IDs. The active set therefore contains each unsettled component once.

For nonnegative weights, rounded floating-point addition is monotone and
cannot reduce its first operand. Once a minimum label is selected, a future
path through a label at least as large cannot improve it. Omitting updates
into settled components is therefore safe. Swapping IDs changes possible tie
order but not the attainable distance labels. NaN and infinite alternatives,
overflow, finite limits, and the existing zero-component equivalence keep
their previous semantics. Each representative row is solved independently,
preserving source-to-target addition order rather than assuming symmetry.

When all C components are settled, each selection/relaxation scan shrinks
from C to one or zero entries, instead of scanning all C positions each
iteration. The total scan domain is approximately halved in that case. A
disconnected query can stop earlier, so no factor-of-two work claim applies
to every graph. New contiguous views refer only to C-order arrays allocated
by this helper; input CSR buffers retain their strided/read-only interfaces.

## What the controls show

The active scan helps the existing dense route and makes some new dense
selections favorable. For the original n=100, density=0.3 case, the frozen
release takes 1.652 ms and forced active scanning takes 0.455 ms. At n=100,
density=0.5, the already-dense release takes 0.460 ms and active scanning
0.241 ms. These are paired diagnostic observations, not a full-suite claim.

A wide threshold is rejected by independent controls. On 1,024 strictly
positive vertices at density 0.125, heap searches take 583.185 ms and active
dense scanning 1,112.496 ms. At density 0.25 the active scan is still slower.
Disconnected graphs and finite-limit queries also show substantial losses.
For example, 384 vertices at density 0.125 with limit 0.5 take 1.617 ms by
heap and 6.786 ms by active scanning. Merely bounding dense memory by a
constant times E does not establish a favorable time crossover.

The next policy to test is deliberately narrower: retain the existing
`C*C <= E` condition for finite limits, and evaluate `C*C <= 2*E` for unlimited
calls. This allows at most 16*E bytes of dense adjacency and no more than one
existing N-by-N distance output. The active scan has fewer candidate positions
than the old scan, but this work bound still needs measured controls. Factors
4, 8, and 16 are not accepted on the basis of primary-only improvements.

## Validation and method

All four modes were compared exactly with the pinned upstream implementation
before timing. A separate probe passed 2,190 exact public-call comparisons,
730 per frozen-release/original-dense/active-dense mode. It includes existing
fuzz families and focused nonfinite, duplicate, zero-component, floating
reversal, overflow, cutoff, isolated-vertex, and strided/read-only cases.
Some query modes retain their existing routes under every probe setting.
([Correctness record](dense-crossover-correctness.json),
[verification script](check_dense_crossover.py))

The forced setting uses infinity as its factor. Since infinity times zero
is NaN, it does not force dense traversal when nnz is zero. The focused
isolated-vertex case therefore includes stored self-loops to exercise the
dense route and its unreachable remainder.

The measurement uses seven rotating-order samples per mode, separately
calibrated to at least 0.05 seconds per batch, CPU 2 affinity, one OpenBLAS/OMP
thread, and GC disabled inside batches. Public calls include validation,
conversion, allocation, computation, and disposal; graph construction is
excluded. The JSON records graph hashes, binary/source/header/build hashes,
settings, counts, and every sample. The restored host is an AMD EPYC 9V74;
[separate environment metadata](dense-crossover-environment.json) records the
hardware and verifies the actual GNU compiler version. The original build
helper validates the recorded flags/environment; its compiler-version
assertion will be strengthened for subsequent policy builds. No historical
samples are overwritten.

## All 47 paired diagnostic cases

Times are median milliseconds per public call. `heap` disables the dense
quotient but retains the one-component zero-fill shortcut. `dense` and
`active` force their corresponding quotient scans when otherwise eligible.
`release` retains the original bounded dispatch. None is a redefinition of
the primary contract.

| Case | C | C*C/E | Release ms | Heap ms | Dense ms | Active ms | Heap / active |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| primary_n10_d0.1 | 10 | 10.000 | 0.0232 | 0.0237 | 0.0171 | 0.0172 | 1.376x |
| primary_n10_d0.3 | 10 | 3.333 | 0.0217 | 0.0214 | 0.0173 | 0.0180 | 1.191x |
| primary_n10_d0.5 | 10 | 2.000 | 0.0229 | 0.0245 | 0.0175 | 0.0186 | 1.321x |
| primary_n10_d0.9 | 10 | 1.111 | 0.0259 | 0.0259 | 0.0175 | 0.0183 | 1.416x |
| primary_n100_d0.1 | 91 | 8.281 | 1.3421 | 1.3436 | 1.8960 | 1.0623 | 1.265x |
| primary_n100_d0.3 | 69 | 1.587 | 1.6524 | 1.6542 | 0.8410 | 0.4550 | 3.635x |
| primary_n100_d0.5 | 56 | 0.627 | 0.4595 | 1.7718 | 0.4573 | 0.2412 | 7.346x |
| primary_n100_d0.9 | 15 | 0.025 | 0.0491 | 0.6681 | 0.0488 | 0.0410 | 16.289x |
| primary_n1000_d0.1 | 171 | 0.292 | 9.6216 | 90.3461 | 9.8886 | 6.1100 | 14.787x |
| primary_n1000_d0.3 | 5 | 0.000 | 1.2341 | 7.6455 | 1.2204 | 0.8222 | 9.299x |
| primary_n1000_d0.5 | 1 | 0.000 | 0.8808 | 0.8259 | 0.8347 | 0.8050 | 1.026x |
| primary_n1000_d0.9 | 1 | 0.000 | 1.1998 | 1.1753 | 1.2056 | 1.1549 | 1.018x |
| positive_n96_d0.03125 | 96 | 32.000 | 0.8231 | 0.7950 | 2.1482 | 1.1011 | 0.722x |
| grouped_n96_d0.03125 | 24 | 1.609 | 0.1563 | 0.1583 | 0.0464 | 0.0426 | 3.716x |
| positive_n96_d0.0625 | 96 | 16.000 | 1.0732 | 1.0727 | 2.1470 | 1.1091 | 0.967x |
| grouped_n96_d0.0625 | 24 | 0.899 | 0.0481 | 0.2175 | 0.0473 | 0.0450 | 4.838x |
| positive_n96_d0.125 | 96 | 8.000 | 1.3568 | 1.3998 | 2.2543 | 1.1789 | 1.187x |
| grouped_n96_d0.125 | 24 | 0.473 | 0.0483 | 0.3159 | 0.0485 | 0.0452 | 6.994x |
| positive_n96_d0.25 | 96 | 4.000 | 1.7903 | 1.7893 | 2.1885 | 1.1302 | 1.583x |
| grouped_n96_d0.25 | 24 | 0.244 | 0.0505 | 0.4725 | 0.0506 | 0.0470 | 10.046x |
| positive_n96_d0.5 | 96 | 2.000 | 2.5089 | 2.5379 | 2.3220 | 1.2015 | 2.112x |
| grouped_n96_d0.5 | 24 | 0.124 | 0.0587 | 0.6848 | 0.0600 | 0.0536 | 12.785x |
| positive_n384_d0.03125 | 384 | 32.000 | 23.5267 | 24.2254 | 105.8478 | 59.2379 | 0.409x |
| grouped_n384_d0.03125 | 96 | 1.886 | 7.3638 | 7.3801 | 2.3947 | 1.2636 | 5.840x |
| positive_n384_d0.0625 | 384 | 16.000 | 31.6324 | 31.5344 | 110.9776 | 64.0977 | 0.492x |
| grouped_n384_d0.0625 | 96 | 0.972 | 2.3369 | 9.1806 | 2.3321 | 1.2116 | 7.577x |
| limited_n384_d0.0625_limit0 | 384 | 16.000 | 0.1019 | 0.1055 | 0.6099 | 0.6048 | 0.174x |
| limited_n384_d0.0625_limit 0.5 | 384 | 16.000 | 0.5994 | 0.5654 | 3.1323 | 3.6626 | 0.154x |
| positive_n384_d0.125 | 384 | 8.000 | 39.8977 | 39.8513 | 99.9803 | 57.0160 | 0.699x |
| grouped_n384_d0.125 | 96 | 0.493 | 2.2132 | 11.8821 | 2.2286 | 1.1100 | 10.705x |
| limited_n384_d0.125_limit0 | 384 | 8.000 | 0.1481 | 0.1476 | 0.6090 | 0.6091 | 0.242x |
| limited_n384_d0.125_limit 0.5 | 384 | 8.000 | 1.6992 | 1.6170 | 5.8672 | 6.7858 | 0.238x |
| positive_n384_d0.25 | 384 | 4.000 | 64.6957 | 65.4393 | 104.8075 | 60.8614 | 1.075x |
| grouped_n384_d0.25 | 96 | 0.249 | 2.2679 | 17.1782 | 2.2812 | 1.0790 | 15.920x |
| limited_n384_d0.25_limit0 | 384 | 4.000 | 0.2483 | 0.2377 | 0.6953 | 0.6629 | 0.359x |
| limited_n384_d0.25_limit 0.5 | 384 | 4.000 | 5.5701 | 5.2554 | 11.9770 | 12.8934 | 0.408x |
| positive_n384_d0.5 | 384 | 2.000 | 103.2384 | 103.6007 | 99.9857 | 57.7483 | 1.794x |
| grouped_n384_d0.5 | 96 | 0.125 | 2.3187 | 26.1077 | 2.3000 | 1.1423 | 22.856x |
| positive_n1024_d0.0625 | 1024 | 16.000 | 373.1517 | 376.9021 | 1877.6855 | 1103.8710 | 0.341x |
| positive_n1024_d0.125 | 1024 | 8.000 | 586.4503 | 583.1846 | 1890.7380 | 1112.4959 | 0.524x |
| positive_n1024_d0.25 | 1024 | 4.000 | 1019.6748 | 1004.9191 | 1981.0096 | 1132.8817 | 0.887x |
| disconnected_n384_blocks4 | 384 | 4.042 | 14.2507 | 14.2793 | 28.9806 | 24.5935 | 0.581x |
| disconnected_n384_blocks8 | 384 | 8.170 | 4.7218 | 4.5953 | 14.7652 | 13.5687 | 0.339x |
| disconnected_n384_blocks16 | 384 | 16.696 | 1.3697 | 1.3715 | 6.6594 | 6.2372 | 0.220x |
| duplicates_n384_copies4 | 384 | 16.000 | 26.7956 | 27.2768 | 102.0974 | 59.2477 | 0.460x |
| duplicates_n384_copies8 | 384 | 8.000 | 38.1233 | 37.4597 | 106.0224 | 60.1966 | 0.622x |
| duplicates_n384_copies16 | 384 | 4.000 | 59.9308 | 58.0214 | 107.4733 | 59.3878 | 0.977x |

## Reproduction

Build a reference pair at the frozen commit with `build.py --only both`, then
use the same dependency/compiler environment:

```sh
python benchmarks/dijkstra_optimization/experiments/build_dense_crossover.py \
  --reference-build-dir /absolute/path/to/builds-release-restored \
  --build-dir /absolute/path/to/builds-dense-probe --cpu 5
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python benchmarks/dijkstra_optimization/experiments/measure_dense_crossover.py \
  --reference-build-dir /absolute/path/to/builds-release-restored \
  --probe-build-dir /absolute/path/to/builds-dense-probe \
  --output /absolute/path/to/dense-crossover.json --cpu 2
```

Choose available CPU IDs. To reproduce a historical script hash exactly, use
the experiment commit rather than assuming later helper revisions are byte
identical. The fixed primary suite still requires its own complete matched run.
