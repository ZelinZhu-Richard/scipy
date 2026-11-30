#!/usr/bin/env python3
"""Verify and time the isolated weighted-forest prototype against its source."""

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


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def graph_from_arcs(n, arcs, strided=False):
    arcs.sort(key=lambda edge: edge[0])
    rows = np.array([a for a, _, _ in arcs], dtype=np.int32)
    cols = np.array([b for _, b, _ in arcs], dtype=np.int32)
    data = np.array([w for _, _, w in arcs], dtype=np.float64)
    ptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=n))].astype(np.int32)
    graph = csr_array((data, cols, ptr), shape=(n, n))
    if strided:
        for name in ('data', 'indices', 'indptr'):
            old = getattr(graph, name)
            array = np.empty(old.size * 2, dtype=old.dtype)
            array[::2] = old
            setattr(graph, name, array[::2])
            getattr(graph, name).flags.writeable = False
    return graph


def validate_paths(graph, result, selected, min_only):
    distances, predecessors, *labels = result
    rows = [distances] if min_only else distances
    preds = [predecessors] if min_only else predecessors
    adjacency = [{} for _ in range(graph.shape[0])]
    for u in range(graph.shape[0]):
        for j in range(graph.indptr[u], graph.indptr[u + 1]):
            v, weight = int(graph.indices[j]), float(graph.data[j])
            if weight < np.inf:
                adjacency[u][v] = min(adjacency[u].get(v, np.inf), weight)
                adjacency[v][u] = min(adjacency[v].get(u, np.inf), weight)
    for row, (dist, pred) in enumerate(zip(rows, preds)):
        for target in np.flatnonzero(np.isfinite(dist)):
            route = [int(target)]
            while pred[route[-1]] != -9999:
                route.append(int(pred[route[-1]]))
                assert len(route) <= graph.shape[0]
            source = route[-1]
            assert source in selected if min_only else source == selected[row]
            if min_only:
                assert labels[0][target] == source
            value = 0.0
            for u, v in zip(route[::-1], route[-2::-1]):
                value += adjacency[u][v]
            assert value == dist[target], (value, dist[target], route)
        if min_only:
            assert np.all(labels[0][~np.isfinite(dist)] == -9999)


def verify(base, candidate):
    rng = np.random.default_rng(87021)
    weight_values = np.array([0., -0., 1., 2., .1, .3, 1e-300, 1e300,
                              np.finfo(float).max,
                              np.nextafter(0., 1.), np.inf, np.nan])
    queries = forests = cycles = strided = 0
    for iteration in range(200):
        n = int(rng.integers(2, 60))
        arcs = []
        for child in range(1, n):
            if rng.random() < .18:
                continue
            parent = int(rng.integers(child))
            u, v = (parent, child) if rng.random() < .5 else (child, parent)
            w = float(rng.choice(weight_values)) if iteration % 2 else float(rng.random())
            arcs.append((u, v, w))
            if rng.random() < .35:
                arcs.append((v, u, float(rng.random())))
            if rng.random() < .15:
                arcs.append((u, v, float(rng.random())))
        if arcs and rng.random() < .5:
            u = int(rng.integers(n))
            arcs.append((u, u, float(rng.random())))
        assert len(arcs) <= 2*n
        graph = graph_from_arcs(n, arcs, iteration % 3 == 0)
        strided += iteration % 3 == 0
        sources = rng.integers(n, size=min(n, 5), dtype=np.int32)
        for minimum in (False, True):
            kwargs = dict(directed=False, indices=sources, min_only=minimum,
                          return_predecessors=True)
            old, new = base(graph, **kwargs), candidate(graph, **kwargs)
            np.testing.assert_array_equal(new[0], old[0])
            validate_paths(graph, new, sources, minimum)
            queries += 1
        forests += 1
    for n in (3, 4, 30, 100):
        arcs = [(u, (u+1) % n, float(rng.random())+.1) for u in range(n)]
        graph = graph_from_arcs(n, arcs, True)
        for minimum in (False, True):
            kwargs = dict(directed=False, indices=[0, n-1], min_only=minimum,
                          return_predecessors=True)
            old, new = base(graph, **kwargs), candidate(graph, **kwargs)
            for a, b in zip(old, new):
                np.testing.assert_array_equal(a, b)
            queries += 1
        cycles += 1
    for n in (0, 1, 5):
        graph = csr_array((n, n))
        for minimum in (False, True):
            kwargs = dict(directed=False, indices=[], min_only=minimum,
                          return_predecessors=True)
            for a, b in zip(base(graph, **kwargs), candidate(graph, **kwargs)):
                np.testing.assert_array_equal(a, b)
            queries += 1
    graph = graph_from_arcs(8, [(0, 1, .3), (2, 1, .1), (3, 4, .7),
                                (4, 5, .2), (5, 3, .6)], True)
    for selected in ([2, 0, 2], [6, 7], [0, 4]):
        kwargs = dict(directed=False, indices=selected, return_predecessors=True)
        old, new = base(graph, **kwargs), candidate(graph, **kwargs)
        np.testing.assert_array_equal(new[0], old[0])
        validate_paths(graph, new, selected, False)
        queries += 1
    return {'status': 'passed', 'queries': queries, 'forest_graphs': forests,
            'cycle_graphs': cycles, 'strided_readonly_forest_graphs': strided,
            'seed': 87021}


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


