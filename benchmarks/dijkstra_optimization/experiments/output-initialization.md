# Defer distance filling until it is needed

## Decision and scope

Accept the isolated change. It removes one redundant complete output write
from the existing zero-component and dense-component shortcuts. Against the
frozen active-component plus index-normalization candidate, six zero-component
output cases improve by 1.52–1.87x. Ten current-route controls range from
0.977x to 1.054x. These are focused, paired candidate-to-candidate observations,
not new upstream speedups or an integrated primary-suite result.

The patch changes independent-row distance allocation from `np.full` to
`np.empty`, then fills infinity immediately after the two component early
returns. The `min_only` allocation remains `np.full`. Predecessor and source
arrays, graph preparation, dispatch, and arithmetic are unchanged.

Raw samples, input fingerprints, configurations, and binary hashes are in
[output-init.json](output-init.json). The builder is
[build_output_init.py](build_output_init.py); checks and measurements are in
[measure_output_init.py](measure_output_init.py).

## Why every returned element is initialized

Let the independent-row output have shape `(S, N)`. Its initialization is
deferred only until the component dispatch has either returned a completely
written result or fallen through to the common infinity fill.

1. The zero-component detector reads the graph and its own disjoint-set
   storage. It does not read the distance output. If it finds one component,
   `dist_matrix.fill(0)` writes all `S*N` elements before the return.
2. The dense-component shortcut is restricted to all-pairs calls without
   predecessors, so `S=N`. Before computing a representative row, the solver
   initializes every component distance to infinity and sets its source
   distance to zero. Its final expansion assigns every output column from
   this initialized component-distance vector. Unreachable components remain
   infinity and are written explicitly.
3. A nonrepresentative row copies every column from its component's
   representative row. Representatives are the smallest vertex in each
   component. Therefore the representative precedes this row and is already
   fully written. Induction over row indices proves that no such copy reads
   an unwritten output element, including when component members interleave.
4. Every other independent-row route executes `dist_matrix.fill(np.inf)`
   before transpose preparation and before any forest, FIFO, or heap kernel
   reads the distance array. This includes explicit-source calls, predecessor
   requests, directed graphs, unweighted graphs, and calls rejected by the
   component guards. A NaN limit rejects the shortcuts and reaches this fill.
5. `min_only` retains its original infinity initialization, including the
   value tests used to deduplicate sources. Empty outputs have no elements
   that need writing. Exceptions during allocation or component preparation
   return no partially initialized result.

The only removed operation assigns infinity to elements that a shortcut
subsequently overwrites without reading. No shortest-path comparisons,
floating-point additions, or predecessor choices change. The public shapes,
dtype, allocation ownership, and results are identical.

The saved work is `Theta(S*N)` stores on applicable routes, which are
all-pairs routes with `S=N`. The returned matrix still requires `Theta(N*N)`
storage and writes. This is a memory-traffic reduction rather than an
asymptotic reduction in the cost of producing the output.

## Verification

The same built module used for timing passed 1,361 API and analytic checks.
They compare exact arrays, tuple structure, shapes, dtypes, warning types and
messages, and error types and messages against the frozen reference. Inputs
include empty and singleton graphs; connected and disconnected zero graphs;
positive, nonfinite, and negative edges; scalar, repeated, negative, empty,
and multidimensional explicit indices; directed and undirected calls;
`min_only`; predecessors; and infinite, zero, finite, NaN, and invalid limits.
Explicit unweighted controls are included.

Independent analytic checks expect all-zero connected output, zero/infinity
blocks for two disconnected components, a finite cross-component bridge,
and infinity when a finite limit excludes that bridge. Each is repeated to
exercise reused allocator memory. The larger timed cases also require exact
reference/prototype equality outside the timed regions. The proof and fill
placement received independent review. The integrated source subsequently
passed 1,624 csgraph tests with 58 optional skips and 6,000 differential
cases. It also compiled with the repository's minimum Cython 3.2.0 and
passed the same 1,624-test csgraph suite, reusing the recorded Cython 3.3.2
support extensions. The complete upstream performance run remains separate.
([Delivery validation](../results/delivery-validation.json),
[minimum-version validation](../results/delivery-cython32-validation.json))

## Focused measurements

Each row uses eight alternating samples per implementation, independently
calibrated to at least 0.05 seconds per batch, pinned to CPU 2. Construction
and equality checks are excluded; public validation, output allocation,
computation, return, and disposal are included. Values below are median
milliseconds. The large 4,096-vertex outputs contain 16,777,216 float64 values
or 128 MiB each.

