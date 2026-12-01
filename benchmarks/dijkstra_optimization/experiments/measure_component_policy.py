"""Compare an exact component policy with the current robust public API."""

import argparse
from datetime import datetime, timezone
import gc
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import statistics
import sys

import numpy as np
from scipy.sparse import csr_array, random_array

from build_dense_crossover import digest
from measure_dense_crossover import batch, calibrate, cases as crossover_cases


def cases():
    yield from crossover_cases()
    rng = np.random.default_rng(53891)
    for n in (384, 1024):
        graph = random_array(
            (n, n), density=.5, format='csr', rng=rng,
            data_sampler=lambda size: rng.uniform(.25, 1.25, size))
        yield (f'boundary_positive_n{n}', graph, 'policy_boundary',
               dict(method='D', directed=False))
        if n == 384:
            for limit in (0., .5):
                yield (f'boundary_limited_n{n}_limit{limit:g}', graph,
                       'policy_boundary', dict(directed=False, limit=limit))
            nonfinite = graph.copy()
            nonfinite.data[::2] = np.inf
            nonfinite.data[1::2] = np.nan
            yield ('boundary_nonfinite_n384', nonfinite, 'policy_boundary',
                   dict(method='D', directed=False))
    n = 384
    rows, cols = np.indices((n, n))
    mask = rows // (n // 2) == cols // (n // 2)
    # Positive self-loops make E exactly C*C/2 without connecting the halves.
    graph = csr_array((rng.uniform(.25, 1.25, mask.sum()),
                       (rows[mask], cols[mask])), shape=(n, n))
    yield ('boundary_disconnected_n384', graph, 'policy_boundary',
           dict(method='D', directed=False))
    base = random_array(
        (n, n), density=.015625, format='csr', rng=rng,
        data_sampler=lambda size: rng.uniform(.25, 1.25, size))
    graph = csr_array((np.repeat(base.data, 32), np.repeat(base.indices, 32),
                       base.indptr * 32), shape=(n, n))
    yield ('boundary_duplicates_n384', graph, 'policy_boundary',
           dict(method='D', directed=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--policy-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=7)
    parser.add_argument('--sample-time', type=float, default=.05)
    parser.add_argument('--case-regex')
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    reference = args.reference_build_dir.resolve()
    work = args.policy_build_dir.resolve()
    ref_info = json.loads((reference / 'build.json').read_text())
    new_info = json.loads((work / 'build.json').read_text())
    assert new_info['reference_build_metadata'] == ref_info
    assert (new_info['configuration'] == ref_info['candidate']['configuration']
            == ref_info['baseline']['configuration'])
    sys.path[:0] = [str(reference), str(work)]
    upstream = importlib.import_module('dijkstra_baseline')
    old = importlib.import_module('dijkstra_candidate')
    new = importlib.import_module(new_info['module'])
    assert digest(upstream.__file__) == ref_info['baseline']['binary_sha256']
    assert digest(old.__file__) == ref_info['candidate']['binary_sha256']
    assert digest(new.__file__) == new_info['binary_sha256']
    assert digest(work / (new_info['module'] + '.pyx')) == new_info['source_sha256']
    assert digest(work / 'dijkstra_radix_heap.h') == new_info['header_sha256']
    functions = {'robust': old, 'policy': new}
    report = {
        'started_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__),
        'case_generator_sha256': digest(Path(__file__).with_name('measure_dense_crossover.py')),
        'build_metadata': {'reference': ref_info, 'policy': new_info},
        'platform': platform.platform(),
        'cpu_model': next(line.split(':', 1)[1].strip()
                          for line in Path('/proc/cpuinfo').read_text().splitlines()
                          if line.startswith('model name')),
        'settings': {'cpu': args.cpu, 'repeats': args.repeats,
                     'sample_seconds': args.sample_time, 'alternating_order': True,
                     'case_regex': args.case_regex,
                     'thread_environment': {key: os.environ.get(key) for key in
                                            ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS')}},
        'measurements': [], 'run_complete': False,
        'limitations': ['One host; subset and independent controls do not replace '
                        'a complete primary or additional-suite measurement.'],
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
        calls = {key: getattr(module, entrypoint) for key, module in functions.items()}
        expected = getattr(upstream, entrypoint)(graph, **kwargs)
        for function in calls.values():
            actual = function(graph, **kwargs)
            assert actual.dtype == expected.dtype
            np.testing.assert_array_equal(actual, expected)
        del actual, expected
        counts = {name: calibrate(function, graph, kwargs, args.sample_time)
                  for name, function in calls.items()}
        samples = {name: [] for name in functions}
        enabled = gc.isenabled()
        gc.disable()
        try:
            for repeat in range(args.repeats):
                order = list(calls) if repeat % 2 == 0 else list(calls)[::-1]
                for name in order:
                    samples[name].append(batch(calls[name], graph, kwargs,
                                               counts[name]) / counts[name])
        finally:
            if enabled:
                gc.enable()
        medians = {name: statistics.median(values) for name, values in samples.items()}
        record = {
            'case': label, 'suite': suite, 'entrypoint': entrypoint, 'kwargs': kwargs,
            'vertices': graph.shape[0], 'stored_edges': graph.nnz,
            'input_array_sha256': {name: hashlib.sha256(
                getattr(graph, name).tobytes()).hexdigest()
                for name in ('data', 'indices', 'indptr')},
            'counts': counts, 'samples': samples, 'seconds': medians,
            'speedup_over_robust': medians['robust'] / medians['policy'],
            'correctness': 'exact distances and dtype against pinned upstream',
        }
        report['measurements'].append(record)
        save()
        print(label, {key: round(value * 1000, 4) for key, value in medians.items()},
              f"robust/policy={record['speedup_over_robust']:.3f}x", flush=True)
    report['run_complete'] = True
    report['completed_utc'] = datetime.now(timezone.utc).isoformat()
    save()


if __name__ == '__main__':
    main()
