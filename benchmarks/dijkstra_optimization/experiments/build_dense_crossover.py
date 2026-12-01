"""Build a frozen-source probe for dense component-graph crossover costs.

The private probe switches are experimental and are not part of the proposed
SciPy API. Both the existing dense scan and an active-vertex scan are included
in one binary so the dispatch threshold can be measured without rebuilding.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import sysconfig


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def active_kernel(original):
    start = original.index('@cython.boundscheck(False)\n'
                           '@cython.wraparound(False)\n'
                           'cdef void _dijkstra_dense_components(')
    end = original.index('\n\n@cython.boundscheck(False)\n'
                         'cdef bint _dijkstra_is_unit_weight', start)
    kernel = original[start:end]
    kernel = kernel.replace('_dijkstra_dense_components(',
                            '_dijkstra_dense_components_active(', 1)
    kernel = kernel.replace('double[:, :] dist_matrix',
                            'double[:, ::1] dist_matrix')
    kernel = kernel.replace('double[:, :] adjacency',
                            'double[:, ::1] adjacency')
    kernel = kernel.replace('double[:] dist', 'double[::1] dist')
    kernel = kernel.replace('int[:] component', 'int[::1] component')
    kernel = kernel.replace('i, j, row, step, u, v, source, count = 0',
                            'i, j, row, u, v, source, count = 0')
    kernel = kernel.replace('double weight, best, candidate',
                            'double weight, best, candidate\n'
                            '        Py_ssize_t remaining, position, k')
    kernel = kernel.replace(
        'unsigned char[:] visited = np.empty(n_components, dtype=np.uint8)',
        'int[::1] active = np.empty(n_components, dtype=ITYPE)')
    kernel = kernel.replace('visited[j] = 0', 'active[j] = j')
    old_start = kernel.index('            # Ordinary Dijkstra with linear')
    old_end = kernel.index('            # Keep each path', old_start)
    new_loop = '''            # Settled vertices cannot improve under nonnegative addition.
            # Removing them shrinks the scan domain and removes visited tests.
            remaining = n_components
            while remaining:
                best = INFINITY
                position = -1
                for k in range(remaining):
                    j = active[k]
                    if dist[j] < best:
                        best = dist[j]
                        position = k
                if position == -1:
                    break
                u = active[position]
                remaining -= 1
                active[position] = active[remaining]
                for k in range(remaining):
                    j = active[k]
                    candidate = best + adjacency[u, j]
                    if candidate <= limit and candidate < dist[j]:
                        dist[j] = candidate
'''
    return kernel[:old_start] + new_loop + kernel[old_end:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=5)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    reference = args.reference_build_dir.resolve()
    metadata = json.loads((reference / 'build.json').read_text())
    configuration = metadata['candidate']['configuration']
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    snapshot = reference / 'candidate_source'
    for name, expected in metadata['candidate']['input_sha256'].items():
        filename = 'dijkstra_candidate.pyx' if name.endswith('.pyx') else name
        assert digest(snapshot / filename) == expected
        if not name.endswith('.pyx'):
            shutil.copy(snapshot / filename, work / filename)
    original = (snapshot / 'dijkstra_candidate.pyx').read_text()
    needle = '        if n_components * n_components <= csgraph.nnz:\n'
    assert original.count(needle) == 1
    changed = original.replace(needle,
        '        if n_components * n_components <= _dense_factor * csgraph.nnz:\n')
    needle = '''            _dijkstra_dense_components(
                csr_data, csr_indices, csr_indptr, zero_representatives,
                n_components, dist_matrix, limitf)
'''
    assert changed.count(needle) == 1
    changed = changed.replace(needle, '''            if _dense_active:
                _dijkstra_dense_components_active(
                    csr_data, csr_indices, csr_indptr, zero_representatives,
                    n_components, dist_matrix, limitf)
            else:
                _dijkstra_dense_components(
                    csr_data, csr_indices, csr_indptr, zero_representatives,
                    n_components, dist_matrix, limitf)
''')
    changed += '\n\n_dense_factor = 1\n_dense_active = False\n\n'
    changed += active_kernel(original) + '\n'
    module = 'dijkstra_dense_probe'
    source = work / (module + '.pyx')
    source.write_text(changed)
    os.chdir(work)

    import Cython
    from Cython.Build import cythonize
    import numpy as np
    import scipy
    from setuptools import Extension, setup

    assert configuration['python'] == sys.version
    assert configuration['numpy'] == np.__version__
    assert configuration['support_scipy'] == scipy.__version__
    assert configuration['cython'] == Cython.__version__
    compiler = subprocess.check_output(
        [*shlex.split(os.environ['CXX']), '--version'], text=True).splitlines()[0]
    assert configuration['compiler'] == compiler
    for key, expected in configuration['environment'].items():
        assert os.environ.get(key) == expected, key
    for key, expected in configuration['python_build_flags'].items():
        assert sysconfig.get_config_var(key) == expected, key
    extension = Extension(
        module, [str(source)], language='c++',
        include_dirs=[np.get_include(), str(work)],
        extra_compile_args=configuration['extra_compile_args'])
    setup(name=module, packages=[],
          ext_modules=cythonize([extension], quiet=True, force=True,
                               compiler_directives=configuration['compiler_directives']),
          script_args=['build_ext', '--force', '--build-lib', str(work),
                       '--build-temp', str(work / 'temp')])
    result = {
        'module': module, 'configuration': configuration,
        'reference_build_metadata': metadata,
        'source_sha256': digest(source),
        'header_sha256': digest(work / 'dijkstra_radix_heap.h'),
        'binary_sha256': digest(work / (module + sysconfig.get_config_var('EXT_SUFFIX'))),
        'driver_sha256': digest(__file__),
        'private_probe_switches': ['_dense_factor', '_dense_active'],
    }
    (work / 'build.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