| Case | Active plus index | Deferred fill | Speedup |
| --- | ---: | ---: | ---: |
| One zero component, N=1,024 | 0.370172 | 0.198118 | 1.868x |
| Two disconnected zero components, N=1,024 | 0.387263 | 0.209167 | 1.851x |
| One zero component, N=4,096 | 21.158210 | 13.903318 | 1.522x |
| Two disconnected zero components, N=4,096 | 23.370923 | 14.383238 | 1.625x |
| Two zero components joined by weight 0.75, N=4,096 | 23.007606 | 14.630638 | 1.573x |
| Same bridge, limit 0.5 | 22.378135 | 14.349769 | 1.559x |
| Positive sparse all-pairs, N=128 | 1.750783 | 1.791433 | 0.977x |
| Positive dense all-pairs, N=128 | 6.001369 | 6.024184 | 0.996x |
| Positive graph, 16 explicit sources | 4.456432 | 4.243304 | 1.050x |
| Zero graph, 16 explicit sources | 0.269134 | 0.272229 | 0.989x |
| Zero graph, min_only | 0.046741 | 0.047029 | 0.994x |
| Zero graph, predecessors | 0.624275 | 0.600628 | 1.039x |
| Positive graph, finite limit | 0.046544 | 0.044168 | 1.054x |
| Zero graph, NaN limit | 0.088152 | 0.085694 | 1.029x |
| Directed zero graph | 1.370332 | 1.388190 | 0.987x |
| Explicitly unweighted zero graph | 2.351428 | 2.343909 | 1.003x |

These observations come from one host and isolated extensions using installed
SciPy support modules. Small changes in the other control routes are not
claimed as established improvements or regressions. The results do not
promise a particular gain on other allocators, output sizes, or platforms.

## Provenance and reproduction

The reference is the frozen `builds-active-index` candidate, whose source is
committed as `a7492e781cc636e3dcd6442cb10530b6dbbbc525`. This checkpoint contains
the active-component policy plus the accepted reduction-based index helper.
The committed source hash was independently checked against the recorded
reference source hash below. The original build metadata retains its actual
build-time HEAD, `3d3cd815`, because the index helper was then uncommitted;
the later commit identifies the matching complete source tree without
rewriting that historical metadata.
Both variants use Python 3.12.14, NumPy 2.3.5, support SciPy 1.17.0, Cython
3.3.2, and g++ 14.2.0 with identical build flags. The experimental builder
verifies the actual compiler version string, reference input hashes, Python
and package versions, environment flags, and Python build flags before
compiling. Measurement verifies binary/source/header hashes and matching
reference metadata.

| Artifact | SHA256 |
| --- | --- |
| Reference source | `29199dd7937b096dbe68da7abbc2782434d464a152e83c69ee73aeee64c4b5f1` |
| Reference binary | `4df34be167266174d9bacb1c67c787e6cd400e59078081e322946a7ee91138a6` |
| Deferred-fill source | `c58a847e1764842c8876d953562ccde1ecba3ecef3beb7c1aa80bf3e990cf3e1` |
| Unchanged queue header | `ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede` |
| Deferred-fill binary | `ac6190a800945445211415693a4a592a9f60ad90daa1b0f6b070fe570575edb1` |
| Source patch | `37fb5ee12cf827b459956b601aab4c4fdfb978964d5740a7240fa7474fb5d2c6` |

From the current repository root, first reconstruct the reference pair in a
separate checkout of that exact commit, then run the isolated comparison.
Choose available CPUs on the reproduction host:

```sh
git worktree add --detach /tmp/dijkstra-active-index \
    a7492e781cc636e3dcd6442cb10530b6dbbbc525

python /tmp/dijkstra-active-index/benchmarks/dijkstra_optimization/build.py \
    --build-dir /tmp/builds-active-index --only both

python benchmarks/dijkstra_optimization/experiments/build_output_init.py \
    --reference-build-dir /tmp/builds-active-index \
    --build-dir /tmp/builds-output-init --cpu 4

python benchmarks/dijkstra_optimization/experiments/measure_output_init.py \
    --reference-build-dir /tmp/builds-active-index \
    --output-build-dir /tmp/builds-output-init --cpu 2 \
    --repeats 8 --sample-time .05 \
    --output /tmp/output-init-reproduction.json
```

The builder creates `output-initialization.patch` and an independent module
without modifying the repository implementation. `--verify-only` on the
measurement script runs the checks without the timing matrix. Preserve the
historical result file when reproducing on another machine or source tree.
