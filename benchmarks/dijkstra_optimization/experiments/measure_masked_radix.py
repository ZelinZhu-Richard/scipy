#!/usr/bin/env python3
"""Compare adaptive16 with its nonempty-bucket-mask prototype on normal graphs."""

import argparse
import gc
import hashlib
import importlib
import json
import os
from pathlib import Path
import statistics
import sys
import time
from datetime import datetime, timezone

import numpy as np


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    info = json.loads((path/'build.json').read_text())
    sys.path.insert(0, str(path))
    module = importlib.import_module(info['module'])
    assert digest(module.__file__) == info['binary_sha256']
    assert digest(path/(info['module']+'.pyx')) == info['source_sha256']
    assert digest(path/'dijkstra_radix_heap.h') == info['header_sha256']
    return module, info


def batch(function, graph, kwargs, count):
    start = time.perf_counter_ns()
    for _ in range(count):
        function(graph, **kwargs)
    return (time.perf_counter_ns()-start)*1e-9


def calibrate(function, graph, kwargs, target):
    count = 1
    while True:
        elapsed = batch(function, graph, kwargs, count)
        if elapsed >= target:
            return count
        count *= max(2, min(10, int(target/max(elapsed, 1e-9))+1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adaptive-build-dir', type=Path, required=True)
    parser.add_argument('--masked-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=6)
    parser.add_argument('--sample-time', type=float, default=.025)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    adaptive, adaptive_info = load(args.adaptive_build_dir.resolve())
    masked, masked_info = load(args.masked_build_dir.resolve())
    assert adaptive_info['configuration'] == masked_info['configuration']
    assert adaptive_info['source_sha256'] == masked_info['source_sha256']
    benchmark_dir = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(benchmark_dir))
    from benchmarks.sparse_csgraph_dijkstra import _sparse_graph
    functions = {'adaptive16': adaptive.dijkstra, 'masked': masked.dijkstra}
    n = 100_000
    indices = np.linspace(0, n-1, 16, dtype=np.int32)
    modes = [('single', {'indices': 0}),
             ('multiple', {'indices': indices}),
             ('min_only', {'indices': indices, 'min_only': True})]
    records = []
    for kind in ('random', 'grid', 'star'):
        graph = _sparse_graph(n, kind, 'random')
        data_hash = hashlib.sha256()
        for array in (graph.data, graph.indices, graph.indptr):
            data_hash.update(memoryview(array).cast('B'))
        for mode, kwargs in modes:
            old = adaptive.dijkstra(graph, **kwargs)
            new = masked.dijkstra(graph, **kwargs)
            np.testing.assert_array_equal(new, old)
            del old, new
            counts = {name: calibrate(function, graph, kwargs, args.sample_time)
                      for name, function in functions.items()}
            values = {name: [] for name in functions}
            enabled = gc.isenabled()
            gc.disable()
            try:
                for repeat in range(args.repeats):
                    order = list(functions) if repeat % 2 == 0 else list(functions)[::-1]
                    for name in order:
                        elapsed = batch(functions[name], graph, kwargs, counts[name])
                        values[name].append(elapsed/counts[name])
            finally:
                if enabled:
                    gc.enable()
            medians = {name: statistics.median(samples)
                       for name, samples in values.items()}
            ratio = medians['adaptive16']/medians['masked']
            records.append({'kind': kind, 'mode': mode, 'vertices': n,
                            'stored_edges': graph.nnz, 'graph_sha256': data_hash.hexdigest(),
                            'counts': counts, 'samples': values, 'seconds': medians,
                            'speedup': ratio})
            print(f'{kind:6} {mode:8} {ratio:.3f}x', flush=True)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__),
        'benchmark_sha256': digest(benchmark_dir/'benchmarks/sparse_csgraph_dijkstra.py'),
        'build_metadata': {'adaptive16': adaptive_info, 'masked': masked_info},
        'settings': {'cpu': args.cpu, 'repeats': args.repeats,
                     'sample_seconds': args.sample_time, 'alternating_order': True},
        'measurements': records,
        'geometric_mean_speedup': float(np.exp(np.mean(np.log([r['speedup'] for r in records])))),
        'minimum_speedup': min(r['speedup'] for r in records),
        'limitations': ['One host, nine normal weighted workloads; no broad primary-suite claim.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
