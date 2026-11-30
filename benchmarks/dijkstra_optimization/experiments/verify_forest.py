#!/usr/bin/env python3
"""Verify a forest prototype, including all-pairs guards and new ASV cases."""

import argparse
import importlib
import json
import os
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_array

from measure_forest import digest, validate_paths, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-build-dir', type=Path, required=True)
    parser.add_argument('--forest-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=6)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    source, forest = args.source_build_dir.resolve(), args.forest_build_dir.resolve()
    base_info = json.loads((source/'build.json').read_text())
    forest_info = json.loads((forest/'build.json').read_text())
    sys.path[:0] = [str(source), str(forest)]
    base = importlib.import_module('dijkstra_candidate')
    candidate = importlib.import_module(forest_info['module'])
    assert digest(base.__file__) == base_info['candidate']['binary_sha256']
    assert digest(candidate.__file__) == forest_info['binary_sha256']
    assert digest(forest/(forest_info['module']+'.pyx')) == forest_info['source_sha256']
    assert base_info == forest_info['base_build_metadata']
    focused = verify(base.dijkstra, candidate.dijkstra)
    rng = np.random.default_rng(5892)
    n = 40
    vertices = np.arange(1, n)
    parents = rng.integers(0, vertices)
    graph = csr_array((rng.uniform(.25, 1., n-1), (parents, vertices)), shape=(n, n))
    all_pairs = []
    for kind in ('positive', 'zero', 'nonfinite'):
        current = graph.copy()
        if kind == 'zero':
            current.data[::3] = 0
        elif kind == 'nonfinite':
            current.data[::7] = np.inf
            current.data[::11] = np.nan
        for predecessors in (False, True):
            kwargs = dict(directed=False, return_predecessors=predecessors)
            old, new = base.dijkstra(current, **kwargs), candidate.dijkstra(current, **kwargs)
            np.testing.assert_array_equal(new[0] if predecessors else new,
                                          old[0] if predecessors else old)
            if predecessors:
                validate_paths(current, new, np.arange(n), False)
            all_pairs.append({'kind': kind, 'return_predecessors': predecessors,
                              'status': 'passed'})
    benchmark_dir = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(benchmark_dir))
    from benchmarks.sparse_csgraph_dijkstra import DijkstraForests
    benchmarks = []
    for kind in DijkstraForests.params[0]:
        benchmark = DijkstraForests()
        benchmark.setup(kind)
        old = base.dijkstra(benchmark.graph, directed=False, indices=benchmark.indices)
        new = candidate.dijkstra(benchmark.graph, directed=False, indices=benchmark.indices)
        np.testing.assert_array_equal(new, old)
        benchmarks.append({'kind': kind, 'shape': list(new.shape),
                           'stored_edges': benchmark.graph.nnz, 'status': 'passed'})
    result = {'status': 'passed', 'driver_sha256': digest(__file__),
              'build_metadata': forest_info, 'focused': focused,
              'all_pairs': all_pairs, 'asv': benchmarks}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print({'status': 'passed', 'focused_queries': focused['queries'],
           'all_pairs': len(all_pairs), 'asv_cases': len(benchmarks)}, flush=True)


if __name__ == '__main__':
    main()
