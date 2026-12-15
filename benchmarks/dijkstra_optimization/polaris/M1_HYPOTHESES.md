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
