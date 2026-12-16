# Reproduce the full M1 build and paired endpoints

Use the reviewed full fork checkout identified in the reproduction request as
`M1_DOSSIER`. Its history must contain both the exact current baseline and the
historical benchmark commit. A shallow source archive is insufficient for the
historical input loader. These commands create separate worktrees and complete
installations; they do not replace extensions inside an installed SciPy.

The exact baseline is `18418aeb2af9430bf4ef8c644202b8bb48d5f73e`. The candidate
is that baseline plus `m1-production.patch`, SHA-256
`67638e48249227cb1082db965b15cd25a2305c46e06e55b0510df33887277fe3`.
The patch was applied in a temporary Git index and all four resulting
production blobs were verified against the final worktree. The accompanying
`m1-production-patch.json` records all four hashes. Candidate core SHA-256 is
`fa62ff1a44dfdc1056f5515cc111a634a7b820aa8bf453b53b6c6b7a6cc2a8dd`.
The publication commit can differ in metadata while these source bytes remain
identical. No reviewer observations are filled in by this document.

## Prerequisites and clean environment

The reference system is Linux x86-64, GCC/G++ 14.2, CPython 3.12.16, with Git,
pkg-config and Python development headers. This SciPy revision needs no
Fortran compiler. Install those system prerequisites through the reviewer's
normal approved environment. A different machine/compiler is a useful
independent result, but record that difference rather than claiming the same
reference environment. Allow disk space for two full source/build/install
sets and use a quiet machine for timing.

Run from the reviewed dossier checkout. The work directory must not already
contain a previous run. Keep failed outputs and choose a new tag/directory
for an authorized retry.

```bash
M1_DOSSIER="$(git rev-parse --show-toplevel)"
M1_WORK="$(dirname "$M1_DOSSIER")/scipy-m1-human"
mkdir "$M1_WORK"
python3.12 -m venv "$M1_WORK/env"
. "$M1_WORK/env/bin/activate"
python -m pip install \
  numpy==2.3.5 scipy==1.17.0 Cython==3.3.2 meson==1.12.1 \
  meson-python==0.22.1 ninja==1.13.2 pybind11==3.1.0 pythran==0.19.0 \
  scipy-openblas32==0.3.34.481.6 pytest==9.2.0 pytest-timeout==2.4.0 \
  hypothesis==6.175.0 sparse==0.19.3 numba==0.68.1 llvmlite==0.50.0 \
  asv==0.6.6 asv-runner==0.3.2
M1_TOOLS="$M1_DOSSIER/benchmarks/dijkstra_optimization/polaris"
export M1_WORK M1_DOSSIER M1_TOOLS
```

The installed SciPy 1.17 wheel above is used only for the analysis program's
statistics dependency. Every actual benchmark/test worker checks that its
SciPy import comes from the designated complete build.

The reference builds used NumPy 2.2.4 **headers** with a NumPy 2.3.5 runtime.
Keep those independent fields explicit. The following creates a scoped
pkg-config file pointing only at the 2.2.4 headers and another pointing at the
OpenBLAS wheel. No global pkg-config or installed NumPy is modified.

```bash
mkdir "$M1_WORK/config" "$M1_WORK/header-wheel" "$M1_WORK/numpy-headers"
python -m pip download --only-binary=:all: --no-deps numpy==2.2.4 \
  --dest "$M1_WORK/header-wheel"
python - <<'PY'
import os
from pathlib import Path
import zipfile
import scipy_openblas32
root = Path(os.environ['M1_WORK'])
wheel, = (root / 'header-wheel').glob('numpy-2.2.4-*.whl')
with zipfile.ZipFile(wheel) as archive:
    archive.extractall(root / 'numpy-headers')
include = root / 'numpy-headers/numpy/_core/include'
assert (include / 'numpy/arrayobject.h').is_file()
(root / 'config/numpy.pc').write_text(
    f'prefix={include.parent}\nincludedir=${{prefix}}/include\n\n'
    'Name: numpy\nDescription: scoped NumPy headers\nVersion: 2.2.4\n'
    'Cflags: -I${includedir}\n')
(root / 'config/scipy-openblas.pc').write_text(scipy_openblas32.get_pkg_config())
PY
```

## Exact baseline and candidate source

```bash
git -C "$M1_DOSSIER" cat-file -e 18418aeb2af9430bf4ef8c644202b8bb48d5f73e^{commit}
git -C "$M1_DOSSIER" cat-file -e d55149bd3b96a72eaa85b8c0fe542cbf8596e3ee^{commit}
git -C "$M1_DOSSIER" worktree add --detach "$M1_WORK/baseline" \
  18418aeb2af9430bf4ef8c644202b8bb48d5f73e
git -C "$M1_DOSSIER" worktree add --detach "$M1_WORK/candidate" \
  18418aeb2af9430bf4ef8c644202b8bb48d5f73e
python - <<'PY'
import hashlib, os
from pathlib import Path
patch = Path(os.environ['M1_TOOLS']) / 'm1-production.patch'
assert hashlib.sha256(patch.read_bytes()).hexdigest() == \
    '67638e48249227cb1082db965b15cd25a2305c46e06e55b0510df33887277fe3'
PY
git -C "$M1_WORK/candidate" apply --check "$M1_TOOLS/m1-production.patch"
git -C "$M1_WORK/candidate" apply "$M1_TOOLS/m1-production.patch"
python - <<'PY'
import hashlib, json, os
from pathlib import Path
root = Path(os.environ['M1_WORK']) / 'candidate'
manifest = json.loads((Path(os.environ['M1_TOOLS']) / 'm1-production-patch.json').read_text())
for name, expected in manifest['production_sha256'].items():
    assert hashlib.sha256((root / name).read_bytes()).hexdigest() == expected, name
PY
for M1_TREE in "$M1_WORK/baseline" "$M1_WORK/candidate"; do
  git -C "$M1_TREE" submodule update --init --depth 1 \
    subprojects/array_api_compat subprojects/array_api_extra \
    subprojects/boost_math/math subprojects/unuran subprojects/xsf
done
```

