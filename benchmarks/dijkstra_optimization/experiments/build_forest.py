#!/usr/bin/env python3
"""Build an isolated weighted undirected forest path from an existing snapshot."""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=6)
    parser.add_argument('--component-ranges', action='store_true')
    parser.add_argument('--without-zero-reuse-guard', action='store_true',
                        help='reconstruct the historical narrow timing snapshot')
    parser.add_argument('--prepare-only', action='store_true',
                        help='write exact sources and patch without compiling')
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    source = args.source_build_dir.resolve()
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    metadata = json.loads((source/'build.json').read_text())
    configuration = metadata['candidate']['configuration']
    snapshot = source/'candidate_source'
    for name, expected in metadata['candidate']['input_sha256'].items():
        filename = 'dijkstra_candidate.pyx' if name.endswith('.pyx') else name
        assert digest(snapshot/filename) == expected
        if not name.endswith('.pyx'):
            shutil.copy(snapshot/filename, work/filename)
    original = (snapshot/'dijkstra_candidate.pyx').read_text()
    module = 'dijkstra_forest_components' if args.component_ranges else 'dijkstra_forest'
    block = '''    cdef bint forest_done = False
    if (not directed and not unit_weights and not negative_weights
            and limitf == INFINITY and csgraph.nnz <= 2 * N):
        if min_only:
            forest_done = _dijkstra_forest(
                indices, csr_data, csr_indices, csr_indptr,
                csrT_data, csrT_indices, csrT_indptr,
                dist_matrix.reshape((1, N)),
                predecessor_matrix.reshape((1, predecessor_matrix.size)),
                source_matrix, True)
        else:
            forest_done = _dijkstra_forest(
                indices, csr_data, csr_indices, csr_indptr,
                csrT_data, csrT_indices, csrT_indptr,
                dist_matrix, predecessor_matrix, source_matrix.reshape(-1), False)

    if forest_done:
        pass
    elif min_only:
        if unit_weights:
'''
    needle = '    if min_only:\n        if unit_weights:\n'
    assert original.count(needle) == 1
    if args.component_ranges:
        block = '''    cdef bint forest_done = False
    if (not min_only and len(indices) >= 2 and not directed
            and not unit_weights and not negative_weights
            and limitf == INFINITY and csgraph.nnz <= 2 * N
            and (zero_representatives is None or n_components == N)):
        forest_done = _dijkstra_forest(
            indices, csr_data, csr_indices, csr_indptr,
            csrT_data, csrT_indices, csrT_indptr,
            dist_matrix, predecessor_matrix)

    if forest_done:
        pass
    elif min_only:
        if unit_weights:
'''
    if args.component_ranges and args.without_zero_reuse_guard:
        block = block.replace(
            '            and limitf == INFINITY and csgraph.nnz <= 2 * N\n'
            '            and (zero_representatives is None or n_components == N)):\n',
            '            and limitf == INFINITY and csgraph.nnz <= 2 * N):\n')
    changed = original.replace(needle, block)
    kernel_file = 'forest_kernel_components.pyx' if args.component_ranges else 'forest_kernel.pyx'
    kernel = Path(__file__).with_name(kernel_file).read_text()
    marker = 'cdef extern from "dijkstra_radix_heap.h"'
    position = changed.index(marker)
    changed = changed[:position] + kernel + '\n\n' + changed[position:]
    source_file = work/(module+'.pyx')
    source_file.write_text(changed)
    patch = ''.join(difflib.unified_diff(
        original.splitlines(True), changed.splitlines(True),
        fromfile='a/scipy/sparse/csgraph/_shortest_path.pyx',
        tofile='b/scipy/sparse/csgraph/_shortest_path.pyx'))
    (work/'forest.patch').write_text(patch)
    if args.prepare_only:
        print(json.dumps({'module': module, 'source_sha256': digest(source_file)}))
        return
    os.chdir(work)
    import Cython
    from Cython.Build import cythonize
    import numpy as np
    from setuptools import Extension, setup
    import sysconfig

    assert configuration['python'] == sys.version
    assert configuration['numpy'] == np.__version__
    assert configuration['cython'] == Cython.__version__
    for key, expected in configuration['environment'].items():
        assert os.environ.get(key) == expected, key
    for key, expected in configuration['python_build_flags'].items():
        assert sysconfig.get_config_var(key) == expected, key
    extension = Extension(
        module, [str(source_file)], language='c++',
        include_dirs=[np.get_include(), str(work)],
        extra_compile_args=configuration['extra_compile_args'])
    setup(name=module, packages=[],
          ext_modules=cythonize([extension], quiet=True, force=True,
                                compiler_directives=configuration['compiler_directives']),
          script_args=['build_ext', '--force', '--build-lib', str(work),
                       '--build-temp', str(work/'temp')])
    result = {
        'module': module, 'configuration': configuration,
        'base_build_metadata': metadata,
        'source_sha256': digest(source_file),
        'header_sha256': digest(work/'dijkstra_radix_heap.h'),
        'binary_sha256': digest(work/(module+sysconfig.get_config_var('EXT_SUFFIX'))),
        'driver_sha256': digest(__file__),
        'kernel_sha256': digest(Path(__file__).with_name(kernel_file)),
        'component_ranges': args.component_ranges,
        'preserve_zero_reuse': args.component_ranges and not args.without_zero_reuse_guard,
    }
    (work/'build.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
