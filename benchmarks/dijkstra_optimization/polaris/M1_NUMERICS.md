# Numerical and API obligations for the current candidate

Source reviewed: `_shortest_path.pyx` SHA-256
`c58a847e1764842c8876d953562ccde1ecba3ecef3beb7c1aa80bf3e990cf3e1` and
`dijkstra_radix_heap.h` SHA-256
`ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede`.
These remain the production inputs of the first complete candidate build.
This document is a source argument, not a claim that pending full-install
runtime gates have passed. Any repair must identify which argument changes.

## Contract and oracle

The public signatures, result shapes, predecessor sentinel, source ownership
for `min_only`, supported graph validation and warning behavior remain the
compatibility boundary. Tied shortest paths can have different legal
predecessors. The validation campaign therefore compares distances exactly
and checks paths and source labels semantically. Exact distance agreement is
a deliberately strong compatibility gate for these changes; it is not a
claim that every SciPy release promises an identical tie choice or universally
bitwise-equivalent floating-point results across platforms.

For nonnegative weights, use the actual recurrence
`next = binary64(current + edge)`, followed by the existing cutoff and strict
improvement comparisons. Addition is monotone in each nonnegative operand
under the ordinary binary64 rounding mode. It need not be associative.
Removing a nonnegative cycle cannot increase the later label: apply
monotonicity to every remaining suffix addition. This justifies enumerating
simple paths as an independent small-graph oracle. The oracle preserves
source-to-target edge order, rather than adding path fragments in a different
grouping. NaN comparisons do not improve a label. Infinite edges and overflow
to infinity cannot improve an initially infinite distance.

`numeric_witnesses.py` checks 729 four-vertex undirected absent/zero/one
graphs at four limits, plus 100 small broad-floating-point graphs at three
limits: 3,216 calls in total. The broad values include subnormals, signed
zero, adjacent representable values, large magnitudes, infinity and NaN.
Its first run under installed SciPy 1.17 is only a harness diagnostic. The
complete candidate installation must run the same oracle before qualification.

## Unit weights and source handling

Explicit unweighted traversal assigns cost one to each stored edge, matching
the existing public mode even when a stored data value is zero or nonfinite.
Automatic selection requires every stored weight to equal exactly one and
an infinite limit. Arbitrary constant weights are not converted to a product
of hop count and weight, because that can differ from repeated rounded sums.

FIFO discovery visits vertices in nondecreasing integer hop distance. Marking
a vertex when it enters the queue makes its first label final and bounds the
queue to at most one entry per vertex. Duplicate sources and duplicate arcs
cannot exceed that bound. When every vertex is discovered, scanning remaining
edges cannot improve a distance or create a required new predecessor. A finite
limit is tested with the same floating comparison; a NaN limit prevents every
relaxation. Source distances still start at zero.

Public `min_only` calls initialize all distances to infinity before seeding.
Skipping a seed already at zero therefore removes only repeated source work.
Each distinct source receives its own ownership label. Independent queries
retain repeated output rows and the original shape of the supplied source
array. Johnson and Yen do not enable this seed deduplication, because their
internal callers may have preinitialized source distances to zero.

Source coercion still creates an owned C-order int32 copy before normalization.
When the vertex count fits signed int32, adding that nonnegative count to a
negative int32 source cannot overflow above the signed maximum. A full-loop
OR reduction accumulates invalid entries; a later valid entry cannot erase a
previous failure. Larger vertex counts retain the prior NumPy normalization.
Caller-owned arrays, including read-only and strided sources, remain unchanged.

## Zero components and dense quotient

These paths are restricted to public, weighted, undirected, nonnegative,
all-pairs queries without predecessors. A NaN limit is excluded. The disjoint
set unites endpoints of stored edges whose weight equals zero, including
negative zero. Union by rank and path halving affect only private scratch.
An ascending final pass records the smallest vertex of each component; it
does not assume the union root itself is smallest.

A source can reach every member of its zero component without changing its
label. Any source-to-target path from another member is consequently
available with the same sequence of positive additions. The reverse argument
establishes equality of the complete distance rows, including cutoff behavior.
This proves row reuse. It does not justify reflecting a triangular distance
matrix: reversing positive edges can change rounded sums.

