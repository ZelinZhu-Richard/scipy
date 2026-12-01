"""Check forced dense probe modes against the pinned upstream implementation."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def targeted_cases():
    import numpy as np
    from scipy.sparse import csr_array

    tiny = np.nextafter(0., 1.)
    large = np.finfo(float).max
    cases = [
        ('isolated_with_self_loops', 9, [0, 1, 2, 3], [0, 1, 2, 3],
         [2.5, np.nan, np.inf, -0.]),
        ('floating_path_order_and_overflow', 10, [0, 1, 2, 3, 5, 6],
         [1, 2, 3, 4, 6, 7], [1e16, 1., 1., tiny, large, large]),
        ('equal_label_branches', 9, [0, 0, 0, 0, 1, 2, 3, 4],
         [1, 2, 3, 4, 8, 8, 8, 8], [2.5] * 8),
        ('interleaved_zero_components', 12,
         [0, 3, 6, 1, 4, 7, 2, 5, 8, 0, 1, 0, 2, 0],
         [3, 6, 9, 4, 7, 10, 5, 8, 11, 1, 2, 2, 1, 1],
         [0.] * 9 + [tiny, 1e16, 1e16 + 2., 1e16 + 4., np.nan]),
        ('parallel_asymmetric_and_nonfinite', 8,
         [0, 0, 1, 1, 1, 2, 3, 1, 2, 3],
         [1, 1, 0, 2, 2, 3, 4, 1, 5, 6],
         [5., 8., 2., 1., np.nan, np.inf, .5, 7., 0., tiny]),
    ]
    for number, (name, n, rows, cols, data) in enumerate(cases):
        rows = np.asarray(rows)
        order = np.argsort(rows, kind='stable')
        indptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=n))]
        graph = csr_array((np.asarray(data)[order], np.asarray(cols)[order],
                           indptr), shape=(n, n))
        if number == 3:
            graph = graph.tocsc()
        elif number == 4:
            for attribute in ('data', 'indices', 'indptr'):
                original = getattr(graph, attribute)
                backing = np.empty(original.size * 2, dtype=original.dtype)
                backing[::2] = original
                setattr(graph, attribute, backing[::2])
        for array in (graph.data, graph.indices, graph.indptr):
            array.flags.writeable = False
        for limit in (0., tiny, np.nextafter(1e16, 0.), 1e16, np.inf, np.nan):
            yield name, graph, limit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--probe-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=6)
    parser.add_argument('--seed', type=int, default=20261201)
    args = parser.parse_args()
    if not __debug__:
        parser.error('run without Python -O so verification assertions execute')
    os.sched_setaffinity(0, {args.cpu})
    reference = args.reference_build_dir.resolve()
    work = args.probe_build_dir.resolve()
    output = args.output.resolve()
    reference_info = json.loads((reference / 'build.json').read_text())
    probe_info = json.loads((work / 'build.json').read_text())
    assert probe_info['reference_build_metadata'] == reference_info
    os.chdir(work)
    sys.path[:0] = [str(reference), str(work),
                   str(Path(__file__).resolve().parents[1])]
    baseline = importlib.import_module('dijkstra_baseline')
    release = importlib.import_module('dijkstra_candidate')
    probe = importlib.import_module(probe_info['module'])
    assert digest(baseline.__file__) == reference_info['baseline']['binary_sha256']
    assert digest(release.__file__) == reference_info['candidate']['binary_sha256']
    assert digest(probe.__file__) == probe_info['binary_sha256']
    assert digest(work / 'dijkstra_dense_probe.pyx') == probe_info['source_sha256']
    assert digest(work / 'dijkstra_radix_heap.h') == probe_info['header_sha256']
    import numpy as np
    import fuzz

    report = {
        'status': 'running',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'cpu_affinity': sorted(os.sched_getaffinity(0)),
        'seed': args.seed,
        'driver_sha256': digest(__file__),
        'fuzz_runner_sha256': digest(fuzz.__file__),
        'build_metadata': {'reference': reference_info, 'probe': probe_info},
        'settings': {'iterations': 50, 'zero_iterations': 50,
                     'forest_iterations': 25},
        'runs': [],
        'limitations': ['Private forced probe modes; installed SciPy support. '
                        'No performance measurements or production dispatch claim.'],
    }
    start = time.monotonic()
    try:
        for mode in ('release', 'dense', 'active'):
            candidate = release if mode == 'release' else probe
            probe._dense_factor = math.inf
            probe._dense_active = mode == 'active'
            progress = {'mode': mode, 'cases_passed': 0, 'zero_cases_passed': 0,
                        'forest_cases_passed': 0, 'targeted_cases_passed': 0}
            report['runs'].append(progress)
            fuzz.run_cases(baseline, candidate, args.seed, 50, progress)
            fuzz.run_zero_component_cases(baseline, candidate, args.seed,
                                          50, progress)
            fuzz.run_forest_cases(baseline, candidate, args.seed, 25, progress)
            for name, graph, limit in targeted_cases():
                progress['current_case'] = {'family': name, 'limit': repr(limit)}
                before = [array.copy() for array in
                          (graph.data, graph.indices, graph.indptr)]
                kwargs = dict(directed=False, limit=limit)
                expected = baseline.dijkstra(graph, **kwargs)
                actual = candidate.dijkstra(graph, **kwargs)
                np.testing.assert_array_equal(actual, expected)
                for array, original in zip(
                        (graph.data, graph.indices, graph.indptr), before):
                    np.testing.assert_array_equal(array, original)
                    assert not array.flags.writeable
                progress['cases_passed'] += 1
                progress['targeted_cases_passed'] += 1
            progress.pop('current_case', None)
        report['status'] = 'passed'
    except Exception:
        report['status'] = 'failed'
        report['failure'] = traceback.format_exc()
    report['elapsed_seconds'] = time.monotonic() - start
    report['cases_passed'] = sum(run['cases_passed'] for run in report['runs'])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in
                      ('status', 'cases_passed', 'runs', 'elapsed_seconds')},
                     indent=2))
    if report['status'] == 'failed':
        print(report['failure'], file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
