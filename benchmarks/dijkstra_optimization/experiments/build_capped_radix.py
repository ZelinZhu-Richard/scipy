#!/usr/bin/env python3
"""Build an isolated candidate that releases oversized drained radix buckets."""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    original_build = args.source_build_dir.resolve()
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = original_build / 'candidate_source'
    base_metadata = json.loads((original_build / 'build.json').read_text())
    for filename, expected in base_metadata['candidate']['input_sha256'].items():
        source_name = 'dijkstra_candidate.pyx' if filename.endswith('.pyx') else filename
        assert digest(source / source_name) == expected, filename
        destination = 'dijkstra_capped.pyx' if filename.endswith('.pyx') else filename
        shutil.copy(source / source_name, work / destination)
    header = work / 'dijkstra_radix_heap.h'
    original = header.read_text()
    assert original.count('        ++size_;\n') == 1
    assert original.count('            bucket.clear();\n') == 1
    assert original.count('    std::size_t size_ = 0;\n') == 1
    changed = original.replace(
        '        ++size_;\n',
        '        ++size_;\n        peak_size_ = std::max(peak_size_, size_);\n')
    changed = changed.replace(
        '            bucket.clear();\n',
        '''            bucket.clear();
            // Otherwise each radix level can retain a full queue's storage.
            // Bound empty-bucket retention while caching small allocations.
            const std::size_t retained_limit =
                std::max<std::size_t>(64, peak_size_ / buckets_.size());
            if (bucket.capacity() > retained_limit) {
                std::vector<entry_type>().swap(bucket);
            }
''')
    changed = changed.replace('    std::size_t size_ = 0;\n',
                              '    std::size_t size_ = 0;\n'
                              '    std::size_t peak_size_ = 0;\n')
    header.write_text(changed)
    patch = ''.join(difflib.unified_diff(
        original.splitlines(True), changed.splitlines(True),
        fromfile='a/scipy/sparse/csgraph/dijkstra_radix_heap.h',
        tofile='b/scipy/sparse/csgraph/dijkstra_radix_heap.h'))
    (work / 'cap-retained-buckets.patch').write_text(patch)

    os.chdir(work)
    import Cython
    from Cython.Build import cythonize
    import numpy as np
    import scipy
    from setuptools import Extension, setup

    configuration = base_metadata['candidate']['configuration']
    assert configuration['python'] == sys.version
    assert configuration['numpy'] == np.__version__
    assert configuration['support_scipy'] == scipy.__version__
    assert configuration['cython'] == Cython.__version__
    compiler = subprocess.check_output([os.environ['CXX'], '--version'],
                                       text=True).splitlines()[0]
    assert configuration['compiler'] == compiler
    for name, expected in configuration['environment'].items():
        assert os.environ.get(name) == expected, name
    for name, expected in configuration['python_build_flags'].items():
        assert sysconfig.get_config_var(name) == expected, name
    extension = Extension(
        'dijkstra_capped', [str(work / 'dijkstra_capped.pyx')],
        language='c++', include_dirs=[np.get_include(), str(work)],
        extra_compile_args=configuration['extra_compile_args'])
    setup(name='dijkstra_capped', packages=[],
          ext_modules=cythonize([extension], quiet=True, force=True,
                                compiler_directives=configuration['compiler_directives']),
          script_args=['build_ext', '--force', '--build-lib', str(work),
                       '--build-temp', str(work / 'temp')])
    binary = work / ('dijkstra_capped' + sysconfig.get_config_var('EXT_SUFFIX'))
    metadata = {
        'module': 'dijkstra_capped', 'configuration': configuration,
        'base_build_metadata': base_metadata,
        'source_sha256': digest(work / 'dijkstra_capped.pyx'),
        'header_sha256': digest(header), 'binary_sha256': digest(binary),
        'patch_sha256': digest(work / 'cap-retained-buckets.patch'),
        'driver_sha256': digest(__file__),
        'change': 'Release drained nonzero buckets above max(64, peak_size_/65)',
    }
    (work / 'build.json').write_text(json.dumps(metadata, indent=2) + '\n')


if __name__ == '__main__':
    main()
