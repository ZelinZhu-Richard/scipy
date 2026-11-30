#!/usr/bin/env python3
"""Build an isolated adaptive radix queue with a nonempty-bucket bit mask."""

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
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    source = args.source_build_dir.resolve()
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    metadata = json.loads((source/'build.json').read_text())
    configuration = metadata['configuration']
    for name in ('parameters.pxi', 'dijkstra_radix_heap.h'):
        shutil.copy(source/name, work/name)
    source_file = source/(metadata['module']+'.pyx')
    assert digest(source_file) == metadata['source_sha256']
    assert digest(source/'dijkstra_radix_heap.h') == metadata['header_sha256']
    shutil.copy(source_file, work/'dijkstra_masked.pyx')
    header = work/'dijkstra_radix_heap.h'
    original = header.read_text()
    assert 'nonempty_mask_' not in original
    changed = original.replace(
        '            buckets_[bucket_index(key ^ last_)].emplace_back(key, value.second);',
        '            const auto target = bucket_index(key ^ last_);\n'
        '            buckets_[target].emplace_back(key, value.second);\n'
        '            nonempty_mask_ |= UINT64_C(1) << target;')
    changed = changed.replace('''            std::size_t i = 1;
            while (buckets_[i].empty()) {
                ++i;
            }
''', '''            assert(nonempty_mask_ != 0);
            const auto lowest = nonempty_mask_ & -nonempty_mask_;
            const auto i = bucket_index(lowest) - 1;
''')
    changed = changed.replace('''            for (const auto& value : bucket) {
                buckets_[bucket_index(value.first ^ last_)].push_back(value);
            }
            bucket.clear();
''', '''            std::uint64_t redistributed_mask = 0;
            for (const auto& value : bucket) {
                const auto target = bucket_index(value.first ^ last_);
                buckets_[target].push_back(value);
                redistributed_mask |= UINT64_C(1) << target;
            }
            bucket.clear();
            nonempty_mask_ = (nonempty_mask_ & ~(UINT64_C(1) << i))
                | redistributed_mask;
''')
    changed = changed.replace('''            buckets_[0].pop_back();
''', '''            buckets_[0].pop_back();
            if (buckets_[0].empty()) {
                nonempty_mask_ &= ~UINT64_C(1);
            }
''')
    changed = changed.replace('''    std::array<std::vector<entry_type>, 65> buckets_;
    std::uint64_t last_ = 0;
''', '''    // Finite nonnegative keys have a clear sign bit, so only 64 buckets
    // (including bucket zero) are needed.
    std::array<std::vector<entry_type>, 64> buckets_;
    std::uint64_t last_ = 0;
    std::uint64_t nonempty_mask_ = 0;
''')
    changed = changed.replace('''        binary_mode_ = true;
''', '''        nonempty_mask_ = 0;
        binary_mode_ = true;
''')
    header.write_text(changed)
    patch = ''.join(difflib.unified_diff(
        original.splitlines(True), changed.splitlines(True),
        fromfile='a/scipy/sparse/csgraph/dijkstra_radix_heap.h',
        tofile='b/scipy/sparse/csgraph/dijkstra_radix_heap.h'))
    (work/'nonempty-bucket-mask.patch').write_text(patch)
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
        'dijkstra_masked', [str(work/'dijkstra_masked.pyx')], language='c++',
        include_dirs=[np.get_include(), str(work)],
        extra_compile_args=configuration['extra_compile_args'])
    setup(name='dijkstra_masked', packages=[],
          ext_modules=cythonize([extension], quiet=True, force=True,
                                compiler_directives=configuration['compiler_directives']),
          script_args=['build_ext', '--force', '--build-lib', str(work),
                       '--build-temp', str(work/'temp')])
    result = {
        'module': 'dijkstra_masked', 'configuration': configuration,
        'base_build_metadata': metadata,
        'source_sha256': digest(work/'dijkstra_masked.pyx'),
        'header_sha256': digest(header),
        'binary_sha256': digest(work/('dijkstra_masked'+sysconfig.get_config_var('EXT_SUFFIX'))),
        'driver_sha256': digest(__file__),
    }
    (work/'build.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
