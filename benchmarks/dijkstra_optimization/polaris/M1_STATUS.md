# POLARIS-M1 checkpoint

Updated 2026-12-15 23:39:20 UTC. Owner: inherited GPT-6 Astra Pro authoring agent;
provider API revision not exposed. Root is sole integrator and remote writer.

## Complete current-pair evidence

Matched upstream baseline is `18418aeb2af9430bf4ef8c644202b8bb48d5f73e`.
Initial fork source is merge `7c5b12b5315e94d0c35f8b79400e0ff2d51a1659`.
All four production paths remain unchanged in the M1 worktree. Exact source
and binary hashes, actual imports and artifact hashes are recorded in
`results/full-build-pair-validation.json`.

Both ordinary Meson release configurations, complete installed-target builds
and ordinary installations passed. The verified closure includes all 111
installed targets, 116 outputs and their dependencies, while omitting only
the unused second HiGHS archive. This is a full-package build, not literal
Ninja-all completion. Both use GCC/G++ 14.2, Python 3.12.16, Cython 3.3.2 and
scoped OpenBLAS. Meson selected NumPy 2.2.4 C headers through pkg-config;
both actual runtimes use NumPy 2.3.5. Current source needs no Fortran compiler.

| Gate | Candidate | Baseline |
| --- | --- | --- |
| Actual full-prefix imports, including unrelated compiled subpackages | Passed | Passed |
| Complete installed csgraph collection | 1,684 | 1,406 |
| Passed tests | 1,655 | 1,377 |
| Existing optional DOK xfails | 29 | 29 |
| Failures / ordinary skips | 0 / 0 | 0 / 0 |

The historical 58 optional sparse skips became 29 passes and 29 existing
expected failures with actual `sparse` 0.19.3. Their static reason mentions
an older release; it is not the installed version. Candidate's first suite
warned that timeout-plugin autoload was disabled. The affected matching
regression separately passed with `pytest_timeout` enabled. Baseline's full
suite enabled it, and final frozen-source suites will enable it throughout.

The complete candidate passed all 3,216 independent simple-path-oracle
checks. The two complete installations passed all 6,000 differential cases,
including 1,200 zero-component and 800 forest cases. All 88 candidate input
hashes match the exact historical benchmark inventory generated under
SciPy 1.17. Current upstream's `random_state` to `rng` benchmark edit remains
distinct; the runner loads the exact historical definitions and preserves
public-call input representation.

## Pilot and next causal work

The registered four-process-pair pilot completed in 17.64 seconds with exact
input and distance agreement. Its paired geometric candidate/baseline time
ratios are 1.0809 for the original cycle control and 1.1407 for bounded
positive all-pairs. These are pilot observations, not final claims.

The preregistered precision rule selects 30 final process pairs for both
endpoints, with forecast relative margins of 3.2414% and 2.3031%. The desired
2% planning precision was not achieved within the registered sample ceiling.
`M1_FINAL_PROTOCOL.md` fixes the final 30-pair and unreduced 88-case protocols
before any causal candidate timing. Keep both descriptive ratio-of-medians
and paired-log inference estimands separate.

No production repair is accepted yet. Next source task: finish the bounded
phase-profile and four-mechanism ablation generator. After M2 releases its
quiet qualification window, compile and install those diagnostic candidates
through the existing ordinary Meson build, retaining the original complete
candidate prefix. Unsafe exception-check removal is diagnostic only.

## Resource limitations and active state

There are no active M1 builds, tests or timings at this checkpoint. M2 owns
the next quiet timing window; only source/docs analysis proceeds here.

The initial default-all runs were deliberately interrupted after inspection
found a redundant uninstalled archive. Their aggregate compiler RSS is
unknown. The first resumed monitor also omitted Ninja's separate compiler
process groups. Candidate build completion is valid, but its recorded 30 MB
peak is invalid as compiler-memory evidence. No no-op rebuild is substituted
for that missing observation.

The corrected monitor follows descendants and the child session, and its
separate-process-group control passed. The corrected baseline phase peaked
at 3,599,679,488 sampled bytes. Adding the largest concurrent candidate-check
sample gives 4,152,332,288 bytes, below 4 GiB for those recorded samples.
This is not a hard continuous-time bound. The first input inventory hit its
temporary 0.5 GiB cap at 66 cases; the preserved retry after compilation used
a 3 GiB ceiling and matched all 88 cases. All interruptions, failed controls,
partial records and corrections remain visible.

The initial M1 batch began at 21:47:51 UTC. Root extended the finite local
campaign ceiling to 02:30 UTC on 2026-12-16 specifically to reserve a real
final-source full Clang build, installation and suite. No paid spending is
allowed. Scoped Debian Clang 19.1.7 has passed executable/version checks;
no Clang SciPy build or runtime gate has yet passed. Estimate 30–50 minutes
for its full installed-target build, with uncertainty. It is not replaced
by a focused extension check.

Remaining gates are causal diagnosis/repair or visible tradeoffs, final
frozen-source correctness, the 88-case confirmation, the 30-pair original
regression bounds, full Clang qualification, updated patch export and the
unsent human-reproduction packet. Human execution and another architecture
remain pending. Historical `release-*` and `delivery-*` evidence is unchanged.
