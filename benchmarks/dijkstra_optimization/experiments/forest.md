# Weighted undirected forest feasibility experiment

## Decision and scope

Accept the narrowed independent-row path for integrated validation. Reject the
initial `min_only` dispatch: its modest star improvement did not justify about
30% extra time on sparse cycles. The final prototype accepts only nonnegative
weighted undirected queries with an infinite limit, at least two independent
source rows, and at most twice as many stored edges as vertices. It preserves
the earlier all-pairs zero-component optimization whenever that optimization
found a genuine contraction.

Detection visits only components containing a requested source. A cycle in
one of those components causes the entire call to use the existing queue
implementation; cycles in unreachable components cannot affect any result.
Each source row then visits only its own component's contiguous range in the
forest order. It does not traverse every disconnected component per row.

The final implementation adds a 105-line Cython kernel and a short dispatch
block. The isolated source is `weighted_work/forest-components-final/`
`dijkstra_forest_components.pyx`, SHA-256
`f00548c3f9bf9421ff6722a8a5d58acbec4fa64afe1976d8f393699b17b566a9`.
Apply `forest-components.patch`; no header change is needed. The initial
rejected broad dispatch remains separately preserved in `forest.patch`,
`forest_kernel.pyx`, and `forest.json`. The accepted kernel is
`forest_kernel_components.pyx`.

The integrated source also requires `N <= INT_MAX` so component endpoints fit
their signed index arrays. It passed 1,614 csgraph tests (58 optional skips)
and 6,000 differential cases, including 800 forest cases. The 31 deterministic
forest regressions cover queried and irrelevant cycles, clean fallback,
parallel weights, nonfinite values, floating-point order, source shapes,
predecessors, strided read-only storage, and excluded dispatch routes.
[`release-validation.json`](../results/release-validation.json) records the
integrated source and binary hashes. The prototype hashes above identify the
historical isolated experiment, not the complete integrated source.

## Graph reduction and detection proof

The public wrapper has already validated and converted weights to double and
checked for negative entries. The detector examines both CSR and its transpose
because the call is undirected. Nonnegative self-loops cannot improve any
distance and are ignored. NaN and positive-infinite edges cannot produce a
strict finite relaxation in the original algorithm and are also ignored.

Opposite arcs and parallel stored entries between the same two vertices are
represented by their minimum finite weight. For a fixed finite prefix distance,
floating-point addition is monotone in the nonnegative edge weight, so this
replacement preserves the minimum relaxation result. No path sum is regrouped.

A breadth-first traversal marks each vertex on discovery and records its
parent. An edge to an undiscovered vertex creates a tree edge. An edge to the
recorded parent or child is another representation of that same edge, so it
updates the minimum parent-edge weight. Any other edge between visited vertices
closes a cycle in the underlying simple undirected graph and rejects the fast
path. Thus an accepted queried component is a tree. The order always places a
parent before its children, and each component occupies a contiguous interval.

Detection completes before touching any distance or predecessor output. If a
later queried component contains a cycle, fallback receives the same initially
infinite distances and null predecessors as it did before this experiment.

## Distance and predecessor proof

Consider one source row and its accepted component. There is a unique simple
path between every pair of vertices. Every finite edge weight is nonnegative.
Let `F(d, w)` denote the floating-point result of one addition, `d + w`.
For the nonnegative values used here, `F` is monotone and `F(d, w) >= d`.

The reverse-order pass propagates a child's distance to its parent. By induction
from the leaves, each vertex then has the minimum distance from a source in
its rooted subtree. In this independent-row implementation there is only one
source, so the finite reverse-pass values lie on the source-to-root path.

The forward-order pass considers each parent's final distance for its child.
If the parent's selected path comes from outside the child's subtree, appending
the parent-child edge gives the unique path to that child. If the parent's
selected path came through the child, appending the edge returns along an edge
already traversed. Nonnegative additions cannot make that candidate smaller
than the child's existing value, so the strict comparison rejects it. Induction
down the tree therefore gives the shortest distance to every reachable vertex.

Every accepted relaxation performs exactly one double addition in source-to-
destination path order. The algorithm does not replace sums by a product,
subtract root distances, reassociate additions, or rely on real-arithmetic
identities that would change floating-point rounding. Overflow to infinity
fails the strict improvement test as in the original implementation.

Predecessors change only on a strict improvement and point along the selected
path toward the source. The source starts at zero and cannot improve through
nonnegative edges, so its predecessor remains null. The rejected backtracking
case prevents predecessor cycles, including across zero-weight edges. Equal
shortest paths may select different valid predecessors, as permitted by the
existing API.

## Complexity and limitations

Let `R` be the union of queried components, let `E_R` count stored incidences
examined there, and let `C_i` be the component containing source row `i`.
Parent-marker initialization takes O(N). Detection and component-range creation
take O(E_R + |R| + S). The row passes take O(sum_i |C_i|). Scratch space is
24N bytes for four int32 arrays and one double array, excluding array metadata.
The existing dense output initialization still takes O(SN) time and space.

An unsuccessful detection adds work before queue fallback. The eligibility
gate and at-least-two-row requirement do not prove a speedup on every eligible
graph. The measured cycle cases quantify one such overhead. This experiment
also does not establish performance on every compiler or architecture.

