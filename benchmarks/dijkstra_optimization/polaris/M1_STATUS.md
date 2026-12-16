# POLARIS-M1 checkpoint

Updated 2026-12-16 after final builds, correctness gates and fixed measurements.
Authoring agent: inherited GPT-6
Astra Pro; provider API revision is not exposed. Root is sole integrator and
remote writer. No requested GPT-6.3 execution is claimed.

## Current result

Final source is frozen in `results/m1-final-source-freeze-v3.json`. The core
is `fa62ff1a44dfdc1056f5515cc111a634a7b820aa8bf453b53b6c6b7a6cc2a8dd`;
the radix header is unchanged. Two repairs are retained with a partially
qualified performance result: distinct-neighbor forest rejection and
rounded minimum-edge pruning for bounded all-pairs queries. Their arguments,
fixed attribution results, adverse controls and rejected variants are in
`M1_CAUSAL_RESULTS.md` and `M1_NUMERICS.md`.

| Final GCC gate | Result |
| --- | --- |
| Ordinary full installed package imports | Passed |
| Installed csgraph collection | 1,702 |
| Passed tests | 1,673 |
| Existing optional DOK xfails | 29 |
| Failures / ordinary skips | 0 / 0 |
| Full-install exact differential cases | 6,000 passed |
| Independent source-order numerical cases | 3,216 passed |
| Additional bounded-label witnesses | 192 passed |

The final complete-package gate is `results/final-gcc-v3-qualification.json`.
Its binary SHA-256 is
`3401fe4da54e4e492c00cef837b91f103bdf267974d5582ba461dfc91424e4d0`.
The first final test invocation had an undefined `csr_array` name in the 18
new tests. That test-only error, failed package, full logs and initial freeze
records are preserved; the core binary was unchanged by its correction.

## Build and baseline scope

Matched upstream baseline is `18418aeb2af9430bf4ef8c644202b8bb48d5f73e`;
the initial fork is merge `7c5b12b5315e94d0c35f8b79400e0ff2d51a1659`.
The independent baseline full installation passes 1,377 tests plus 29 existing
xfails. The preserved initial candidate passes 1,655 plus 29 xfails. Their
full-pair provenance remains `results/full-build-pair-validation.json`.
Both ordinary Meson release builds include all 111 installed targets, 116
outputs and their dependency closures. Only the independently verified unused
second HiGHS archive is omitted. This is a full-package installed-target build,
not literal default Ninja-all completion.

Both GCC builds use GCC/G++ 14.2, Python 3.12.16, Cython 3.3.2 and scoped OpenBLAS.
Meson selected NumPy 2.2.4 C headers through pkg-config; runtimes use NumPy 2.3.5.
Current source requires no Fortran compiler. Actual optional sparse is 0.19.3;
upstream's retained DOK xfail reason mentions 0.15.1. Keep those facts distinct.

The full Clang 19.1.7 final-source pipeline passed at 00:54:51 UTC. Its
1,039 selected compile commands took 851.98 seconds with two jobs on CPUs 4–5.
The ordinary full installation passed 1,673 tests plus 29 existing xfails,
3,216 independent numerical cases and 192 bounded witnesses. Compile sampled
descendant RSS peaked at 2,040,262,656 bytes. Adding the concurrently reported
M4 archive peak gives a conservative sum of sampled peaks of 2,643,849,216
bytes, which is not a joint hard cap. See `results/final-clang-validation.json`.
No second-compiler performance claim is registered.

## Timing status and limitations

All 88 historical input records match across the original full installations.
The historical benchmark uses `random_state=42`; merged current upstream uses
`rng=42`. These ASTs are not historically identical. Final timing consumes
the exact historical module and checks every generated input against its
frozen inventory while retaining the LIL public-call representation.

The four-block precision pilot selects exactly 30 final process blocks for
both original material regressions. The one-sided 95% upper time ratio must
be <= 1.05 and its relative margin must separately be <= 2% for a pass. Neither
criterion is waived. The full 88-case run has three blocks and three samples,
with the original 24 primary and 64 control denominators. It compares upstream,
preserved candidate and final candidate. The primary geometric-mean target
is >= 10.0 exactly. Final measurements are complete. The primary descriptive
geometric mean is 11.295986x; the paired primary lower bound is 10.355422x.
The dedicated cycle
certificate and both endpoint precision requirements are not met. See
`M1_FINAL_REPORT.md` and `results/final-m1-gate-matrix.json`.

Four adverse exploratory point controls remain explicit in the causal report.
The dedicated 30-block cycle remains 6.795% extra time with upper ratio 1.104455.
Both material endpoints exceed the required 2% relative precision margin.
No universal non-regression or fully qualified M1 claim is justified.

## Resources, failures and remaining work

The initial process-group RSS monitor missed Ninja compiler child groups.
Candidate aggregate compiler RSS for that phase is UNKNOWN; successful builds
cannot retroactively certify it. Corrected monitoring follows descendants and
the child session. The recorded baseline sampled peak is 3.35 GiB; concurrent
candidate checks add at most 0.515 GiB in the recorded phase. These are sampled
bounds, not a joint hard guarantee against unsampled spikes. See
`results/resource-accounting-correction.json`.

All diagnostic build failures, incomplete inventories, import-path mistakes,
unsafe exception-removal diagnostics and final test-definition failure are
retained. Root prospectively extended the finite close-out ceiling to 03:00 UTC
on December 16 solely for mandatory full Clang, fixed final measurement and
frozen M2 qualification/audits. No additional optimization trials or paid
spending are authorized. Clang and all fixed M1 measurements are complete.
M1 compute was released
to M2 after the independent verification handoff. No further tuning or
performance samples are planned. External human or other-architecture
reproduction is not completed and must not be represented as passed.
