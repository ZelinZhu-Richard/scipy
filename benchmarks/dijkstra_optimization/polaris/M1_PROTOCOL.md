# POLARIS-M1 qualification protocol, revision 1

Registered 2026-12-15 before new measurements. Owner: the inherited
GPT-6 Astra Pro authoring agent in ChatGPT. Provider API revision is not
exposed. The requested GPT-6.3 label is not an observed execution identity.

## Task and fixed comparison

Task `POLARIS-M1-normal-build-and-regressions` starts from fork commit
`7c5b12b5315e94d0c35f8b79400e0ff2d51a1659`, retaining its existing merge.
The matched current baseline is its upstream parent
`18418aeb2af9430bf4ef8c644202b8bb48d5f73e`. Inspection finds exactly four
production-path differences plus the historical optimization dossier.
Production paths are `_shortest_path.pyx`, `dijkstra_radix_heap.h`,
`test_shortest_path.py`, and `sparse_csgraph_dijkstra.py` in their existing
directories. No other upstream change is attributed to this optimization.

Editable worktree: `/workspace/scratch/0c12673a9383/scipy-m1`, branch
`polaris/m1-20261215`. Baseline worktree:
`/workspace/scratch/0c12673a9383/scipy-m1-baseline`. Root is sole integrator.
This worker makes no remote writes. Upstream SciPy is read-only.

Initial batch: at most two hours starting 21:47:51 UTC, no paid resources,
at most three compiler jobs and 4 GiB aggregate monitored build RSS.
Builds/tests use CPUs 4-7; timed work uses CPU 2 after coordination.
Dependency setup and compilation count toward the batch. Historical results
are immutable. Public new records live in this directory; no private study
data belongs here.

Resource accounting amendments: the first default-all runs had separate
sampled ceilings of 4 GiB and 1.25 GiB. Explicit tool cancellation terminated
their monitors before a final peak record was written. The first resumed
runs used 1.5/2.5 GiB thresholds, but their monitor filtered only the root
process group. Ninja's separate compiler process groups were omitted. Those
intervals have unknown aggregate compiler RSS; the completed candidate's
30 MB group-only value cannot certify the memory gate. Preserve that result
as build completion with invalid compiler-memory accounting.

The corrected monitor follows the live descendant tree and child session,
including changed process groups. A controlled child allocating memory in a
new process group verifies inclusion and termination. The baseline resumed
with three compiler jobs and a 3.5 GiB sampled ceiling. Concurrent candidate
install/test commands use a 0.5 GiB ceiling. Report the sum of valid sampled
peaks as a conservative overlap bound. Sampling at 0.2 seconds does not
impose a hard cap against transient unsampled spikes. Preserve any observed
aggregate-target deviation. The root campaign ceiling permits this
M1 qualification to continue beyond the first batch. On 2026-12-15 the root
extended the finite local ceiling from 01:42 to 02:30 UTC on 2026-12-16 to
reserve an actual final-source complete Clang build, installation and suite.
This addresses an accessible mandatory portability gate, with no paid
spending and no substitution of a focused-extension check. Other controls
and evidence gates remain unchanged.

Build-route amendment, authorized before resumption: current Meson creates
two HiGHS archives. The second, `subprojects/highs/highs/libhighs.a`, is neither
installed nor consumed by any target except the phony `all` target. Use the
full dependency closure of every installed target, retaining the other
default ancillary archive, followed by ordinary `meson install --no-rebuild`.
Both builds have 111 installed targets and 116 installed outputs. Their
selected closures contain 1,039 commands; the only omitted 237 commands
build that unused second HiGHS archive. Keep exact inventories, dependency
queries and command lists. This is a full-package build through ordinary
Meson/Ninja targets, not literal completion of the default Ninja-all target.

## Required gates

1. Two ordinary supported Meson full-package builds and installations using
   the verified installed-target closure above, identical options,
   dependencies, compiler and full-source baseline/current candidate.
2. Verify actual package/extension imports, source and binary hashes, build
   configuration, tool versions, affinity and thread limits. No replacement
   of modules from another SciPy installation is permitted.
3. Complete installed csgraph tests, including supported optional `sparse`
   coverage, with collection and skip reasons. Check shared Johnson/Yen
   behavior in that suite. Additional numerical checks retain legal tie
   freedom and independently validate predecessor paths.
4. Preserve all 24 original primary cases and 64 added controls. Record the
   upstream `random_state=42` to `rng=42` benchmark edit explicitly. Current
   matching and historical-input reproduction are separate comparisons.
   The extra-slow gate is `SCIPY_XSLOW=1`, verified in the actual benchmark.
