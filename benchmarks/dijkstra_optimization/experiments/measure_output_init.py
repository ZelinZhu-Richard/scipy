#!/usr/bin/env python3
"""Check and measure deferred output filling against its frozen reference."""

import argparse
from datetime import datetime, timezone
import gc
import hashlib
import importlib
import json
import os
from pathlib import Path
import statistics
import sys
import time
import warnings

import numpy as np
from scipy.sparse import csr_array

from build_output_init import digest


def zero_chain(n, components=1, bridge=None):
    rows = np.arange(max(n-1, 0), dtype=np.int32)
    weights = np.zeros(rows.size)
    if components == 2:
        middle = n//2-1
        if bridge is None:
            keep = rows != middle
            rows, weights = rows[keep], weights[keep]
        else:
            weights[middle] = bridge
    return csr_array((weights, (rows, rows+1)), shape=(n, n))


def positive_graph(n, degree=4):
    rng = np.random.default_rng(91734+n+degree)
    rows = np.repeat(np.arange(n, dtype=np.int32), degree)
    columns = rng.integers(n, size=rows.size, dtype=np.int32)
    weights = rng.uniform(.125, 4, size=rows.size)
    return csr_array((weights, (rows, columns)), shape=(n, n))


def timed_cases():
    for n in (1024, 4096):
        yield f'zero_connected_{n}', zero_chain(n), dict(directed=False)
        yield f'zero_two_disconnected_{n}', zero_chain(n, 2), dict(directed=False)
    yield 'zero_bridge_4096', zero_chain(4096, 2, .75), dict(directed=False)
    yield 'zero_bridge_finite_4096', zero_chain(4096, 2, .75), dict(directed=False, limit=.5)
    yield 'positive_all_pairs_128', positive_graph(128), dict(directed=False)
    yield 'positive_dense_128', positive_graph(128, 80), dict(directed=False)
    indices = np.linspace(0, 1999, 16, dtype=np.int32)
    yield 'positive_explicit_16', positive_graph(2000), dict(directed=False, indices=indices)
    yield 'zero_explicit_16', zero_chain(2000), dict(directed=False, indices=indices)
    yield 'zero_min_only', zero_chain(2000), dict(directed=False, indices=indices, min_only=True)
    yield 'zero_predecessors', zero_chain(300), dict(directed=False, return_predecessors=True)
    yield 'positive_finite_limit', positive_graph(2000), dict(directed=False, indices=indices, limit=.5)
    yield 'zero_nan_limit', zero_chain(500), dict(directed=False, limit=np.nan)
    yield 'zero_directed', zero_chain(500), dict(directed=True)
    yield 'zero_unweighted', zero_chain(500), dict(directed=False, unweighted=True)


def assert_same(left, right):
    if isinstance(left, tuple):
        assert isinstance(right, tuple) and len(left) == len(right)
        for a, b in zip(left, right):
            np.testing.assert_array_equal(a, b, strict=True)
    else:
        np.testing.assert_array_equal(left, right, strict=True)


def observed(function, graph, kwargs):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        try:
            result = function(graph, **kwargs)
        except Exception as error:
            result = (type(error).__name__, str(error))
            failed = True
        else:
            failed = False
    return result, failed, [(item.category.__name__, str(item.message)) for item in caught]


