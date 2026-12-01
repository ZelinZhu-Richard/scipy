"""Build the exact proposed active-component scan and bounded dispatch policy."""

import argparse
import difflib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import sysconfig

from build_dense_crossover import active_kernel, digest


def transform(original):
    start = original.index('@cython.boundscheck(False)\n'
                           '@cython.wraparound(False)\n'
                           'cdef void _dijkstra_dense_components(')
    end = original.index('\n\n@cython.boundscheck(False)\n'
                         'cdef bint _dijkstra_is_unit_weight', start)
    kernel = active_kernel(original).replace('_dijkstra_dense_components_active(',
                                             '_dijkstra_dense_components(', 1)
    changed = original[:start] + kernel + original[end:]
    needle = '''        if n_components * n_components <= csgraph.nnz:
            # A dense quotient fits in O(nnz) scratch and removes parallel
            # edges between zero-cost components before repeated searches.
'''
    assert changed.count(needle) == 1
    replacement = '''        # Active-vertex scans visit only unsettled components. Keep the
        # tighter storage bound for finite limits, whose searches may be small.
        dense_factor = 2 if limitf == INFINITY else 1
        if n_components * n_components <= dense_factor * csgraph.nnz:
            # The quotient uses at most 16*nnz bytes for adjacency, and never
            # more than the already allocated distance output. Coalesce all
            # parallel component edges before the repeated dense searches.
'''
    return changed.replace(needle, replacement)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=5)
    parser.add_argument('--prepare-only', action='store_true')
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
    changed = transform(original)
    module = 'dijkstra_component_policy'
    source = work / (module + '.pyx')
    source.write_text(changed)
    (work / 'component-policy.patch').write_text(''.join(difflib.unified_diff(
        original.splitlines(True), changed.splitlines(True),
        fromfile='a/scipy/sparse/csgraph/_shortest_path.pyx',
        tofile='b/scipy/sparse/csgraph/_shortest_path.pyx')))
    if args.prepare_only:
        print(json.dumps({'module': module, 'source_sha256': digest(source)}))
        return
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
        'generator_sha256': digest(Path(__file__).with_name('build_dense_crossover.py')),
        'policy': {'unlimited_dense_elements_per_edge': 2,
                   'finite_dense_elements_per_edge': 1,
                   'algorithm': 'active unsettled component indices'},
    }
    (work / 'build.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