The quotient assigns one vertex to each zero component. Between two distinct
components it takes the minimum of the original validated CSR edge weights,
in either stored direction. Parallel CSR arcs are alternative transitions in
the existing scanner, so this minimum has the same meaning. Any earlier
format conversion that combines entries remains the validator's existing
responsibility. NaN fails the strict minimum comparison; infinity leaves an
absent transition unchanged. Internal positive edges cannot improve over a
zero path.

For every quotient path, choose its original realizing arcs and connect
successive endpoints within their zero components. The inserted zeros do not
change source-order rounded labels. Conversely, an original path maps to
component transitions, and replacing an alternative arc by the smaller
quotient weight cannot increase its rounded label. These two directions
establish equality of attainable minimum labels. Each representative row is
still solved separately with iterative addition; there is no symmetry-based
copy across source/target order.

The dense solver always selects the smallest remaining finite label. With
nonnegative monotone addition, a settled label cannot improve later. Removing
that vertex from the active array therefore preserves Dijkstra's recurrence.
Only the vertex order on a tie can change, and this route does not return
predecessors. Every representative writes all output columns; every reused
row copies an already-written smaller-index representative. The all-zero
connected case explicitly fills the complete output with zero.

The dense adjacency scratch has `8*C*C` logical bytes. The dispatch computes
its size guard with Python integers, avoiding an overflow in the decision.
For finite limits it requires `C*C <= nnz`; at infinite limit it requires
`C*C <= 2*nnz`. Thus adjacency uses at most 8 or 16 times the stored-edge count
in bytes and no more than the already allocated `8*N*N` output. This is a
scratch-size bound, not an assertion about peak physical RSS or a performance
bound. The finite limit guard is a policy decision requiring measurement.

## Forest specialization

The forest path requires independent undirected queries, at least two source
rows, nonnegative nonunit weights and an infinite limit. It also has explicit
index-size and sparsity guards. Recognition begins only in requested source
components; a disconnected cycle that no source can reach is irrelevant.
Within visited components it ignores self-loops and nonfinite transitions,
coalesces duplicate and opposite finite arcs by minimum, and rejects a cycle
between distinct vertices. Rejection occurs before writing output distances
or predecessors, so fallback begins from the normal initialized result.

In a forest, every source-to-target simple path is unique. The reverse order
pass propagates from the selected source toward the recognition root. The
forward pass propagates from each reached ancestor into its other branches.
This follows the unique path in source order. It does not compute a path by
subtracting root distances or regrouping two independently accumulated sums.
An attempted backtrack cannot improve under nonnegative addition; equality
also fails the strict comparison, preventing predecessor cycles on zero or
absorbed increments. Overflowed and unreachable labels remain infinity.
Each row is confined to the recognized range of its source component.

The independent full-install differential families include seeded forests,
queried and irrelevant cycles, asymmetric duplicates, zero/subnormal/nonfinite
weights, overflow, shapes and readonly buffers. Production pytest regressions
cover these obligations and fallback modes. Their actual final collected
counts and results belong in the runtime gate record, not in this argument.

## Queue ordering, migration and exceptions

Radix selection is limited to nonnegative original weights and an explicitly
checked binary64 representation. The check includes the encoding of 1.0 to
reject mixed-endian representations. Unsuitable platforms and negative-weight
calls use the binary heap. Johnson and Yen also retain the binary route.

Finite nonnegative binary64 values have the same ordering as their unsigned
bit representations. A newly relaxed label cannot be below the label just
extracted. The radix bucket indexed by the highest differing bit from the
last key therefore satisfies the monotone-queue invariant. Rebasing the first
nonempty bucket to its minimum moves entries into lower buckets. Bucket zero
contains the current minimum; legal equal-key extraction order is arbitrary.
Signed zero is normalized. A fully drained queue resets its last key when
the next source begins at zero.

All fallback triggers affect representation and cost, not the queued multiset.
Migration copies each live entry exactly once into a vector and heapifies it.
After a redistribution, its source bucket is cleared before any migration,
so redistributed entries are not duplicated. Binary-mode size, push and pop
delegate to the actual binary heap. Later source rows borrow that native heap
only after the preceding row drained it.

