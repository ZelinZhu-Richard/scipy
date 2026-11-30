#!/usr/bin/env python3
"""Build isolated capped radix queues with deterministic redistribution budgets."""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import sysconfig


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def adapt_header(original, budget):
    assert 'work_credit_' not in original and 'peak_size_' in original
    changed = original.replace('#include <cstring>\n',
                               '#include <cstring>\n#include <functional>\n')
    start = changed.index('    void push(const value_type& value) {')
    stop = changed.index('    value_type top() {', start)
    changed = changed[:start] + '''    void push(const value_type& value) {
        if (binary_mode_) {
            binary_heap_.push(value);
        } else {
            // Normalize signed zero; a drained queue can begin another source.
            const double distance = value.first == 0.0 ? 0.0 : -value.first;
            const auto key = to_key(distance);
            if (empty() && key == 0) {
                last_ = 0;
            }
            assert(key >= last_);
            buckets_[bucket_index(key ^ last_)].emplace_back(key, value.second);
            const auto maximum = std::numeric_limits<std::size_t>::max();
            work_credit_ = work_credit_ > maximum - redistribution_budget_
                ? maximum : work_credit_ + redistribution_budget_;
        }
        ++size_;
        peak_size_ = std::max(peak_size_, size_);
    }

''' + changed[stop:]
    changed = changed.replace('''    value_type top() {
        assert(!empty());
''', '''    value_type top() {
        assert(!empty());
        if (binary_mode_) {
            return binary_heap_.top();
        }
''', 1)
    changed = changed.replace('''            auto& bucket = buckets_[i];
            last_''', '''            auto& bucket = buckets_[i];
            if (bucket.size() > work_credit_) {
                switch_to_binary();
                return binary_heap_.top();
            }
            work_credit_ -= bucket.size();
            last_''', 1)
    changed = changed.replace('''        assert(!buckets_[0].empty());
        buckets_[0].pop_back();
        --size_;
''', '''        assert(!empty());
        if (binary_mode_) {
            binary_heap_.pop();
        } else {
            assert(!buckets_[0].empty());
            buckets_[0].pop_back();
        }
        --size_;
''', 1)
    changed = changed.replace('    std::size_t peak_size_ = 0;\n',
                             '''    std::size_t peak_size_ = 0;
    // Each successful insertion buys a fixed amount of redistribution work.
    // The fallback persists when the queue is reused for another source.
    static constexpr std::size_t redistribution_budget_ = BUDGET;
    std::size_t work_credit_ = 0;
    bool binary_mode_ = false;
    DijkstraBinaryHeap binary_heap_;

    void switch_to_binary() {
        std::vector<value_type> entries;
        entries.reserve(size_);
        for (const auto& bucket : buckets_) {
            for (const auto& value : bucket) {
                entries.emplace_back(-from_key(value.first), value.second);
            }
        }
        // Moving the vector into priority_queue performs linear-time heapify.
        binary_heap_ = DijkstraBinaryHeap(std::less<value_type>(),
                                          std::move(entries));
        for (auto& bucket : buckets_) {
            std::vector<entry_type>().swap(bucket);
        }
        binary_mode_ = true;
    }
'''.replace('BUDGET', str(budget)), 1)
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-build-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--budgets', nargs='+', type=int, default=[8, 16])
    parser.add_argument('--cpu', type=int, default=2)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    source = args.source_build_dir.resolve()
    base_metadata = json.loads((source/'build.json').read_text())
    assert digest(source/'dijkstra_capped.pyx') == base_metadata['source_sha256']
    assert digest(source/'dijkstra_radix_heap.h') == base_metadata['header_sha256']
    configuration = base_metadata['configuration']
    original = (source/'dijkstra_radix_heap.h').read_text()
    output = args.build_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.chdir(output)
    import Cython
    from Cython.Build import cythonize
    import numpy as np
    from setuptools import Extension, setup

    assert configuration['python'] == sys.version
    assert configuration['numpy'] == np.__version__
    assert configuration['cython'] == Cython.__version__
    for key, expected in configuration['environment'].items():
        assert os.environ.get(key) == expected, key
    for key, expected in configuration['python_build_flags'].items():
        assert sysconfig.get_config_var(key) == expected, key
    for budget in args.budgets:
        if budget < 1:
            raise ValueError('Budgets must be positive')
        module = f'dijkstra_adaptive{budget}'
        work = output / str(budget)
        work.mkdir(exist_ok=True)
        source_file = work / (module + '.pyx')
        shutil.copy(source/'dijkstra_capped.pyx', source_file)
        for pattern in ('*.h', '*.hpp', '*.pxi'):
            for filename in source.glob(pattern):
                shutil.copy(filename, work/filename.name)
        header = work/'dijkstra_radix_heap.h'
        changed = adapt_header(original, budget)
        header.write_text(changed)
        patch = ''.join(difflib.unified_diff(
            original.splitlines(True), changed.splitlines(True),
            fromfile='a/scipy/sparse/csgraph/dijkstra_radix_heap.h',
            tofile='b/scipy/sparse/csgraph/dijkstra_radix_heap.h'))
        (work/'adaptive-budget.patch').write_text(patch)
        extension = Extension(
            module, [str(source_file)], language='c++',
            include_dirs=[np.get_include(), str(work)],
            extra_compile_args=configuration['extra_compile_args'])
        setup(name=module, packages=[],
              ext_modules=cythonize([extension], quiet=True, force=True,
                                    compiler_directives=configuration['compiler_directives']),
              script_args=['build_ext', '--force', '--build-lib', str(work),
                           '--build-temp', str(work/'temp')])
        binary = work / (module + sysconfig.get_config_var('EXT_SUFFIX'))
        metadata = {
            'module': module, 'budget_per_push': budget,
            'configuration': configuration, 'base_build_metadata': base_metadata,
            'source_sha256': digest(source_file), 'header_sha256': digest(header),
            'binary_sha256': digest(binary), 'driver_sha256': digest(__file__),
        }
        (work/'build.json').write_text(json.dumps(metadata, indent=2) + '\n')


if __name__ == '__main__':
    main()
