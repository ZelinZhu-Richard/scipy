#!/usr/bin/env python3
"""Measure full public calls for the isolated source-index normalization loop."""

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
from scipy.sparse import csr_array

from build_index_loop import digest


def cases():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from benchmarks.sparse_csgraph_dijkstra import Dijkstra
    for n in (30, 300, 900):
        for minimum in (True, False):
            for kind in ('random', 'star'):
                benchmark = Dijkstra()
                benchmark.setup(n, minimum, kind)
                yield (f'primary_{n}_{minimum}_{kind}', benchmark.data,
                       dict(directed=False, indices=benchmark.indices, min_only=minimum))
    benchmark = Dijkstra()
    benchmark.setup(30, False, 'star')
    yield 'all_pairs_control', benchmark.data, dict(directed=False)
    vertices = np.arange(10, dtype=np.int32)
    graph = csr_array((np.ones(10), (vertices, (vertices+1) % 10)), shape=(10, 10))
    indices = np.arange(1_000_000, dtype=np.int32) % 10
    yield 'million_positive_indices', graph, dict(indices=indices, min_only=True)
    indices = indices.copy()
    indices[::2] -= 10
    yield 'million_mixed_indices', graph, dict(indices=indices, min_only=True)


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
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--index-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=8)
    parser.add_argument('--sample-time', type=float, default=.05)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    reference, candidate = args.reference_build_dir.resolve(), args.index_build_dir.resolve()
    old_info = json.loads((reference/'build.json').read_text())
    new_info = json.loads((candidate/'build.json').read_text())
    sys.path[:0] = [str(reference), str(candidate)]
    old = importlib.import_module('dijkstra_candidate')
    new = importlib.import_module(new_info['module'])
    assert digest(old.__file__) == old_info['candidate']['binary_sha256']
    assert digest(new.__file__) == new_info['binary_sha256']
    assert new_info['reference_build_metadata'] == old_info
    assert new_info['configuration'] == old_info['candidate']['configuration']
    assert digest(candidate/(new_info['module']+'.pyx')) == new_info['source_sha256']
    assert digest(candidate/'production_source.pyx') == new_info['production_source_sha256']
    functions = {'robust': old.dijkstra, 'index_loop': new.dijkstra}
    records = []
    for label, graph, kwargs in cases():
        np.testing.assert_array_equal(functions['robust'](graph, **kwargs),
                                      functions['index_loop'](graph, **kwargs), strict=True)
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
        medians = {name: statistics.median(samples) for name, samples in values.items()}
        fingerprint = hashlib.sha256()
        csr = graph.tocsr()
        for array in (csr.data, csr.indices, csr.indptr,
                      np.asarray(kwargs.get('indices', []))):
            fingerprint.update(array.tobytes())
        row = {'case': label, 'vertices': graph.shape[0], 'stored_edges': graph.nnz,
               'graph_sha256': fingerprint.hexdigest(), 'counts': counts,
               'samples': values, 'seconds': medians,
               'speedup': medians['robust']/medians['index_loop']}
        records.append(row)
        print(label, {name: round(value*1e6, 3) for name, value in medians.items()},
              f"speedup={row['speedup']:.3f}x", flush=True)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__), 'build_metadata': new_info,
        'settings': {'cpu': args.cpu, 'repeats': args.repeats,
                     'sample_seconds': args.sample_time, 'alternating_order': True},
        'measurements': records,
        'limitations': ['One host, isolated extension, focused API cases; '
                        'test-only normalization probe is absent from the production patch.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