The redistribution credit bounds aggregate radix work before fallback, while
empty-bucket capacity trimming prevents every level retaining an independent
full-frontier allocation. Peak queue occupancy and the fixed bucket count,
rather than graph size alone, govern this scratch. The narrow-frontier and
poor-rebase triggers are performance policies and require adverse controls.
They do not relax the extraction invariant.

Allocation-taking queue operations have Cython `except +` declarations.
Migration remains in throwing `top()`, not `noexcept pop()`. A failed
allocation aborts the complete call and destroys its owned queue; no partly
updated result is returned as success. The adjacency and search helpers
propagate that error. Releasing the GIL does not expose shared queue state:
queues and scratch are owned by each call. The existing concurrent-readonly
regression is part of the required complete installed suite.

## Initialization and shared callers

Only the all-zero fill and dense quotient return before the common infinity
initialization, and both write every output element. All other independent
rows are filled with infinity before any search; predecessor and owner arrays
retain the null sentinel initialization. Empty result shapes contain no
uninitialized observable element. Source initialization stays inside the
search kernels so shared callers do not rely on public-wrapper side effects.

The direct CSR transpose consumes the already validated and safely cast arrays.
It is guarded by `N < INT_MAX`, because the sparse-tools loop increments
through the dimension. Larger dimensions retain the original conversion.
The explicit `shortest_path(method='D')` route delegates to public Dijkstra
after the same pydata-sparse conversion; other methods retain their original
selection and validation paths. Ordinary complete-suite tests must verify
Johnson, Yen, warnings, graph formats and input immutability against these
actual compiled shared modules.

## Rounded minimum-edge pruning (M1 H5)

This path is restricted to the public weighted all-pairs operation with
verified nonnegative weights and a finite nonnegative cutoff. A single scan
finds the minimum stored non-NaN weight m. A zero minimum disables pruning;
if every stored weight is NaN or infinity, m is infinity. The original paths
remain in use for explicit sources, min-only, unweighted, negative-weight,
infinite-cutoff and NaN-cutoff calls. Shared Johnson/Yen calls keep the
existing default bound of zero.

For any finite nonnegative label d and any usable edge weight w >= m,
IEEE binary64 addition with the existing rounding mode is monotone in its
operands: fl(d + m) <= fl(d + w), including overflow to infinity. Therefore
fl(d + m) > limit proves that no outgoing relaxation from that label is
allowed. Nonnegative extensions cannot later decrease a path label. The
implementation still stores the improved distance and predecessor, but may
omit its queue entry. If another path later strictly improves that label,
the same test is performed again and the vertex is enqueued whenever it
can extend. This preserves both shortest distances and the validity of every
reported predecessor path. It does not require equal predecessor choices
under ties.

The actual rounded sum is essential. With d=1, m=2**-53 and limit=1,
fl(d+m)=1 remains allowed, whereas limit-m is below1. A subtraction-based
comparison would incorrectly discard a reachable vertex. The independent
192-case witness family enumerates simple paths in source-to-target order,
including this example, later shorter rediscovery, zeros, nonfinite values,
subnormals, overflow and cutoff-adjacent representable values. It checks both
directions, predecessors and read-only strided sparse buffers. Its observed
`nextafter(max_float, +inf)` warning is intentional witness construction.

The queue still translates allocation exceptions. No `noexcept` allocation
or unsafe unchecked diagnostic is part of the candidate. The minimum scan
is O(E), amortized across the N independent bounded searches; the output
remains the same dense N-by-N array.

## Forest rejection by distinct-neighbor degree (M1 H1)

Ignore self-loops and nonfinite edges, and coalesce opposite/parallel arcs
conceptually to their neighboring vertex. Every nonempty finite forest has
a vertex with at most one distinct neighbor. If every vertex has at least
two, no component is a tree, so the existing forest recognizer would reject
any requested component. The precheck can select the unchanged heap path
without allocating the forest scratch arrays. If it finds a leaf or isolated
vertex, ordinary recognition continues unchanged. Opposite stored arcs do
not turn a symmetric tree leaf into a degree-two vertex.

The precheck stops a row after two distinct neighbors and the entire scan at
the first leaf. Its worst-case cost is O(N+E); disconnected queries can still
pay this global preparation, so the measured benefit is a workload-dependent
dispatch improvement, not a promise of universal acceleration. The frozen
33 neighboring controls and four separately registered leaf controls remain
part of the acceptance evidence.
