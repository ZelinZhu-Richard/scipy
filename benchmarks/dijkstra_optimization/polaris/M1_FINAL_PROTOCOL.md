# M1 final confirmation registration

Registered 2026-12-15, after the precision pilot and before any
causal candidate timing or final confirmation. This supplements
`M1_PROTOCOL.md`; it does not convert pilot observations into final evidence.

## Fixed sample counts and decisions

The pilot completed four independent process blocks, three paired samples
per block, a 0.10-second batch target and two warmups. Its exact input and
distance checks passed for both original endpoints. The saved records are
`results/full-build-regression-pilot.json` and
`results/full-build-regression-pilot-analysis.json`.

| Original endpoint | Pilot paired log-ratio SD | Fixed final blocks | Predicted one-sided relative margin |
| --- | ---: | ---: | ---: |
| `DijkstraForests.time_multiple_sources(kind='cycle')` | 0.1028292621 | 30 | 3.2414% |
| `DijkstraComponentPolicy.time_all_pairs(kind='positive', limit=0.5)` | 0.0734005247 | 30 | 2.3031% |

The preregistered rule reached its 30-block ceiling for both endpoints. Its
predicted margin is wider than the required 2%; this limitation remains
visible. Pilot variance is estimated from only four blocks and is not a
guarantee of final precision. Do not continue sampling until a bound passes.

The final material-endpoint run uses exactly 30 fresh process blocks, three
paired samples per block, a 0.10-second batch target and two warmups. Use
one-sided 95% Student-t bounds on process-pair mean log candidate/reference
time ratios, plus the registered 10,000 process-block bootstrap sensitivity
calculation. Each original endpoint must have an exponentiated upper bound
at most 1.05 against the matched upstream baseline. This is an individual
endpoint criterion, not a familywise 95% confidence claim. An unfavorable or
insufficiently precise result is retained and reported; no undocumented
waiver is permitted.

Prospective precision clarification, 2026-12-16, before final timing: retain
both original requirements as hard criteria. The relative one-sided margin,
`upper_ratio / paired_point_ratio - 1`, must also be at most 0.02 for each
original material endpoint. A bound at most 1.05 with a wider margin remains
inconclusive under the registered precision rule. Report the threshold and
precision decisions separately. All 30 blocks remain fixed; no extra sampling
or threshold waiver follows an unfavorable result.

## Full inventory and point estimates

The final full run uses all original 24 primary cases and all 64 existing
added controls, three fresh process blocks, three paired samples per case,
a 0.05-second batch target and two warmups. Case definitions, inputs, weights
and public-call endpoints remain unchanged. Check all input hashes against
the frozen historical inventory in every participating installation.

If the final implementation differs from the initial full candidate, include
that preserved initial installation as a third implementation in the same
three-block run. This supplies current-baseline, previous-candidate and final
candidate comparisons without erasing the first candidate. Otherwise use
the two distinct implementations. Rotate execution order deterministically,
retaining the complete order and every raw sample in the result.

The descriptive per-case speedup is the baseline median process mean divided
by the candidate median process mean. The primary headline is the equally
weighted geometric mean of those 24 per-case ratios and must be at least
10.0. A near miss fails that target. Report primary median/minimum/maximum,
each workload family, the separate 64-control aggregate and the separate
88-case aggregate. Do not change denominators to improve the result.

The inferential companion uses paired process-mean log ratios. Compute each
aggregate's equally weighted mean case log ratio inside a process block,
then perform inference across those blocks. This retains dependence among
cases measured in the same process block. Label its point estimate separately
from the descriptive ratio of medians, and attach its interval only to that
paired-log estimate. Keep an interval crossing the 10x threshold visible.

## Freeze and resource obligations

No accepted production repair exists at registration. The initial full
candidate retains source SHA-256 `c58a847e1764842c8876d953562ccde1ecba3ecef3beb7c1aa80bf3e990cf3e1`
and header SHA-256 `ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede`.
The full-pair correctness checkpoint is
`results/full-build-pair-validation.json`. It is invalidated for any changed
production input until the corresponding frozen-source gate is rerun.

Causal variants remain separate diagnostic installations. In particular,
removing C++ exception translation is an unsafe diagnostic, never a release
candidate. The finite campaign may accept a repair only after its input
property, numerical argument, isolated effect and adverse neighborhood have
been checked. Preserve rejected candidates and their evidence.

Final timing uses CPU 2 and single-thread BLAS/OMP/MKL settings, with no
concurrent compilation, tests or other project timing. Final source is then
also compiled through the complete installed-target closure using scoped
Clang 19.1.7, ordinarily installed, and tested. Compiler-specific failures
remain visible. Root extended the finite local deadline to 02:30 UTC on
2026-12-16 to reserve this real portability gate; no paid compute is allowed.
The corrected descendant/session monitor records sampled RSS, which does
not establish a hard cap against unsampled transient spikes.

## Close-out scheduling amendment

On 2026-12-16, before final measurements, root extended the finite
close-out ceiling prospectively to 03:00 UTC. The reason is the accessible full
Clang qualification plus the fixed M1 confirmation and already frozen M2
qualification/audits. This permits no additional optimization trials, favorable
stopping or paid compute. Clang qualifies the frozen final source by a full
installed-target build, ordinary import and runtime suite; the matched GCC
baseline already has its independent full-build gate. No second-compiler
performance comparison is claimed.