## Measurements

The baseline is the components-stage public API snapshot. Both its source and
queue header exactly match commit `3e9e4c2`. The prototype uses identical build
settings and the same queue header. These are incremental improvements over
that stage, not comparisons against the upstream baseline.

`forest-components.json` records eight alternating samples on CPU 4, with a
25 ms minimum calibration target and garbage collection disabled during timing.
Every result was compared exactly before timing. All times below are medians
in milliseconds per public call. The original star inputs and selected sources
come directly from the unchanged primary ASV class. Chains and disconnected
forests use 16 source rows.

| Graph | Vertices | Components stage ms | Narrow forest ms | Speedup |
| --- | ---: | ---: | ---: | ---: |
| Original weighted star | 300 | 0.618192 | 0.134685 | 4.590 |
| Original weighted star | 900 | 4.890818 | 0.535867 | 9.127 |
| Chain | 10,000 | 7.141415 | 1.248807 | 5.719 |
| Chain | 100,000 | 74.867861 | 12.010738 | 6.233 |
| Ten-vertex disconnected trees | 100,000 | 1.191880 | 1.195653 | 0.997 |
| Thousand-vertex disconnected trees | 100,000 | 1.934098 | 1.658994 | 1.166 |
| Sparse-cycle rejection | 300 | 0.513010 | 0.533682 | 0.961 |
| Sparse-cycle rejection | 900 | 4.331284 | 4.279572 | 1.012 |

The four retained `min_only` comparison cells range from 0.941 to 1.071; that
mode uses the existing queue path in the narrowed prototype. No speedup is
claimed for it. The initial broad prototype's raw measurements remain in
`forest.json`: it improved `min_only` stars by 1.090 and 1.208, but cycles ran
at 0.769 and 0.768 times the baseline speed. That dispatch was rejected.

The timed narrow snapshot has source SHA-256
`f9f01ef9541daad06d6a80cef37f346bb637969e262f128e1a2aad79b658c36c`.
The final snapshot adds the structural zero-component reuse guard. All timed
cases provide explicit source indices and therefore follow the same forest
eligibility result under that guard. The final integrated patch still requires
its own full benchmark run; the table is evidence for this isolated stage.

## Validation and benchmark coverage

The final rebuilt snapshot passed 417 focused queries on 200 forest graphs,
67 with read-only strided CSR storage, plus cycle-rejection and empty-input
cases. Inputs include parallel/opposite arcs, self-loops, disconnected trees,
repeated sources, signed zero, subnormals, maximum-finite weights, NaN and
infinite edges. Distances are compared exactly to the baseline. Independent
predecessor checks reconstruct paths, check source termination, exclude cycles,
and reproduce each finite output with sequential edge additions.

Six additional all-pairs cases cover positive trees, zero-cost contractions,
nonfinite edges, and predecessor output. Four new 100,000-vertex ASV cases also
matched baseline outputs exactly. Results and hashes are preserved in
`forest-components-final-verification.json`.

`DijkstraForests` adds chain, random-tree, disconnected-ten-vertex-tree, and
sparse-cycle cases, each using 16 sources and `directed=False`. The class is
registered in `measure.py`. An AST comparison verified that the original
`Dijkstra` and `DijkstraDensity` classes, comprising the original 24 cases,
remain unchanged.

## Reproduction

Create a detached checkout of commit `3e9e4c2` and build its candidate extension
with `benchmarks/dijkstra_optimization/build.py --only candidate`. This produces
the frozen input directory used below. The builders read that directory and
verify its recorded source hashes; they do not read the current main kernel.
They therefore remain valid after integration changes main.

Run the current experimental scripts from the main repository:

```bash
# Initial broad prototype, retained as rejected evidence.
python benchmarks/dijkstra_optimization/experiments/build_forest.py \
  --source-build-dir /absolute/path/to/components-build \
  --build-dir /absolute/path/to/forest-initial --cpu 6

# Exact historical narrow timing snapshot.
python benchmarks/dijkstra_optimization/experiments/build_forest.py \
  --source-build-dir /absolute/path/to/components-build \
  --build-dir /absolute/path/to/forest-timed --component-ranges \
  --without-zero-reuse-guard --cpu 6
python benchmarks/dijkstra_optimization/experiments/measure_forest.py \
  --source-build-dir /absolute/path/to/components-build \
  --forest-build-dir /absolute/path/to/forest-timed \
  --output /absolute/path/to/forest-components.json --extended --cpu 4

# Final narrowed implementation, preserving zero-component reuse.
python benchmarks/dijkstra_optimization/experiments/build_forest.py \
  --source-build-dir /absolute/path/to/components-build \
  --build-dir /absolute/path/to/forest-final --component-ranges --cpu 6
python benchmarks/dijkstra_optimization/experiments/verify_forest.py \
  --source-build-dir /absolute/path/to/components-build \
  --forest-build-dir /absolute/path/to/forest-final \
  --output /absolute/path/to/forest-final-verification.json --cpu 6
```

Choose available CPUs. `--prepare-only` writes the exact source and patch
without compiling. `forest-reconstruction.json` records that this mode
reconstructed all three historical/final sources byte-for-byte after the
builder was finalized.
