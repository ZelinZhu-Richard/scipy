#!/usr/bin/env python3
"""Build an isolated explicit-source normalization loop from a frozen pair."""

import argparse
import difflib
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


KERNEL = '''@cython.boundscheck(False)
cdef bint _dijkstra_normalize_indices(int[::1] indices, int n) noexcept:
    cdef Py_ssize_t i
    cdef int value
    with nogil:
        for i in range(indices.shape[0]):
            value = indices[i]
            if value < 0:
                value += n
                indices[i] = value
            if value < 0 or value >= n:
                return False
    return True


'''

REDUCTION_KERNEL = '''@cython.boundscheck(False)
cdef bint _dijkstra_normalize_indices(int[::1] indices, int n) noexcept:
    cdef Py_ssize_t i
    cdef int value, invalid = 0
    with nogil:
        for i in range(indices.shape[0]):
            value = indices[i]
            if value < 0:
                value += n
            indices[i] = value
            invalid |= (value < 0) | (value >= n)
    return invalid == 0


'''

PROBE = '''
def _experimental_normalize(indices, n, use_loop):
    # Test-only entry point, excluded from the production source patch.
    indices = np.array(indices, order='C', dtype=ITYPE, copy=True)
    shape = indices.shape
    indices = np.atleast_1d(indices).reshape(-1)
    if use_loop and n <= INT_MAX:
        if not _dijkstra_normalize_indices(indices, n):
            raise ValueError("indices out of range 0...N")
    else:
        indices[indices < 0] += n
        if np.any(indices < 0) or np.any(indices >= n):
            raise ValueError("indices out of range 0...N")
    return indices, shape
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=4)
    parser.add_argument('--reduction', action='store_true')
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    reference = args.reference_build_dir.resolve()
    metadata = json.loads((reference/'build.json').read_text())
    configuration = metadata['candidate']['configuration']
    compiler = subprocess.check_output(
        [*shlex.split(os.environ['CXX']), '--version'], text=True).splitlines()[0]
    assert compiler == configuration['compiler'], (compiler, configuration['compiler'])
    snapshot = reference/'candidate_source'
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    module = 'dijkstra_index_reduce' if args.reduction else 'dijkstra_index_loop'
    for name, expected in metadata['candidate']['input_sha256'].items():
        filename = 'dijkstra_candidate.pyx' if name.endswith('.pyx') else name
        assert digest(snapshot/filename) == expected
        if not name.endswith('.pyx'):
            shutil.copy(snapshot/filename, work/filename)
    original = (snapshot/'dijkstra_candidate.pyx').read_text()
    needle = '''        indices[indices < 0] += N
        if np.any(indices < 0) or np.any(indices >= N):
            raise ValueError("indices out of range 0...N")
'''
    replacement = '''        if N <= INT_MAX:
            if not _dijkstra_normalize_indices(indices, N):
                raise ValueError("indices out of range 0...N")
        else:
            # Preserve NumPy's conversion behavior when N does not fit int32.
            indices[indices < 0] += N
            if np.any(indices < 0) or np.any(indices >= N):
                raise ValueError("indices out of range 0...N")
'''
    start = original.index('def dijkstra(')
    position = original.index(needle, start)
    assert position < original.index('ctypedef unsigned int uint_t', start)
    changed = original[:position] + replacement + original[position+len(needle):]
    marker = 'ctypedef unsigned int uint_t\n'
    changed = changed.replace(marker, (REDUCTION_KERNEL if args.reduction else KERNEL)+marker, 1)
    (work/'production_source.pyx').write_text(changed)
    source_file = work/(module+'.pyx')
    source_file.write_text(changed+PROBE)
    patch = ''.join(difflib.unified_diff(
        original.splitlines(True), changed.splitlines(True),
        fromfile='a/scipy/sparse/csgraph/_shortest_path.pyx',
        tofile='b/scipy/sparse/csgraph/_shortest_path.pyx'))
    (work/'index-normalization.patch').write_text(patch)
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
    for key, expected in configuration['environment'].items():
        assert os.environ.get(key) == expected, key
    for key, expected in configuration['python_build_flags'].items():
        assert sysconfig.get_config_var(key) == expected, key
    extension = Extension(module, [str(source_file)], language='c++',
                          include_dirs=[np.get_include(), str(work)],
                          extra_compile_args=configuration['extra_compile_args'])
    setup(name=module, packages=[],
          ext_modules=cythonize([extension], quiet=True, force=True,
                                compiler_directives=configuration['compiler_directives']),
          script_args=['build_ext', '--force', '--build-lib', str(work),
                       '--build-temp', str(work/'temp')])
    result = {
        'module': module, 'configuration': configuration,
        'reference_build_metadata': metadata,
        'source_sha256': digest(source_file),
        'production_source_sha256': digest(work/'production_source.pyx'),
        'header_sha256': digest(work/'dijkstra_radix_heap.h'),
        'binary_sha256': digest(work/(module+sysconfig.get_config_var('EXT_SUFFIX'))),
        'driver_sha256': digest(__file__),
        'reduction': args.reduction,
        'test_only_probe': '_experimental_normalize is excluded from production_source.pyx and patch',
    }
    (work/'build.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
