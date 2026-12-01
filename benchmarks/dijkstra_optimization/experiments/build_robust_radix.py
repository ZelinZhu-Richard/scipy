#!/usr/bin/env python3
"""Build a named robustness candidate with a frozen reference configuration."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import sysconfig


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--source-dir', type=Path,
                        help='csgraph directory of the candidate checkout or snapshot')
    parser.add_argument('--cpu', type=int, default=4)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    reference = args.reference_build_dir.resolve()
    metadata = json.loads((reference/'build.json').read_text())
    configuration = metadata['candidate']['configuration']
    for variant in ('baseline', 'candidate'):
        assert metadata[variant]['configuration'] == configuration
        snapshot = reference/(variant+'_source')
        for name, expected in metadata[variant]['input_sha256'].items():
            filename = 'dijkstra_'+variant+'.pyx' if name.endswith('.pyx') else name
            assert digest(snapshot/filename) == expected
    repo = Path(__file__).resolve().parents[3]
    source = (args.source_dir.resolve() if args.source_dir
              else repo/'scipy/sparse/csgraph')
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    source_file = source/'_shortest_path.pyx'
    if not source_file.exists():
        source_file = source/'dijkstra_candidate.pyx'
    shutil.copy(source_file, work/'dijkstra_robust.pyx')
    inputs = {'_shortest_path.pyx': digest(source_file)}
    for pattern in ('*.h', '*.hpp', '*.pxi'):
        for path in source.glob(pattern):
            shutil.copy(path, work/path.name)
            inputs[path.name] = digest(path)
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
    extension = Extension(
        'dijkstra_robust', [str(work/'dijkstra_robust.pyx')], language='c++',
        include_dirs=[np.get_include(), str(work)],
        extra_compile_args=configuration['extra_compile_args'])
    setup(name='dijkstra_robust', packages=[],
          ext_modules=cythonize([extension], quiet=True, force=True,
                                compiler_directives=configuration['compiler_directives']),
          script_args=['build_ext', '--force', '--build-lib', str(work),
                       '--build-temp', str(work/'temp')])
    result = {
        'module': 'dijkstra_robust', 'configuration': configuration,
        'reference_build_metadata': metadata,
        'input_sha256': inputs,
        'source_sha256': digest(work/'dijkstra_robust.pyx'),
        'header_sha256': digest(work/'dijkstra_radix_heap.h'),
        'binary_sha256': digest(work/('dijkstra_robust'+sysconfig.get_config_var('EXT_SUFFIX'))),
        'driver_sha256': digest(__file__),
    }
    (work/'build.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