def verify(old, new):
    count = 0
    graph_cases = [csr_array((0, 0)), csr_array((1, 1)), zero_chain(1),
                   zero_chain(8), zero_chain(8, 2), zero_chain(8, 2, .75),
                   positive_graph(8), positive_graph(8, 7)]
    nonfinite = csr_array(([0., np.inf, np.nan, .75], ([0, 1, 2, 3], [1, 2, 3, 4])),
                         shape=(5, 5))
    negative = csr_array(([-1., 2.5], ([0, 1], [1, 2])), shape=(3, 3))
    graph_cases.append(nonfinite)
    for graph in graph_cases:
        n = graph.shape[0]
        index_cases = [None, np.array([], dtype=np.int32)]
        if n:
            index_cases += [0, [0, n-1, 0], np.array([[0, -1]], dtype=np.int32)]
        for directed in (False, True):
            for indices in index_cases:
                for min_only in (False, True):
                    for predecessors in (False, True):
                        for limit in (np.inf, 0., .5, np.nan):
                            kwargs = dict(directed=directed, indices=indices,
                                          min_only=min_only, return_predecessors=predecessors,
                                          limit=limit)
                            left = observed(old, graph, kwargs)
                            right = observed(new, graph, kwargs)
                            assert left[1:] == right[1:]
                            if left[1]:
                                assert left[0] == right[0]
                            else:
                                assert_same(left[0], right[0])
                            count += 1
    # Positive/negative warning semantics and explicit unweighted dispatch.
    for graph, kwargs in [(negative, dict(indices=0)),
                          (zero_chain(8), dict(unweighted=True, directed=False)),
                          (zero_chain(8, 2), dict(unweighted=True, directed=False,
                                                return_predecessors=True)),
                          (positive_graph(8), dict(limit=-1)),
                          (positive_graph(8), dict(indices=[8]))]:
        left, right = observed(old, graph, kwargs), observed(new, graph, kwargs)
        assert left[1:] == right[1:]
        if left[1]:
            assert left[0] == right[0]
        else:
            assert_same(left[0], right[0])
        count += 1
    # Analytic expectations detect shared failure on incompletely filled output.
    for n, components, bridge, limit in [(32, 1, None, np.inf),
                                        (32, 2, None, np.inf),
                                        (32, 2, .75, np.inf),
                                        (32, 2, .75, .5)]:
        graph = zero_chain(n, components, bridge)
        expected = np.zeros((n, n))
        if components == 2:
            cross = .75 if bridge is not None and bridge <= limit else np.inf
            expected[:n//2, n//2:] = cross
            expected[n//2:, :n//2] = cross
        for _ in range(3):
            # Repeated calls exercise reused allocator memory as well as new pages.
            assert_same(new(graph, directed=False, limit=limit), expected)
        count += 3
    return count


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
    parser.add_argument('--output-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=8)
    parser.add_argument('--sample-time', type=float, default=.05)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    reference, candidate = args.reference_build_dir.resolve(), args.output_build_dir.resolve()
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
    assert digest(candidate/'dijkstra_radix_heap.h') == new_info['header_sha256']
    verified = verify(old.dijkstra, new.dijkstra)
    print(f'Verified {verified} API/analytic cases', flush=True)
    records = []
    if not args.verify_only:
        functions = {'active_index': old.dijkstra, 'deferred_fill': new.dijkstra}
        for label, graph, kwargs in timed_cases():
            assert_same(functions['active_index'](graph, **kwargs),
                        functions['deferred_fill'](graph, **kwargs))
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
            for array in (graph.data, graph.indices, graph.indptr,
                          np.asarray(kwargs.get('indices', []))):
                fingerprint.update(array.tobytes())
            row = {'case': label, 'vertices': graph.shape[0], 'stored_edges': graph.nnz,
                   'graph_sha256': fingerprint.hexdigest(), 'counts': counts,
                   'samples': values, 'seconds': medians,
                   'speedup': medians['active_index']/medians['deferred_fill']}
            records.append(row)
            print(label, {name: round(value*1e3, 6) for name, value in medians.items()},
                  f"speedup={row['speedup']:.3f}x", flush=True)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__), 'build_metadata': new_info,
        'verification_cases': verified,
        'settings': {'cpu': args.cpu, 'repeats': args.repeats,
                     'sample_seconds': args.sample_time, 'alternating_order': True},
        'measurements': records,
        'limitations': ['One host and isolated extension; focused current-candidate comparison.',
                        'Large output timings include allocation and deallocation.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
