#!/usr/bin/env python3
"""Record the actual source, Meson build and complete installed SciPy identity."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys


SOURCE_PATHS = (
    'scipy/sparse/csgraph/_shortest_path.pyx',
    'scipy/sparse/csgraph/dijkstra_radix_heap.h',
    'scipy/sparse/csgraph/parameters.pxi',
    'scipy/sparse/csgraph/_validation.py',
    'scipy/sparse/csgraph/_tools.pyx',
    'scipy/sparse/csgraph/tests/test_shortest_path.py',
    'scipy/sparse/_construct.py',
    'benchmarks/benchmarks/sparse_csgraph_dijkstra.py',
    'meson.build', 'meson.options', 'scipy/meson.build',
    'scipy/sparse/csgraph/meson.build', 'pyproject.toml',
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    import numpy
    import scipy
    import scipy.sparse.csgraph._shortest_path as extension
    if not Path(scipy.__file__).resolve().is_relative_to(args.site.resolve()):
        raise RuntimeError(f'Wrong complete SciPy import: {scipy.__file__}')
    # Loading unrelated compiled subpackages is an additional full-install check.
    import scipy.fft
    import scipy.integrate
    import scipy.linalg
    import scipy.optimize
    import scipy.special
    import scipy.stats
    source = args.source_dir.resolve()
    packages = {}
    for name in ('numpy', 'Cython', 'meson', 'meson-python', 'ninja',
                 'pybind11', 'pythran', 'scipy-openblas32', 'pytest', 'sparse', 'numba'):
        packages[name] = importlib.metadata.version(name)
    record = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'source_dir': str(source), 'build_dir': str(args.build_dir.resolve()),
        'site': str(args.site.resolve()), 'python': sys.version,
        'executable': sys.executable, 'scipy': scipy.__version__,
        'scipy_path': scipy.__file__, 'numpy': numpy.__version__,
        'source_revision': subprocess.check_output(
            ['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip(),
        'source_dirty_status': subprocess.check_output(
            ['git', '-C', str(source), 'status', '--short'], text=True),
        'submodules': subprocess.check_output(
            ['git', '-C', str(source), 'submodule', 'status'], text=True),
        'source_sha256': {name: sha256(source / name) if (source / name).exists()
                          else None for name in SOURCE_PATHS},
        'extension_path': extension.__file__,
        'extension_sha256': sha256(Path(extension.__file__)),
        'csgraph_binaries': {str(path): sha256(path)
                            for path in sorted(Path(extension.__file__).parent.glob('*.so'))},
        'meson': {}, 'packages': packages,
        'imported_full_subpackages': ['fft', 'integrate', 'linalg', 'optimize',
                                     'special', 'stats', 'sparse.csgraph'],
        'affinity': sorted(os.sched_getaffinity(0)),
    }
    for name in ('intro-buildoptions.json', 'intro-compilers.json',
                 'intro-dependencies.json', 'intro-buildsystem_files.json'):
        path = args.build_dir / 'meson-info' / name
        record['meson'][name] = json.loads(path.read_text())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({name: record[name] for name in
                      ('scipy', 'scipy_path', 'extension_path', 'extension_sha256')}, indent=2))


if __name__ == '__main__':
    main()
