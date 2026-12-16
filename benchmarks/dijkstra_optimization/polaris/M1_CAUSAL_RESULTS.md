# M1 causal results and final freeze

These are exploratory attribution and neighboring-control results. The completed fixed-source headline and regression decisions are in `M1_FINAL_REPORT.md`; the original descriptive targets pass, while the additional regression/precision certificate is not met. No diagnostic exception-removal code is retained.

## Original four attributions

All variants use full ordinary GCC installations, the original two public-call endpoints, three fresh process blocks, three paired samples per block, a 0.10-second target, two warmups and CPU 2. Inputs and exact distances match the frozen historical inventory. The point estimator below is the geometric mean of process-paired mean time ratios against the preserved initial candidate.

| Variant | Cycle extra-time ratio | Bounded-positive extra-time ratio | Disposition |
| --- | ---: | ---: | --- |
| Disable forest recognition | 0.9442 | 0.9169 | Recognition cost motivates distinct-neighbor dispatch |
| Disable zero components | 0.9549 | 1.0062 | Rejected: small preparation share; no bounded benefit |
| Force binary queue | 0.9521 | 0.9880 | Rejected: no clear bounded benefit |
| Remove push exception translation | 0.9805 | 0.6819 | Unsafe diagnostic, rejected for production |

The zero-component branch does not run on the cycle. Its 0.9549 ratio is a negative-control shift, so the entire forest-ablation gain cannot be attributed cleanly to recognition. Code generation and short-run noise remain possible causes. Independent phase profiling locates about 2.067 ms in forest recognition and only 0.065 ms in zero-component preparation on the relevant endpoints. The profile includes only the two non-early-return routes.

## One registered exploratory bounded-label prototype

H5 was registered after the four mechanisms and before its build/timing. It computes a nonnegative minimum edge once for finite-cutoff all-pairs calls, preserves every improved output, and omits a queue entry only when its actual rounded next extension exceeds the cutoff. This retains exception translation and source-order binary64 semantics. A 192-case independent witness family and preliminary 5,600-case differential run passed before the screen.

H5 alone gives a 16.059x paired point speedup against the upstream baseline on the original bounded-positive endpoint and 18.672x against the preserved candidate. The cycle ratio against the preserved candidate is 1.0045, an unaffected control. These three-block results are not final confidence-qualified claims.

## Fixed 33 neighbors and four separate leaf controls

The original 33 definitions remain frozen. Four additional controls, registered before timing, preserve symmetric tree/star dispatch and duplicate/self-loop handling. Each screen has three fresh blocks, three paired samples, a 0.02-second target and two warmups. The table lists candidate/reference time ratios, so smaller is faster. All input/output checks pass. These controls are outside the original 24/64/88 denominators.

| Control | Versus initial candidate | Versus baseline |
| --- | ---: | ---: |
| `cycle_n25000_distinct` | 0.9035 | 1.0234 |
| `cycle_n50000_distinct` | 0.6892 | 1.0557 |
| `cycle_n100000_distinct` | 0.8785 | 1.1064 |
| `cycle_n200000_distinct` | 0.9269 | 1.0265 |
| `cycle_n100000_repeated` | 0.8787 | 1.1259 |
| `cycle_n100000_broad` | 0.9956 | 1.1019 |
| `chain_n50000` | 0.9623 | 0.3340 |
| `chain_n100000` | 1.0006 | 0.3402 |
| `chain_n200000` | 0.9660 | 0.3329 |
| `random_tree_n100000` | 0.9910 | 0.1071 |
| `tree_plus_edge_n25000` | 0.8876 | 0.7190 |
| `tree_plus_edge_n100000` | 1.1267 | 0.7106 |
| `random_degree8_n128` | 0.8373 | 1.2278 |
| `random_degree8_n256` | 0.9005 | 0.6254 |
| `random_degree8_n512` | 0.9244 | 0.5911 |
| `random_degree8_n1024` | 1.1652 | 0.7345 |
| `random_degree8_n256_broad` | 0.9341 | 0.3992 |
| `random_degree8_n512_broad` | 0.8797 | 0.4212 |
| `positive_n192_density0.5_limit0.5` | 0.0771 | 0.0777 |
| `positive_n384_density0.5_limit0.5` | 0.0515 | 0.0635 |
| `positive_n768_density0.5_limit0.5` | 0.0335 | 0.0423 |
| `positive_n384_density0.25_limit0.5` | 0.0984 | 0.0980 |
| `positive_n384_density0.49_limit0.5` | 0.0577 | 0.0615 |
| `positive_n384_density0.51_limit0.5` | 0.0522 | 0.0664 |
| `positive_n384_density0.49_unlimited` | 1.0928 | 1.0295 |
| `positive_n384_density0.5_unlimited` | 0.9772 | 0.5361 |
| `positive_n384_density0.51_unlimited` | 1.0209 | 0.5160 |
| `positive_n384_density0.5_limit0.25` | 0.6874 | 0.5423 |
| `positive_n384_density0.5_limit1.0` | 0.9804 | 0.9018 |
| `positive_n384_nonfinite_limit0.5` | 0.0647 | 0.0750 |
| `duplicates_n384_limit0.5` | 0.4831 | 0.4847 |
| `duplicates_n384_unlimited` | 1.0299 | 0.5630 |
| `zero_rich_n384_limit0.5` | 0.9717 | 0.0005 |
| `symmetric_tree` | 1.1535 | 0.0989 |
| `symmetric_star` | 0.9240 | 0.0309 |
| `duplicate_leaves` | 0.9513 | 0.0907 |
| `self_loop_neighbors` | 1.0191 | 0.1041 |

Adverse point controls are retained: random degree 8 at n=1024 (+16.5%), tree plus edge at n=100000 (+12.7%), density 0.49 unlimited (+9.3%) and symmetric tree (+15.4%) versus the initial candidate. Several do not execute a new algorithm, so they do not establish its causal cost, but they prevent claiming universal non-regression. Final measurements are fixed in advance; no additional tuning is authorized.

## Production freeze and qualification

The retained source adds distinct-neighbor forest rejection and rounded minimum-edge pruning. The bounded kernel remains separately specialized to avoid an extra test in the common relaxation path; both kernels retain strict improvement, cutoff, predecessor, stale-entry and allocation-exception invariants. The duplication is an explicit maintenance cost. Detailed proofs are in `M1_NUMERICS.md`.

Final core SHA-256: `fa62ff1a44dfdc1056f5515cc111a634a7b820aa8bf453b53b6c6b7a6cc2a8dd`. Header remains `ee659f6568e398023ff133d794a560e3e03ebefe8890c85f691951b06ac0dede`. Test SHA-256: `eec816bf9d8750e04383390f30798a325b0b725a4c140be6839e7f353fc6b49b`.

The final complete GCC installation passes 1,673 tests with 29 existing optional DOK xfails, no failures or ordinary skips; 6,000 differential cases; 3,216 independent numerical cases; and 192 bounded witnesses. A prior test-only NameError affected all 18 new cases, was fixed without changing core/binary, and its failed installation/logs remain. The full Clang build subsequently passed the same 1,673/29 suite and both independent numerical families. The completed fixed measurements are preserved separately in `results/final-m1-all88.json` and `results/final-m1-regression-confirmation.json`.
