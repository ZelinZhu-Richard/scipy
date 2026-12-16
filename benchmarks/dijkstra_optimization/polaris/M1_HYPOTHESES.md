# M1 causal and headroom register

Status before new full-build timing: hypotheses only. Current production
source and header match the historical measured core; current dependencies
and normal build configuration require new measurements.

| ID | Mechanism | Predicted effect | Falsifying observation | Bounded experiment |
| --- | --- | --- | --- | --- |
| H1 | A queried sparse cycle makes forest recognition scan a component before rejecting it. | Removing recognition removes one O(E+N) pass, five scratch allocations and initialization; the remaining searches are unchanged. | Recognition-disabled public-call timing does not explain a material part of the cycle penalty. | One isolated ablation, original cycle plus smaller/larger cycles, trees and a tree with an extra edge. |
| H2 | Positive all-pairs bounded graphs still run zero-component discovery even when every component is a singleton. | Removing this scan and representative allocation removes O(E+N) preparation. | The saved preparation is small compared with the measured bounded-positive penalty. | One isolated ablation, original bounded-positive graph, nearby limits and densities, nonfinite/duplicate controls, and zero-rich controls. |
| H3 | Radix selection and rebasing are more expensive than a shallow native binary heap on some bounded or narrow-frontier searches. | Native binary selection can improve those regimes, while potentially losing broad-frontier gains. | Binary-only ablation fails to improve the endpoints or damages neighboring weighted workloads enough to outweigh the benefit. | One isolated queue ablation, unique/duplicate sources, finite/unlimited limits, chain/cycle/grid/random cases. |
| H4 | Exception translation inside every adjacency scan and successful push changes code generation relative to the original noexcept scanner. | Moving exception translation to a whole-search boundary can remove repeated checks while preserving allocation-failure propagation. | A diagnostic ablation gives no gain, or a safe whole-search implementation cannot preserve behavior and improve matched endpoints. | Inspect generated code; compare a narrowly scoped diagnostic and then, only if justified, a safe candidate. Diagnostic removal of exception handling is never a releasable repair. |

The four mechanisms can interact. For example, a cycle first pays recognition,
then usually selects the binary fallback after a narrow prefix. Comparing only
the final queue name cannot attribute all elapsed time to the queue. If needed,
H1/H3 use a 2x2 targeted comparison on the two fixed endpoints and their controls.
Do not silently change the fixed public operation to a preprocessed kernel.

Release-object inspection before timing found no standalone adjacency-scanner
symbol: the scanner is already inlined. An explanation based on an extra
out-of-line scanner call is therefore unsupported. This does not establish
whether exception checks, aliasing or surrounding code generation matter;
those remain unmeasured hypotheses. The object hash, exact command and symbol
observations are in `results/scanner-inlining-inspection.json`.

## Headroom and numerical constraints

The original cycle produces 16 independent rows of 100,000 binary64 distances,
12.8 MB of logical output per call. Recognition can save only its actual
preprocessing fraction; it cannot eliminate the per-row searches by itself.
The bounded positive control produces 384x384 binary64 distances, 1,179,648
logical bytes, even when its limit reaches relatively few vertices. These are
logical output sizes, not measured memory-traffic lower bounds. Allocation,
first-touch behavior, validation, transpose construction and output disposal
remain in the endpoint.

No physical bandwidth speedup bound is claimed before measuring a matched
materialization control. The historical approximately 10x geometric mean is
strongly affected by zero-cost structural cases; it is not the acceleration
available on a positive-weight sparse graph. A 25-50x primary aggregate is a
stretch requiring independently established headroom, not a premise.

The queue-repair correctness obligation is the same ordered relaxation
recurrence with the same strict-improvement and cutoff tests. Both queues must
extract minimum labels; tied predecessors may differ legally. A whole-search
C++ boundary, if tested, must preserve arbitrary supported input strides,
source shapes, duplicate-source initialization, NaN and infinite limits,
negative-weight fallback behavior, exceptions, and Johnson/Yen callers.

