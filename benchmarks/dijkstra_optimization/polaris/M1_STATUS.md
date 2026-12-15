# POLARIS-M1 checkpoint

Updated 2026-12-15 at 23:00 UTC, during the full-build batch. Owner: inherited
GPT-6 Astra Pro authoring agent; provider API revision not exposed.

## Verified state

- Fork continuation source is merge `7c5b12b5315e94d0c35f8b79400e0ff2d51a1659`.
  Matched baseline is parent `18418aeb2af9430bf4ef8c644202b8bb48d5f73e`.
  Only the four intended production paths and the historical dossier differ.
- All four production paths remain unchanged in the M1 worktree.
- Both ordinary Meson configurations passed with the same release options,
  GCC/G++ 14.2, Python 3.12.16, Cython 3.3.2 and scoped OpenBLAS. Meson selected
  NumPy 2.2.4 C headers through system pkg-config; both runtimes use NumPy
  2.3.5. These are distinct version fields in the final manifests.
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
`../m1-install-candidate`. Complete installed-target compilation is active
in tool session 89304, one job, CPU affinity 4-7. Its raw log is
`results/candidate-installed-build-v2.log`.

Baseline source: `/workspace/scratch/0c12673a9383/scipy-m1-baseline`, detached
at the matched upstream parent. Baseline build: `../m1-build-baseline`;
install target: `../m1-install-baseline`. Complete installed-target compilation
is active in tool session 14253, two jobs, CPU affinity 4-7. Its raw log is
`results/baseline-installed-build.log`. The three-job combined ceiling is
retained. New per-group sampled stop thresholds are 1.5 GiB for candidate
and 2.5 GiB for baseline. The sum of their final sampled peaks will give a
conservative overlap bound; sampling cannot bound unsampled transient spikes.

The original default-all sessions 65363/5040 were deliberately canceled after
inspection found a second unused, uninstalled HiGHS archive. Tool cancellation
ended the monitoring processes before their final RSS records were written.
Their aggregate peak is unknown, so the original interval cannot establish
compliance with the 4 GiB aggregate target. Original raw logs remain intact.

The approved replacement selects all 111 installed targets, 116 installed
outputs and their complete dependencies. It also retains the other default
ancillary archive. The only omitted 237 commands build the unused second
HiGHS archive; dependency queries show its sole consumer is phony `all`.
Exact inventories and compressed command lists are retained. This is a full
package build, not literal default Ninja-all completion. A first closure
guard attempt rejected omission of the ancillary ILP64 archive before any
compilation; its failure is retained, and the corrected selection includes it.

The initial batch started at 21:47:51 UTC. The root campaign ceiling allows a
concrete qualification extension until 01:42 UTC on 2026-12-16. Source
changes, causal timings, full suite, full differential gate and final timing
campaign are pending. No new optimization or speedup is claimed.

## Next action and gates

Wait for each full compilation, then run ordinary `meson install --no-rebuild` into its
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
