# Zero-cost component contraction, stage 7

This step replaces the transpose-based zero-component traversal with disjoint
sets and adds a bounded dense quotient. It applies only to undirected,
nonnegative, weighted all-pairs calls without predecessors. NaN limits remain
on the existing path. Explicit source indices and predecessor-producing calls
do not use the quotient.

## Correctness

Union every original stored zero-weight edge, regardless of its direction.
Union by rank and path halving compute precisely the connected components of
the undirected zero-edge subgraph. After all unions, an ascending vertex pass
assigns each component its minimum-index member. Parent storage is separate
from the representative output, so memoizing a root's minimum cannot alter a
later root lookup. These are the same representatives required by row reuse.

Let C be the number of components. If C is one, every output distance is zero.
Otherwise, when C squared is at most the number of stored original edges, form
a C-by-C adjacency matrix containing the minimum weight of all original edges
between each pair of components. Opposite arcs are alternatives in the
undirected interpretation. NaN and infinite weights cannot strictly improve
an initially infinite adjacency entry; positive internal edges are dominated
by a zero path within their component.

Any quotient path can be expanded into an original path by inserting zero
paths inside components. Inserting these zeros preserves the sequence and
result of all nonzero floating-point additions. Conversely, projecting an
original path onto the quotient removes nonnegative internal costs and may
replace an edge by a smaller weight. Monotonic floating-point addition cannot
increase any resulting prefix label. The attainable minimum distances are
therefore equal, including eligibility under a finite distance limit.

Ordinary Dijkstra with linear minimum selection computes one quotient
distance vector per component. Each vector is expanded into the original
output row; other members reuse that row. Rows are computed independently:
the algorithm does not assume floating-point distances are symmetric, since
reversing a path can change addition order.

The C*C comparison uses Python integers. Dense adjacency storage is O(C*C)
and is bounded by O(E), with O(N+C) additional component/search workspace.
The existing N-by-N output is reused. Disjoint-set preparation takes
O((N+E) alpha(N)) time, and dense quotient searches take O(C cubed), plus the
unavoidable O(N squared) output writes. Calls resolved by zero filling or the
quotient never allocate or construct the original graph's transpose.

## Reproduction and evidence

Build the source snapshot with `build.py`, then run:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python benchmarks/dijkstra_optimization/measure.py \
  --build-dir /absolute/path/to/component-build --suite primary \
  --case-regex DijkstraDensity --cpu 2 \
  --output benchmarks/dijkstra_optimization/results/components-density.json
```

The complete 12-case density subset, including all extra-slow cases, is in
[`components-density.json`](../results/components-density.json). It is a
subset measurement, not the full 24-case primary aggregate. All comparisons
use the original pinned upstream source as baseline and include the public
`shortest_path(method='D')` entry point. Selected stage-7 results:

| Original case | Baseline ms | Candidate ms | Speedup |
| --- | ---: | ---: | ---: |
| n=1,000, density=0.1 | 1,162.234 | 13.361 | 86.990x |
| n=1,000, density=0.3 | 1,895.465 | 2.437 | 777.907x |
| n=1,000, density=0.5 | 2,396.113 | 2.239 | 1,070.096x |
| n=1,000, density=0.9 | 3,448.308 | 3.334 | 1,034.149x |

The two largest-density cases contain one zero-cost component. These gains
describe that structure, not general positive-weight graphs. Later combined
measurements must report the full unchanged primary benchmark and regressions.

The exact compiled snapshot passed 1,508 graph tests, with 58 optional skips,
and 5,200 differential cases, including 1,200 planted zero-component cases.
Twelve focused quotient regressions cover compact-ID remapping, the C*C==E
boundary, parallel/asymmetric edges, nonfinite alternatives, limits, read-only
inputs, and floating-point reversal asymmetry. Build and evidence hashes are
recorded in [`components-validation.json`](../results/components-validation.json).
