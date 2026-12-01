# Active component scan with bounded dispatch

## Accepted policy

The dense component solver now keeps only unsettled component IDs in its scan
prefix, swapping the selected minimum out of that prefix. Locally allocated
scratch and output views explicitly carry their contiguous layout. The public
API and CSR input layout support are unchanged.

For unlimited queries, dispatch permits `C*C <= 2*E`. Finite limits retain
`C*C <= E`, because bounded searches may visit far less than a dense row.
All other eligibility guards remain: undirected nonnegative weighted all-pairs
calls without predecessors, and a non-NaN nonnegative limit. The existing
one-component zero-fill case remains separate. No private experimental switches
are present in this implementation.

The original 47-case crossover rejected wider factors. This narrower policy
was then compiled against the current robust queue and checked on all those
inputs plus seven exact-boundary controls. All 54 public-call output comparisons
match the pinned upstream implementation exactly.

## Correctness and work

The active prefix contains each unsettled component exactly once. A minimum
finite label is finalized, its position is replaced by the last active ID,
and the prefix is shortened. Nonnegative rounded addition is monotone and
cannot reduce its first operand, so no later path can improve a finalized
label. Relaxing only into the remaining prefix preserves every useful update.
A changed tie order does not change minimum distance labels.

The previous zero-component proof is unchanged: zero paths preserve the
sequence of nonzero additions, and selecting a smaller parallel weight cannot
increase a prefix label. Every representative row is solved independently,
so reversed floating-point sums are not assumed equal. NaN/infinite adjacency
alternatives, overflow, and finite limits preserve their earlier behavior.

For fully reached C-component searches, the scan prefix shrinks each round,
roughly halving the number of positions inspected versus the previous full
visited-array scans. A disconnected search may stop early, so this is not a
uniform factor-of-two operation-count claim. Worst-case search work remains
O(C cubed), plus O(N squared) output writes.

Both dispatch products use Python integers. Dense adjacency occupies at most
16*E bytes for unlimited calls, or 8*E bytes for finite limits. It is also at
most 8*N*N bytes, the size of one existing distance output. The larger constant
is a real memory tradeoff; the proof does not claim every input uses less
memory. Local active IDs need O(C) additional storage.

## Matched measurements and validation

The focused reference is the robust source in commit
`645de0ca07a2fd2f59f832c1787dc6aa436a7282`, freshly built on AMD EPYC 9V74 with
GNU C++ 14.2.0, Cython 3.3.2, NumPy 2.3.5, support SciPy 1.17.0, and Python 3.12.14.
Both variants use identical build settings. The candidate build checks the
actual compiler executable version as well as environment/build flags.

Measurements use CPU 2, seven alternating samples, separately calibrated
batches of at least 0.05 seconds, one OpenBLAS/OMP thread, and disabled GC inside
batches. Full public calls include validation, conversion, allocation,
computation, and output disposal. Inputs are shared and construction is excluded.
The raw report records every case, sample, input hash, and build/source/binary
hash. These are point estimates from one machine.
([Paired measurements](component-policy.json))

The 12 density-subset ratios have a geometric mean of 1.3167x against the robust
candidate. This is an incremental subset measurement, not the fixed 24-case
primary aggregate. The weakest of all 54 medians is 0.9583x on a duplicate-entry
control outside the new route; it is retained below. All seven additional
boundary controls improve in this run, including positive, disconnected,
nonfinite, and duplicate-heavy inputs. No general no-regression promise follows.

The integrated source SHA-256 is
`092fb7577f86fcaf9a868382cbfa082279ead01c96867682a21c5bef9797e037`.
It is byte-identical to the measured prototype source. The integrated and
prototype modules have different names and compiled binary hashes, explicitly
recorded in the validation manifest. The integrated checkpoint passes
1,618 csgraph tests with 58 optional skips, and 6,000 differential cases.
([Validation](../results/component-policy-validation.json),
[fuzz](../results/component-policy-fuzz.json))

The new public regression uses a four-vertex weighted cycle with seven stored
entries, then adds an inert NaN self-loop to reach eight entries, exactly
`C*C == 2*E`. It checks both inputs at infinite, maximum-finite, and 1e16 limits
against an explicit asymmetric floating-point oracle. The added self-loop
changes dispatch without changing the graph's attainable paths.

Production ASV controls now cover five component-policy structures at two
limits and two large source-normalization structures. The complete driver has
88 cases: the unchanged original 24 plus 64 additional cases. A later combined
candidate needs a full matched run; no expanded-suite aggregate replaces the
primary contract.

## All 54 paired cases

Times are median milliseconds per public call. Ratios compare the preceding
robust implementation with this exact policy, not with upstream.

