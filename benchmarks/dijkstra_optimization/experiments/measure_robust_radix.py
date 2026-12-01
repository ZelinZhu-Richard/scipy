#!/usr/bin/env python3
"""Compare matched upstream, release, and robust builds on focused API cases."""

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

from build_robust_radix import digest


def cases():
    benchmark_dir = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(benchmark_dir))
    from benchmarks.sparse_csgraph_dijkstra import (
        _sparse_graph, DijkstraForests, DijkstraWideKeys)
    n = 100_000
    sources = np.linspace(0, n-1, 16, dtype=np.int32)
    wide = DijkstraWideKeys()
    wide.setup(n)
    yield 'wide_single', wide.graph, {'indices': 0}
    yield 'wide_multiple', wide.graph, {'indices': wide.indices}
    cycle = DijkstraForests()
    cycle.setup('cycle')
    yield 'cycle_multiple', cycle.graph, {'indices': cycle.indices, 'directed': False}
    vertices = np.arange(n-1, dtype=np.int32)
    chain = csr_array((np.linspace(.25, 1., n-1), (vertices, vertices+1)),
                      shape=(n, n))
    yield 'chain_directed_single', chain, {'indices': 0}
    for kind in ('random', 'grid', 'star'):
        graph = _sparse_graph(n, kind, 'random')
        yield kind+'_single', graph, {'indices': 0}
        yield kind+'_multiple', graph, {'indices': sources}
        yield kind+'_min_only', graph, {'indices': sources, 'min_only': True}
    # A narrow prefix does not guarantee a narrow frontier later.
    prefix = 512
    rows = np.r_[np.arange(prefix-1), np.full(n-prefix, prefix-1)]
    cols = np.arange(1, n)
    rng = np.random.default_rng(1853)
    data = np.r_[np.full(prefix-1, .5), rng.uniform(.25, 1., n-prefix)]
    graph = csr_array((data, (rows, cols)), shape=(n, n))
    yield 'late_branch_single', graph, {'indices': 0}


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
    parser.add_argument('--robust-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=6)
    parser.add_argument('--sample-time', type=float, default=.025)
    parser.add_argument('--cases', nargs='+')
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    reference = args.reference_build_dir.resolve()
    robust = args.robust_build_dir.resolve()
    reference_info = json.loads((reference/'build.json').read_text())
    robust_info = json.loads((robust/'build.json').read_text())
    sys.path[:0] = [str(reference), str(robust)]
    upstream = importlib.import_module('dijkstra_baseline')
    old = importlib.import_module('dijkstra_candidate')
    new = importlib.import_module(robust_info['module'])
    assert digest(upstream.__file__) == reference_info['baseline']['binary_sha256']
    assert digest(old.__file__) == reference_info['candidate']['binary_sha256']
    assert digest(new.__file__) == robust_info['binary_sha256']
    assert robust_info['reference_build_metadata'] == reference_info
    assert (robust_info['configuration'] == reference_info['candidate']['configuration']
            == reference_info['baseline']['configuration'])
    assert digest(robust/'dijkstra_robust.pyx') == robust_info['source_sha256']
    assert digest(robust/'dijkstra_radix_heap.h') == robust_info['header_sha256']
    functions = {'upstream': upstream.dijkstra, 'release': old.dijkstra,
                 'robust': new.dijkstra}
    records = []
    for label, graph, kwargs in cases():
        if args.cases and label not in args.cases:
            continue
        expected = upstream.dijkstra(graph, **kwargs)
        for function in functions.values():
            np.testing.assert_array_equal(function(graph, **kwargs), expected)
        del expected
        counts = {name: calibrate(function, graph, kwargs, args.sample_time)
                  for name, function in functions.items()}
        values = {name: [] for name in functions}
        enabled = gc.isenabled()
        gc.disable()
        try:
            names = list(functions)
            for repeat in range(args.repeats):
                offset = repeat % len(names)
                for name in names[offset:] + names[:offset]:
                    elapsed = batch(functions[name], graph, kwargs, counts[name])
                    values[name].append(elapsed/counts[name])
        finally:
            if enabled:
                gc.enable()
        medians = {name: statistics.median(samples) for name, samples in values.items()}
        data_hash = hashlib.sha256()
        for array in (graph.data, graph.indices, graph.indptr,
                      np.asarray(kwargs['indices'])):
            data_hash.update(array.tobytes())
        row = {'case': label, 'vertices': graph.shape[0], 'stored_edges': graph.nnz,
               'graph_sha256': data_hash.hexdigest(), 'counts': counts,
               'samples': values, 'seconds': medians,
               'speedup_over_upstream': medians['upstream']/medians['robust'],
               'speedup_over_release': medians['release']/medians['robust']}
        records.append(row)
        print(label, {key: round(value*1000, 3) for key, value in medians.items()},
              f"upstream/new={row['speedup_over_upstream']:.3f}x "
              f"release/new={row['speedup_over_release']:.3f}x", flush=True)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__),
        'build_metadata': {'reference': reference_info, 'robust': robust_info},
        'settings': {'cpu': args.cpu, 'repeats': args.repeats,
                     'sample_seconds': args.sample_time, 'rotating_order': True,
                     'cases': args.cases},
        'measurements': records,
        'limitations': ['One host, focused comparison; final integrated release needs its own run.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