## Full ordinary builds, installs and runtime gates

Both commands use ordinary Meson configuration, all installed targets and
all their dependencies, followed by `meson install --no-rebuild`. The closure
verifier permits omission only of the uninstalled, unused second HiGHS
archive. It refuses the selection if that archive acquires a real consumer.
This is complete installed-package qualification, not literal Ninja-all.
The monitor samples the complete descendant tree; its cap is not a hard
kernel memory limit. Run the builds sequentially.

```bash
taskset -c 4-5 python "$M1_TOOLS/reproduce_gcc.py" \
  --source-dir "$M1_WORK/baseline" \
  --expected-revision 18418aeb2af9430bf4ef8c644202b8bb48d5f73e \
  --build-dir "$M1_WORK/build-baseline" \
  --install-prefix "$M1_WORK/install-baseline" \
  --pkg-config-path "$M1_WORK/config" --jobs 2 --max-rss-gib 3.2 \
  --tag human-baseline

taskset -c 4-5 python "$M1_TOOLS/reproduce_gcc.py" \
  --source-dir "$M1_WORK/candidate" \
  --expected-revision 18418aeb2af9430bf4ef8c644202b8bb48d5f73e \
  --build-dir "$M1_WORK/build-candidate" \
  --install-prefix "$M1_WORK/install-candidate" \
  --pkg-config-path "$M1_WORK/config" --jobs 2 --max-rss-gib 3.2 \
  --freeze "$M1_TOOLS/results/m1-final-source-freeze-v3.json" \
  --baseline-site "$M1_WORK/install-baseline/lib/python3.12/site-packages" \
  --tag human-candidate
```

The gates include actual imports of unrelated compiled subpackages, the whole
csgraph suite with optional sparse installed, the 3,216-case independent oracle,
the 192 bounded witnesses and, for the candidate, 6,000 full-install differential
cases. Logs, JUnit XML, manifests, source/binary hashes, command lines and
resource records are written under `$M1_TOOLS/results` with the chosen tags.
The portable wrapper has argument/source checks and uses the same qualified
Meson/closure/gate tools; the human invocation itself is not claimed to have
run. CPUs 4–5 are the reference build affinity. On another host, select existing
CPUs prospectively and record the change.

## Fixed paired regression comparison

Pause compilation, other timing, tests and heavy I/O. Keep all 30 process
blocks; do not stop after a favorable bound. The input loader uses the exact
historical benchmark module at d55149bd and checks historical input hashes,
including the original LIL public-call representation.

```bash
python "$M1_TOOLS/full_bench.py" \
  --baseline-site "$M1_WORK/install-baseline/lib/python3.12/site-packages" \
  --candidate-site "$M1_WORK/install-candidate/lib/python3.12/site-packages" \
  --baseline-manifest "$M1_TOOLS/results/human-baseline-manifest.json" \
  --candidate-manifest "$M1_TOOLS/results/human-candidate-manifest.json" \
  --expected-inputs "$M1_TOOLS/results/historical-inputs-scipy117-v2.json" \
  --case-regex 'DijkstraForests.*cycle|DijkstraComponentPolicy.*positive.*0\.5' \
  --blocks 30 --repeats 3 --sample-time .10 --warmups 2 --cpu 2 \
  --output "$M1_TOOLS/results/human-regression-confirmation.json"
python "$M1_TOOLS/analyze_pairs.py" \
  --input "$M1_TOOLS/results/human-regression-confirmation.json" \
  --output "$M1_TOOLS/results/human-regression-confirmation-analysis.json"
```

This independent human command compares baseline and final candidate. The
local final campaign additionally preserves the initial candidate as a third
implementation. Pass requires each original endpoint's one-sided 95% upper
candidate/reference time ratio <= 1.05 **and** relative one-sided margin <= 2%.
The analysis reports both criteria and their conjunction. A wider interval
is inconclusive even if its upper bound is below 1.05.

For the unchanged full 88 inventory, use the same command without `--case-regex`,
with `--blocks 3 --repeats 3 --sample-time .05 --warmups 2`, and a new output
name such as `human-all88.json`. Recompute its analysis separately. Report the
original 24 primary, 64 additional and 88 combined denominators, rather than
selecting improved cases. The primary descriptive geometric mean must be
at least 10.0; a near miss does not pass. These measurements are machine-specific,
and all unfavorable or incomplete outcomes must remain in the returned record.