def timing_cases(benchmark_class, extended):
    for kind in ('star', 'cycle'):
        for n in (300, 900):
            for minimum in (False, True):
                benchmark = benchmark_class()
                benchmark.setup(n, minimum, 'star')
                graph = benchmark.data
                if kind == 'cycle':
                    rng = np.random.default_rng(1234)
                    graph = csr_array((rng.uniform(.25, 1., n),
                                       (np.arange(n), (np.arange(n)+1) % n)),
                                      shape=(n, n))
                yield kind, n, minimum, graph, benchmark.indices
    if extended:
        for n, component_size in ((10_000, 10_000), (100_000, 100_000),
                                  (100_000, 10), (100_000, 1000)):
            rng = np.random.default_rng(4567)
            rows = np.arange(n-1)
            rows = rows[(rows+1) % component_size != 0]
            graph = csr_array((rng.uniform(.25, 1., len(rows)), (rows, rows+1)),
                              shape=(n, n))
            selected = np.linspace(0, n-1, 16, dtype=np.int32)
            kind = 'chain' if n == component_size else f'trees_{component_size}'
            yield kind, n, False, graph, selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-build-dir', type=Path, required=True)
    parser.add_argument('--forest-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=4)
    parser.add_argument('--repeats', type=int, default=8)
    parser.add_argument('--sample-time', type=float, default=.025)
    parser.add_argument('--extended', action='store_true')
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    source = args.source_build_dir.resolve()
    forest = args.forest_build_dir.resolve()
    metadata = json.loads((source/'build.json').read_text())
    forest_metadata = json.loads((forest/'build.json').read_text())
    sys.path.insert(0, str(source))
    sys.path.insert(0, str(forest))
    base = importlib.import_module('dijkstra_candidate')
    candidate = importlib.import_module(forest_metadata['module'])
    assert digest(base.__file__) == metadata['candidate']['binary_sha256']
    assert digest(candidate.__file__) == forest_metadata['binary_sha256']
    assert metadata['candidate']['configuration'] == forest_metadata['configuration']
    assert metadata == forest_metadata['base_build_metadata']
    benchmark_dir = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(benchmark_dir))
    from benchmarks.sparse_csgraph_dijkstra import Dijkstra
    verification = verify(base.dijkstra, candidate.dijkstra)
    print(verification, flush=True)
    functions = {'components': base.dijkstra, 'forest': candidate.dijkstra}
    records = []
    for kind, n, minimum, graph, selected in timing_cases(Dijkstra, args.extended):
        kwargs = dict(directed=False, indices=selected,
                      min_only=minimum)
        np.testing.assert_array_equal(
            base.dijkstra(graph, **kwargs), candidate.dijkstra(graph, **kwargs))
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
        ratio = medians['components']/medians['forest']
        data_hash = hashlib.sha256()
        for array in (graph.data, graph.indices, graph.indptr, selected):
            data_hash.update(memoryview(array).cast('B'))
        records.append({'kind': kind, 'vertices': n, 'min_only': minimum,
                        'stored_edges': graph.nnz, 'graph_sha256': data_hash.hexdigest(),
                        'counts': counts, 'samples': values, 'seconds': medians,
                        'speedup': ratio})
        print(f'{kind:5} {n:3} min_only={str(minimum):5} {ratio:.3f}x '
              f'{medians}', flush=True)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__),
        'benchmark_sha256': digest(benchmark_dir/'benchmarks/sparse_csgraph_dijkstra.py'),
        'build_metadata': {'components': metadata, 'forest': forest_metadata},
        'settings': {'cpu': args.cpu, 'repeats': args.repeats,
                     'sample_seconds': args.sample_time, 'alternating_order': True,
                     'extended': args.extended},
        'verification': verification,
        'measurements': records,
        'limitations': ['One host, isolated extension, focused workload cells.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
