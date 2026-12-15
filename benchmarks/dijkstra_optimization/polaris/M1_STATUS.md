# POLARIS-M1 checkpoint

Updated 2026-12-15, during the first full-build batch. Owner: inherited
GPT-6 Astra Pro authoring agent; provider API revision not exposed.

## Verified state

- Fork continuation source is merge `7c5b12b5315e94d0c35f8b79400e0ff2d51a1659`.
  Matched baseline is parent `18418aeb2af9430bf4ef8c644202b8bb48d5f73e`.
  Only the four intended production paths and the historical dossier differ.
- All four production paths remain unchanged in the M1 worktree.
- Both ordinary Meson configurations passed with the same release options,
  GCC/G++ 14.2, Python 3.12.16, NumPy 2.3.5, Cython 3.3.2 and scoped OpenBLAS.
  Current SciPy source requires C/C++/Cython; no Fortran compiler is required.
- The historical primary class ASTs agree between old baseline and old
  candidate. Current primary class ASTs agree between current baseline and
  current candidate. Historical and current Dijkstra generators differ in
  the RNG keyword, so the qualification runner uses the exact historical
  source and checks all generated input hashes.
- All 88 historical input records were generated under installed SciPy 1.17.
  Transport diagnostics passed 60 differential cases and one benchmark case.
  The independent simple-path oracle passed 3,216 checks under installed
  SciPy 1.17. These are harness checks, not current-candidate qualification.
- Optional `sparse` 0.19.3 and Numba 0.68.1 are installed for the actual suite.
- No usable second compiler executable was initially present. Scoped Debian
  Clang 19.1.7 now runs after package-hash verification. Its initial truncated
  download and successful bounded retry are preserved. No Clang SciPy build
  or runtime gate has yet passed.

## Active jobs and locations

Candidate source: `/workspace/scratch/0c12673a9383/scipy-m1`, branch
`polaris/m1-20261215`. Candidate build: `../m1-build-candidate`; install target:
`../m1-install-candidate`. Full compilation is active in tool session 65363,
two jobs, CPU affinity 4-7. Its raw log is `results/candidate-build.log`.

Baseline source: `/workspace/scratch/0c12673a9383/scipy-m1-baseline`, detached
at the matched upstream parent. Baseline build: `../m1-build-baseline`;
install target: `../m1-install-baseline`. Full compilation is active in tool
session 5040, one job, CPU affinity 4-7. Its raw log is
`results/baseline-build.log`. The three-job combined ceiling is retained.
Each monitor records aggregate process-group RSS. The sum of recorded peaks
will give a conservative bound for overlapping builds; no stronger unsampled
memory guarantee is claimed.

The initial batch started at 21:47:51 UTC and is limited to two hours. Source
changes, causal timings, full suite, full differential gate and final timing
campaign are pending. No new optimization or speedup is claimed.

## Next action and gates

Wait for each full compilation, then run its ordinary `meson install` into its
separate prefix. Verify package and extension imports with
`full_build_manifest.py`, run the complete installed csgraph suite including
optional sparse coverage, and compare historical input hashes. Notify all
agents when compilation stops and coordinate a quiet CPU-2 timing window.
Then run the registered four-pair material-regression pilot, analyze precision,
and execute the finite causal campaign before freezing final source.

Full normal builds/imports, csgraph coverage, matched full timing, regression
causes/repairs, full-candidate numerical witnesses, memory accounting and
second-compiler qualification are all **pending**. Human review and another
architecture are also pending. A completed setup log is not a completed build.
Historical `release-*` and `delivery-*` evidence remains untouched.