Zero-component arguments refer to source rows, not column symmetry. Removing
zero edges from a source-to-target addition sequence preserves its rounded
label; reversing or regrouping positive additions may not. The independent
oracle enumerates simple paths using source-order binary64 addition. It covers
all four-vertex absent/zero/one undirected graphs and broad floating-point
witnesses, without treating baseline agreement alone as a proof.

All keep/reject decisions remain pending until full-build pilot and causal data
exist. No production source change has been made at this registration point.

## Prospective exploratory addition: rounded minimum-edge pruning

Registered on 2026-12-16 after the original phase profile and before any
prototype build or timing. This is one additional hypothesis, H5, beyond the
four attribution experiments. Those four comparisons are completed first.
The original 88 cases and the separately frozen 33 neighboring controls keep
their definitions, inputs, weights and endpoints.

For a public weighted all-pairs query with a finite nonnegative cutoff and
verified nonnegative stored weights, compute the minimum non-NaN edge weight
`m` once. If the actual binary64 sum `d + m` exceeds the cutoff, monotonicity
of addition implies that no outgoing edge from label `d` can yield an allowed
relaxation. A successfully improved terminal distance and predecessor can be
written without enqueueing that label. A later strictly shorter label must
still be enqueued when its sum with `m` is allowed. Zero minimum disables the
pruning; NaN or infinite limits retain the existing path. Negative-weight,
unweighted, explicit-source and min-only calls retain the existing path.

Use the actual rounded addition. Subtraction is not equivalent: with `d=1`,
`m=2**-53` and cutoff 1, `d+m` rounds to 1 and remains allowed, whereas
`cutoff-m` is below 1. An all-pairs three-vertex chain with those weights must
retain distance 1 from its first to last vertex. Zero, NaN/+inf, subnormal,
overflow and nextafter cutoff witnesses, plus a later shorter rediscovery,
are required before acceptance. No predecessor or source-owner store may be
lost when enqueue is omitted.

The amortized cost is one O(E) minimum scan against repeated bounded searches;
there is no new preprocessing on explicit-source queries. The mechanism can
save terminal adjacency scans and queue operations when `m` is material
relative to the cutoff. It should give little benefit when `m` is tiny or
zero; those controls can falsify an indiscriminate dispatch. There is one
prototype and one fixed neighboring-control campaign, not an open-ended
threshold search. Rejected code and evidence remain recorded.

### H1 prospective repair and negative control

The four fixed attribution comparisons completed at 00:25:31 UTC. On the
cycle, disabling forest recognition has a 0.9442 candidate/previous paired
point ratio; disabling zero-component preparation, which does not execute on
that endpoint, has a 0.9549 ratio. That negative-control shift prevents
attributing the whole forest-ablation difference cleanly to recognition.
The independent phase stamps locate about 2.067 ms in forest recognition on
that rejected cycle, but only fresh frozen comparisons can qualify a repair.
The unchecked-exception variant is unsafe and remains rejected regardless of
its 0.6819 bounded-positive point ratio. None of these three-block exploratory
comparisons substitutes for the fixed 30-block final gate.

The bounded H1 repair first checks whether every vertex has at least two
*distinct finite non-self neighbors* in the undirected graph. A forest must
have a vertex of degree at most one, so a successful check proves the graph
has no tree components. It can then bypass the full forest-recognition walk
and its scratch arrays. The check stops after finding two distinct neighbors
in a row and stops the entire check as soon as a leaf or isolated vertex is
found. Opposite arcs and raw parallel edges to the same neighbor count once;
self-loops, NaNs and infinities do not count. This preserves symmetric tree
and star dispatch, unlike a stored-degree test. It changes only dispatch to
the existing exact heap path, never graph weights or outputs.

The original 33 neighboring controls remain unchanged. Four separately
registered leaf controls are added before timing: a symmetric random tree,
symmetric star, raw duplicated tree edges and a tree with a self-loop.
Their frozen input inventory is `results/forest-leaf-inputs-v2.json`; the
first inventory invocation failed on an extraneous candidate-manifest
argument in inventory-only mode and is preserved separately. The validation
loop now checks only active worker manifests. These four controls are not
added to the original 24/64/88 benchmark denominators.