5. Diagnose the original cycle and bounded-positive controls, then qualify
   any repair with causal ablations, neighborhoods and frozen final source.
6. Record second-compiler availability, memory scope, source export and an
   unsent external-human reproduction packet. Missing platform or human
   evidence remains pending.

## Measurement endpoint and precision pilot

Use the existing public benchmark call, including validation, conversions,
allocation, preparation, output construction and disposal. Graph generation
is outside timing. Full baseline and candidate installations run in separate
processes; graph hashes, parameters and representation must match. Set
OpenBLAS/OMP/MKL thread counts to one and fix CPU affinity to 2. Warm each
endpoint symmetrically, disable cyclic GC only during timed batches and
retain all observations. Alternate or deterministically randomize pair order.
Record process-level blocks separately from inner timing repetitions.

Pilot: four fresh process pairs for the two material endpoints, three paired
samples per process pair, 0.10-second batch target, two warmups. Pilot samples
are not final evidence. Use their between-process log-ratio standard deviation
to select the final number of process pairs before final measurement, bounded
between 12 and 30 for these endpoints. Register the resulting fixed count and
precision prediction before final execution; do not stop on a favorable bound.

For an endpoint, compute each process pair's log of the ratio of mean elapsed
time per call (candidate divided by baseline). The primary regression decision
uses the one-sided 95% Student-t upper confidence bound on mean log ratio,
exponentiated. The target is an upper bound at most 1.05 on each original
material endpoint. This is a project target, not upstream policy. Log-ratio
normality is an approximation; report raw process means and a process-block
bootstrap sensitivity interval. An interval wider than the precision target
is inconclusive, not a pass. Failures are retained; infrastructure interruption
invalidates only the entire interrupted process block, with a recorded reason.
No observation is excluded for being slow.

The descriptive per-case speedup is the ratio of median process mean call
times. The inferential point estimate is the geometric mean of the paired
process time ratios. Label these different estimands explicitly; attach the
regression confidence bound only to the paired-log-ratio estimate.

The final 88-case campaign retains at least three independent process pairs
and at least three samples per pair, with a 0.05-second batch target and the
same endpoint. Report equally weighted primary geometric mean (denominator
24), primary median/min/max, family geometric means, the separate 64-control
aggregate and the separate 88-case aggregate. Samples can exceed the batch
target when a single original call takes longer. Intervals are resampled at
the process-block level, not by pretending inner loops are independent.

## Finite causal campaign

After full-build baseline data, rank at most four mechanisms: rejected-forest
recognition cost, bounded positive graph component discovery, radix/binary
queue selection and remaining preparation/allocation overhead. Measure the
two original endpoints first. A profile proposes a cause; disable only the
suspected mechanism in an isolated candidate to establish a causal ablation.
For interactions use the smallest necessary two-factor comparison.

Neighbor controls cover cycle/tree plus one edge, smaller/larger sizes,
narrow/broad frontier, unique/duplicate source sets, finite cutoffs around
reachable distances and both sides of changed dispatch bounds. A repair must
follow an input property or cheaper equivalent computation, preserve the API,
exact distance checks and legal predecessor/source outputs, and justify its
memory behavior. Reject a hypothesis if the ablation removes no relevant
cost, violates semantics, or causes an adverse neighboring regression.
No production source change occurs before baseline/pilot evidence.

The required primary target is at least 10x geometric-mean speedup across all
24 equally weighted primary cases. A result below 10x does not pass, including
a near miss. Report process-block uncertainty separately and keep an interval
that crosses the threshold visible. The material regression bound is also a
required target. Existing 100x/1000x structural gains are
reproduction targets, not new discoveries. New positive-weight 10x or primary
25-50x gains are stretch hypotheses requiring measured headroom. Required
output is 8kn logical bytes for k rows and n vertices; physical bandwidth
arguments must include the actual materialization endpoint and state their
assumptions. Stop optional tuning after this finite campaign or the batch
ceiling, preserve an exact resumable checkpoint and do not weaken gates.

Source file and binary SHA-256 values are authoritative evidence identities.
Publication may create different Git commit metadata; a published commit must
resolve to the same assessed source tree and source hashes before its gates
are reused. A commit label alone never proves that a measured binary matches.

The four-pair pilot is complete. Its exact analysis selects 30 fresh process
pairs for both original material endpoints. See `M1_FINAL_PROTOCOL.md` for the
frozen confirmation count, predicted margins and the unreduced 88-case plan.
