#!/usr/bin/env python3
"""Build deferred distance initialization from an immutable candidate snapshot."""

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=4)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    reference = args.reference_build_dir.resolve()
    metadata = json.loads((reference/'build.json').read_text())
    assert 'baseline' in metadata and 'candidate' in metadata
    configuration = metadata['candidate']['configuration']
    compiler = subprocess.check_output(
        [*shlex.split(os.environ['CXX']), '--version'], text=True).splitlines()[0]
    assert compiler == configuration['compiler'], (compiler, configuration['compiler'])
    snapshot = reference/'candidate_source'
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    module = 'dijkstra_output_init'
    for name, expected in metadata['candidate']['input_sha256'].items():
        filename = 'dijkstra_candidate.pyx' if name.endswith('.pyx') else name
        assert digest(snapshot/filename) == expected
        if not name.endswith('.pyx'):
            shutil.copy(snapshot/filename, work/filename)
    original = (snapshot/'dijkstra_candidate.pyx').read_text()
    start = original.index('def dijkstra(')
    end = original.index('cdef bint _dijkstra_normalize_indices', start)
    body = original[start:end]
    allocation = 'dist_matrix = np.full((len(indices), N), np.inf, dtype=DTYPE)'
    assert body.count(allocation) == 1
    body = body.replace(allocation, 'dist_matrix = np.empty((len(indices), N), dtype=DTYPE)')
    marker = '    if directed:\n        # for null transposed CSR\n'
    assert body.count(marker) == 1
    body = body.replace(marker, '''    # The component shortcuts above write every output element. Other paths
    # require infinity for vertices they do not reach.
    if not min_only:
        dist_matrix.fill(np.inf)

''' + marker)
    changed = original[:start] + body + original[end:]
    source_file = work/(module+'.pyx')
    source_file.write_text(changed)
    patch = ''.join(difflib.unified_diff(
        original.splitlines(True), changed.splitlines(True),
        fromfile='a/scipy/sparse/csgraph/_shortest_path.pyx',
        tofile='b/scipy/sparse/csgraph/_shortest_path.pyx'))
    (work/'output-initialization.patch').write_text(patch)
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
        'header_sha256': digest(work/'dijkstra_radix_heap.h'),
        'binary_sha256': digest(work/(module+sysconfig.get_config_var('EXT_SUFFIX'))),
        'patch_sha256': digest(work/'output-initialization.patch'),
        'driver_sha256': digest(__file__),
    }
    (work/'build.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
