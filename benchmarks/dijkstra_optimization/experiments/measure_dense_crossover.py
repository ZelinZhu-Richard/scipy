"""Measure full-call dense-scan costs without changing the primary benchmark.

This probe deliberately forces alternative algorithms on the same inputs.
It measures a crossover, not a final dispatch policy. All records, including
unfavorable controls, are retained separately from the primary suite.
"""

import argparse
from datetime import datetime, timezone
import gc
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import sys
import time

import numpy as np
from scipy.sparse import csr_array, random_array
from scipy.sparse.csgraph import connected_components

from build_dense_crossover import digest


def cases():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from benchmarks.sparse_csgraph_dijkstra import DijkstraDensity
    os.environ['SCIPY_XSLOW'] = '1'
    for n in (10, 100, 1000):
        for density in (.1, .3, .5, .9):
            benchmark = DijkstraDensity()
            benchmark.setup(n, density)
            yield (f'primary_n{n}_d{density:g}', benchmark.graph, 'existing_primary',
                   dict(method='D', directed=False))
    rng = np.random.default_rng(20261201)
    for n in (96, 384):
        for density in (.03125, .0625, .125, .25, .5):
            graph = random_array(
                (n, n), density=density, format='csr', rng=rng,
                data_sampler=lambda size: rng.uniform(.25, 1.25, size))
            yield (f'positive_n{n}_d{density:g}', graph, 'independent_control',
                   dict(method='D', directed=False))
            # Groups of four vertices joined by explicit zero-cost paths.
            # Positive links and all other topology remain identical.
            rows = np.arange(n - 1)
            rows = rows[rows % 4 != 3]
            # Preserve zero entries by direct COO concatenation rather than
            # sparse addition, which is allowed to eliminate explicit zeros.
            coo = graph.tocoo()
            rr = np.r_[coo.row, rows]
            cc = np.r_[coo.col, rows + 1]
            data = np.r_[coo.data, np.zeros(rows.size)]
            grouped = csr_array((data, (rr, cc)), shape=(n, n))
            for row in rows:
                start, end = grouped.indptr[row:row + 2]
                positions = np.flatnonzero(grouped.indices[start:end] == row + 1)
                grouped.data[start + positions] = 0
            yield (f'grouped_n{n}_d{density:g}', grouped, 'independent_control',
                   dict(method='D', directed=False))
            if n == 384 and density in (.0625, .125, .25):
                for limit in (0., .5):
                    yield (f'limited_n{n}_d{density:g}_limit{limit:g}', graph,
                           'independent_limited_control',
                           dict(directed=False, limit=limit))
    for density in (.0625, .125, .25):
        n = 1024
        graph = random_array(
            (n, n), density=density, format='csr', rng=rng,
            data_sampler=lambda size: rng.uniform(.25, 1.25, size))
        yield (f'positive_n{n}_d{density:g}', graph, 'independent_large_control',
               dict(method='D', directed=False))
    n = 384
    for blocks in (4, 8, 16):
        rows, cols = np.indices((n, n))
        mask = ((rows // (n // blocks)) == (cols // (n // blocks))) & (rows != cols)
        data = rng.uniform(.25, 1.25, mask.sum())
        graph = csr_array((data, (rows[mask], cols[mask])), shape=(n, n))
        yield (f'disconnected_n{n}_blocks{blocks}', graph, 'independent_control',
               dict(method='D', directed=False))
    # Repeated stored entries increase E without increasing true adjacency.
    # Preserve raw duplicate CSR storage to test that dispatch assumption.
    base = random_array(
        (n, n), density=.015625, format='csr', rng=rng,
        data_sampler=lambda size: rng.uniform(.25, 1.25, size))
    for copies in (4, 8, 16):
        graph = csr_array((np.repeat(base.data, copies),
                           np.repeat(base.indices, copies), base.indptr * copies),
                          shape=(n, n))
        yield (f'duplicates_n{n}_copies{copies}', graph, 'independent_control',
               dict(method='D', directed=False))


def batch(function, graph, kwargs, count):
    start = time.perf_counter_ns()
    for _ in range(count):
        function(graph, **kwargs)
    return (time.perf_counter_ns() - start) * 1e-9


def calibrate(function, graph, kwargs, target):
    count = 1
    while True:
        elapsed = batch(function, graph, kwargs, count)
        if elapsed >= target:
            return count
        count *= max(2, min(10, int(target / max(elapsed, 1e-9)) + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--probe-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=7)
    parser.add_argument('--sample-time', type=float, default=.05)
    parser.add_argument('--case-regex')
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    reference = args.reference_build_dir.resolve()
    work = args.probe_build_dir.resolve()
    reference_info = json.loads((reference / 'build.json').read_text())
    probe_info = json.loads((work / 'build.json').read_text())
    assert probe_info['reference_build_metadata'] == reference_info
    assert (probe_info['configuration'] == reference_info['candidate']['configuration']
            == reference_info['baseline']['configuration'])
    sys.path[:0] = [str(reference), str(work)]
    upstream = importlib.import_module('dijkstra_baseline')
    release = importlib.import_module('dijkstra_candidate')
    probe = importlib.import_module(probe_info['module'])
    assert digest(upstream.__file__) == reference_info['baseline']['binary_sha256']
    assert digest(release.__file__) == reference_info['candidate']['binary_sha256']
    assert digest(probe.__file__) == probe_info['binary_sha256']
    assert digest(work / 'dijkstra_dense_probe.pyx') == probe_info['source_sha256']
    assert digest(work / 'dijkstra_radix_heap.h') == probe_info['header_sha256']
    modes = ('release', 'heap', 'dense', 'active')

    def select(mode, entrypoint):
        if mode == 'release':
            return getattr(release, entrypoint)
        probe._dense_factor = 0 if mode == 'heap' else math.inf
        probe._dense_active = mode == 'active'
        return getattr(probe, entrypoint)

    report = {
        'started_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__),
        'build_metadata': {'reference': reference_info, 'probe': probe_info},
        'settings': {'cpu': args.cpu, 'repeats': args.repeats,
                     'sample_seconds': args.sample_time, 'rotating_order': True,
                     'case_regex': args.case_regex,
                     'thread_environment': {key: os.environ.get(key) for key in
                                            ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS')}},
        'measurements': [], 'run_complete': False,
        'limitations': ['One host. Forced algorithms are diagnostic controls, '
                        'not a proposed dispatch or the primary aggregate.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def save():
        temporary = args.output.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(report, indent=2) + '\n')
        temporary.replace(args.output)

    for label, graph, suite, kwargs in cases():
        if args.case_regex and not re.search(args.case_regex, label):
            continue
        entrypoint = 'shortest_path' if 'method' in kwargs else 'dijkstra'
        expected = getattr(upstream, entrypoint)(graph, **kwargs)
        for mode in modes:
            np.testing.assert_array_equal(select(mode, entrypoint)(graph, **kwargs),
                                          expected)
        del expected
        counts = {mode: calibrate(select(mode, entrypoint), graph, kwargs, args.sample_time)
                  for mode in modes}
        samples = {mode: [] for mode in modes}
        enabled = gc.isenabled()
        gc.disable()
        try:
            for repeat in range(args.repeats):
                offset = repeat % len(modes)
                for mode in modes[offset:] + modes[:offset]:
                    elapsed = batch(select(mode, entrypoint), graph, kwargs, counts[mode])
                    samples[mode].append(elapsed / counts[mode])
        finally:
            if enabled:
                gc.enable()
        medians = {mode: statistics.median(values) for mode, values in samples.items()}
        zero_graph = graph.copy()
        zero_graph.data = (zero_graph.data == 0).astype(np.float64)
        zero_graph.eliminate_zeros()
        components = int(connected_components(zero_graph, directed=False,
                                             return_labels=False))
        hash_input = hashlib.sha256()
        for array in (graph.data, graph.indices, graph.indptr):
            hash_input.update(array.tobytes())
        record = {
            'case': label, 'suite': suite, 'entrypoint': entrypoint, 'kwargs': kwargs,
            'vertices': graph.shape[0],
            'stored_edges': graph.nnz, 'components': components,
            'dense_elements_per_edge': components**2 / max(1, graph.nnz),
            'graph_sha256': hash_input.hexdigest(), 'counts': counts,
            'samples': samples, 'seconds': medians,
            'active_over_heap': medians['heap'] / medians['active'],
            'active_over_dense': medians['dense'] / medians['active'],
            'correctness': 'exact distances against pinned upstream, every mode',
        }
        report['measurements'].append(record)
        save()
        print(label, f'C={components}',
              {key: round(value * 1000, 4) for key, value in medians.items()},
              f"heap/active={record['active_over_heap']:.3f}x", flush=True)
    report['run_complete'] = True
    report['completed_utc'] = datetime.now(timezone.utc).isoformat()
    save()


if __name__ == '__main__':
    main()