| Case | Robust ms | Policy ms | Robust / policy |
| --- | ---: | ---: | ---: |
| primary_n10_d0.1 | 0.0246 | 0.0244 | 1.007x |
| primary_n10_d0.3 | 0.0225 | 0.0226 | 0.993x |
| primary_n10_d0.5 | 0.0228 | 0.0177 | 1.285x |
| primary_n10_d0.9 | 0.0258 | 0.0177 | 1.460x |
| primary_n100_d0.1 | 1.4202 | 1.3783 | 1.030x |
| primary_n100_d0.3 | 1.7943 | 0.4958 | 3.619x |
| primary_n100_d0.5 | 0.4827 | 0.2806 | 1.720x |
| primary_n100_d0.9 | 0.0478 | 0.0436 | 1.094x |
| primary_n1000_d0.1 | 10.1825 | 6.0766 | 1.676x |
| primary_n1000_d0.3 | 1.3138 | 1.0808 | 1.216x |
| primary_n1000_d0.5 | 0.8008 | 0.8242 | 0.972x |
| primary_n1000_d0.9 | 1.3170 | 1.2635 | 1.042x |
| positive_n96_d0.03125 | 0.8663 | 0.8674 | 0.999x |
| grouped_n96_d0.03125 | 0.1612 | 0.0430 | 3.748x |
| positive_n96_d0.0625 | 1.0910 | 1.1233 | 0.971x |
| grouped_n96_d0.0625 | 0.0482 | 0.0447 | 1.080x |
| positive_n96_d0.125 | 1.3602 | 1.3785 | 0.987x |
| grouped_n96_d0.125 | 0.0480 | 0.0456 | 1.053x |
| positive_n96_d0.25 | 1.8204 | 1.8763 | 0.970x |
| grouped_n96_d0.25 | 0.0528 | 0.0495 | 1.067x |
| positive_n96_d0.5 | 2.5380 | 1.1336 | 2.239x |
| grouped_n96_d0.5 | 0.0586 | 0.0527 | 1.112x |
| positive_n384_d0.03125 | 23.4423 | 23.4890 | 0.998x |
| grouped_n384_d0.03125 | 6.8488 | 1.1803 | 5.803x |
| positive_n384_d0.0625 | 30.7529 | 30.9581 | 0.993x |
| grouped_n384_d0.0625 | 2.3564 | 1.2530 | 1.881x |
| limited_n384_d0.0625_limit0 | 0.1255 | 0.1144 | 1.097x |
| limited_n384_d0.0625_limit0.5 | 0.6505 | 0.6543 | 0.994x |
| positive_n384_d0.125 | 44.5107 | 43.3723 | 1.026x |
| grouped_n384_d0.125 | 2.3740 | 1.1517 | 2.061x |
| limited_n384_d0.125_limit0 | 0.1650 | 0.1559 | 1.058x |
| limited_n384_d0.125_limit0.5 | 1.6459 | 1.6036 | 1.026x |
| positive_n384_d0.25 | 65.5218 | 66.8722 | 0.980x |
| grouped_n384_d0.25 | 2.3407 | 1.1537 | 2.029x |
| limited_n384_d0.25_limit0 | 0.2528 | 0.2492 | 1.014x |
| limited_n384_d0.25_limit0.5 | 5.5151 | 4.8631 | 1.134x |
| positive_n384_d0.5 | 106.5023 | 60.7430 | 1.753x |
| grouped_n384_d0.5 | 2.4843 | 1.3011 | 1.909x |
| positive_n1024_d0.0625 | 373.0680 | 374.9133 | 0.995x |
| positive_n1024_d0.125 | 620.9427 | 599.6525 | 1.036x |
| positive_n1024_d0.25 | 1140.9329 | 1071.7082 | 1.065x |
| disconnected_n384_blocks4 | 14.1237 | 14.5346 | 0.972x |
| disconnected_n384_blocks8 | 4.3837 | 4.5336 | 0.967x |
| disconnected_n384_blocks16 | 1.5705 | 1.4530 | 1.081x |
| duplicates_n384_copies4 | 26.8672 | 28.0215 | 0.959x |
| duplicates_n384_copies8 | 39.7527 | 38.7021 | 1.027x |
| duplicates_n384_copies16 | 59.8978 | 62.5061 | 0.958x |
| boundary_positive_n384 | 112.0873 | 61.6461 | 1.818x |
| boundary_limited_n384_limit0 | 0.4291 | 0.4030 | 1.065x |
| boundary_limited_n384_limit0.5 | 17.3972 | 16.0149 | 1.086x |
| boundary_nonfinite_n384 | 0.8838 | 0.6847 | 1.291x |
| boundary_positive_n1024 | 1803.8636 | 1139.9288 | 1.582x |
| boundary_disconnected_n384 | 52.8285 | 44.2988 | 1.193x |
| boundary_duplicates_n384 | 103.5728 | 62.6341 | 1.654x |

## Reproduction

Create a reference pair at the robust commit with the common `build.py`, then:

```sh
python benchmarks/dijkstra_optimization/experiments/build_component_policy.py \
  --reference-build-dir /absolute/path/to/builds-robust \
  --build-dir /absolute/path/to/builds-component-policy --cpu 5
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python benchmarks/dijkstra_optimization/experiments/measure_component_policy.py \
  --reference-build-dir /absolute/path/to/builds-robust \
  --policy-build-dir /absolute/path/to/builds-component-policy \
  --output /absolute/path/to/component-policy.json --cpu 2
```

The builder imports the active-kernel generator from `build_dense_crossover.py`
and records its hash. Historical probe source versions remain available in
commit `52c7685`; subsequent compiler checks and comment/unused-variable cleanup
are tracked separately. The policy source contains no runtime tuning globals.
