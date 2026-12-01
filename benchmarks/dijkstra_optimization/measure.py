#!/usr/bin/env python3
"""Compare pinned and modified shortest-path extensions on identical inputs.

This driver also works when a full SciPy source build is unavailable. Both
extension modules must be compiled by build.py with identical build settings.
The regular ASV benchmarks remain the upstream performance regression suite.
"""

import argparse
import gc
import hashlib
import importlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone

import numpy as np
import scipy


REPO = Path(__file__).resolve().parents[2]
PRIMARY = ('Dijkstra', 'DijkstraDensity')
SPARSE = ('DijkstraSparse', 'DijkstraLimited', 'DijkstraDuplicateSources',
          'DijkstraRepeatedSources', 'DijkstraUnitFrontier',
          'DijkstraZeroWeightConnectivity', 'DijkstraWideKeys',
          'DijkstraForests', 'DijkstraComponentPolicy',
          'DijkstraIndexNormalization')


def command_output(command):
    try:
        result = subprocess.run(command, check=True, capture_output=True,
                                text=True, timeout=10)
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cpu_model():
    path = Path('/proc/cpuinfo')
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith('model name'):
                return line.partition(':')[2].strip()
    return platform.processor()


def json_parameter(value):
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def verify_build(build_dir, modules):
    """Reject stale or incomparable binaries before collecting any timings."""
    build_info = build_dir / 'build.json'
    if not build_info.exists():
        raise ValueError('Missing build.json; run build.py --only both first')
    provenance = json.loads(build_info.read_text())
    for variant, module in modules.items():
        information = provenance.get(variant, {})
        required = ('source_sha256', 'input_sha256', 'binary_sha256',
                    'configuration')
        if any(key not in information for key in required):
            raise ValueError(f'Incomplete {variant} build provenance; '
                             'run the current build.py --only both')
        if information['binary_sha256'] != sha256(module.__file__):
            raise ValueError(f'{variant} binary does not match build.json')
        if variant == 'candidate':
            directory = REPO / 'scipy/sparse/csgraph'
            for name, expected in information['input_sha256'].items():
                if not (directory / name).exists():
                    raise ValueError(f'Built candidate input was removed: {name}')
                if sha256(directory / name) != expected:
                    raise ValueError(f'Candidate input changed since build: {name}; '
                                     'rebuild candidate before measurement')
    if (provenance['baseline']['configuration'] !=
            provenance['candidate']['configuration']):
        raise ValueError('Baseline and candidate have different build settings; '
                         'rebuild both with the same environment')
    return provenance


def metadata(build_dir, modules, args):
    provenance = verify_build(build_dir, modules)
    cython = command_output([sys.executable, '-c',
                             'import Cython; print(Cython.__version__)'])
    compiler = command_output(['g++', '--version'])
    return {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'platform': platform.platform(),
        'machine': platform.machine(),
        'cpu_model': cpu_model(),
        'logical_cpu_count': os.cpu_count(),
        'affinity': (sorted(os.sched_getaffinity(0))
                     if hasattr(os, 'sched_getaffinity') else None),
        'python': sys.version,
        'numpy': np.__version__,
        'scipy_support': scipy.__version__,
        'cython': cython,
        'g++': compiler.splitlines()[0] if compiler else None,
        'repository_head': command_output(['git', '-C', str(REPO),
                                            'rev-parse', 'HEAD']),
        'implementation_sha256': sha256(
            REPO / 'scipy/sparse/csgraph/_shortest_path.pyx'),
        'benchmark_sha256': sha256(
            REPO / 'benchmarks/benchmarks/sparse_csgraph_dijkstra.py'),
        'driver_sha256': sha256(__file__),
        'build_metadata': provenance,
        'extensions': {
            name: {'path': module.__file__, 'sha256': sha256(module.__file__)}
            for name, module in modules.items()
        },
        'settings': {
            'suite': args.suite,
            'case_regex': args.case_regex,
            'repeats': args.repeats,
            'target_sample_seconds': args.sample_time,
            'warmups': args.warmups,
            'timer': 'time.perf_counter_ns',
            'gc_disabled_during_timing': True,
            'alternating_order': True,
            'scipy_xslow': os.environ.get('SCIPY_XSLOW'),
            'thread_environment': {
                key: os.environ.get(key) for key in
                ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')
            },
        },
    }


def load_benchmarks():
    # DijkstraDensity's n=1000 cases are part of the primary suite. The regular
    # ASV suite makes them opt-in; this experiment always includes all of them.
    os.environ['SCIPY_XSLOW'] = '1'
    sys.path.insert(0, str(REPO / 'benchmarks'))
    return importlib.import_module('benchmarks.sparse_csgraph_dijkstra')


def cases(benchmarks, suite, pattern):
    classes = PRIMARY if suite == 'primary' else SPARSE
    if suite == 'all':
        classes = PRIMARY + SPARSE
    for name in classes:
        cls = getattr(benchmarks, name)
        for params in itertools.product(*cls.params):
            for method in sorted(m for m in dir(cls) if m.startswith('time_')):
                values = ', '.join(f'{key}={value!r}' for key, value in
                                   zip(cls.param_names, params))
                case_name = f'{name}.{method}({values})'
                if pattern is None or pattern.search(case_name):
                    yield cls, method, params, case_name


def bind(benchmarks, implementation):
    benchmarks.dijkstra = implementation.dijkstra
    benchmarks.shortest_path = implementation.shortest_path


def evaluate(benchmarks, implementation, method, params):
    """Capture the ASV call's result without modifying the benchmark methods."""
    results = []

    def capture(function):
        def wrapped(*args, **kwargs):
            result = function(*args, **kwargs)
            results.append(result)
            return result
        return wrapped

    benchmarks.dijkstra = capture(implementation.dijkstra)
    benchmarks.shortest_path = capture(implementation.shortest_path)
    try:
        method(*params)
    finally:
        bind(benchmarks, implementation)
    if len(results) != 1:
        raise RuntimeError('Expected one shortest-path call per ASV method')
    return results[0]


def check_result(reference, candidate):
    reference = reference if isinstance(reference, tuple) else (reference,)
    candidate = candidate if isinstance(candidate, tuple) else (candidate,)
    if len(reference) != len(candidate):
        raise AssertionError('Different numbers of return values')
    for old, new in zip(reference, candidate):
        if old.shape != new.shape or old.dtype != new.dtype:
            raise AssertionError('Return shape or dtype changed')
    # Different shortest-path trees are valid when distances tie. Dedicated
    # tests validate those trees; benchmarks compare the computed distances.
    np.testing.assert_allclose(candidate[0], reference[0], rtol=1e-13, atol=0,
                               equal_nan=False)


def batch(method, params, number):
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        start = time.perf_counter_ns()
        for _ in range(number):
            method(*params)
        return (time.perf_counter_ns() - start) * 1e-9
    finally:
        if was_enabled:
            gc.enable()


def calibrate(method, params, target):
    number = 1
    while True:
        elapsed = batch(method, params, number)
        if elapsed >= target:
            return number
        factor = max(2, min(20, math.ceil(target / max(elapsed, 1e-9))))
        number *= factor


def measure_case(benchmarks, modules, cls, method_name, params, name, args,
                 first_implementation):
    instance = cls()
    instance.setup(*params)
    method = getattr(instance, method_name)
    reference = evaluate(benchmarks, modules['baseline'], method, params)
    candidate = evaluate(benchmarks, modules['candidate'], method, params)
    check_result(reference, candidate)
    del reference, candidate

    counts = {}
    for implementation, module in modules.items():
        bind(benchmarks, module)
        for _ in range(args.warmups):
            method(*params)
        counts[implementation] = calibrate(method, params, args.sample_time)

    samples = {key: [] for key in modules}
    elapsed_samples = {key: [] for key in modules}
    orders = []
    for repeat in range(args.repeats):
        order = ['baseline', 'candidate']
        if (repeat + first_implementation) % 2:
            order.reverse()
        orders.append(order)
        for implementation in order:
            bind(benchmarks, modules[implementation])
            elapsed = batch(method, params, counts[implementation])
            elapsed_samples[implementation].append(elapsed)
            samples[implementation].append(elapsed / counts[implementation])

    medians = {key: statistics.median(values)
               for key, values in samples.items()}
    return {
        'case': name,
        'suite': 'primary' if cls.__name__ in PRIMARY else 'sparse',
        'parameters': {key: json_parameter(value)
                       for key, value in zip(cls.param_names, params)},
        'correctness': 'distance_allclose_rtol_1e-13_atol_0_shapes_dtypes_equal',
        'batch_counts': counts,
        'sample_order': orders,
        'sample_elapsed_seconds': elapsed_samples,
        'samples_seconds_per_call': samples,
        'median_seconds_per_call': medians,
        'speedup': medians['baseline'] / medians['candidate'],
    }


def summarize(results):
    summary = {}
    for suite in ('primary', 'sparse', 'all'):
        selected = [row['speedup'] for row in results
                    if suite == 'all' or row['suite'] == suite]
        if selected:
            summary[suite] = {
                'case_count': len(selected),
                'geometric_mean_speedup': math.exp(
                    sum(math.log(value) for value in selected) / len(selected)),
                'minimum_speedup': min(selected),
                'maximum_speedup': max(selected),
                'cases_at_least_10x': sum(value >= 10 for value in selected),
                'cases_at_least_100x': sum(value >= 100 for value in selected),
            }
    return summary


def save(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--suite', choices=('primary', 'sparse', 'all'),
                        default='all')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--case-regex', help='Optional subset, recorded in JSON')
    parser.add_argument('--cpu', type=int, help='Pin to one available CPU')
    parser.add_argument('--repeats', type=int, default=7)
    parser.add_argument('--sample-time', type=float, default=0.05)
    parser.add_argument('--warmups', type=int, default=1)
    parser.add_argument('--list', action='store_true', help='List cases and exit')
    args = parser.parse_args()
    if (args.repeats < 7 or not math.isfinite(args.sample_time)
            or args.sample_time < 0.05 or args.warmups < 1):
        parser.error('Require >=7 repeats, >=0.05 second samples, >=1 warmup')
    if args.output is None and not args.list:
        parser.error('--output is required unless --list is supplied')
    if args.cpu is not None:
        if not hasattr(os, 'sched_setaffinity'):
            parser.error('CPU affinity is unsupported on this platform')
        os.sched_setaffinity(0, {args.cpu})
    pattern = re.compile(args.case_regex) if args.case_regex else None
    benchmarks = load_benchmarks()
    selected = list(cases(benchmarks, args.suite, pattern))
    if args.list:
        for _, _, _, name in selected:
            print(name)
        print(f'{len(selected)} cases')
        return
    if not selected:
        parser.error('No benchmark cases selected')

    build_dir = args.build_dir.resolve()
    sys.path.insert(0, str(build_dir))
    modules = {name: importlib.import_module(f'dijkstra_{name}')
               for name in ('baseline', 'candidate')}
    report = {'metadata': metadata(build_dir, modules, args),
              'planned_case_count': len(selected), 'run_complete': False,
              'results': []}
    save(args.output, report)
    for index, (cls, method, params, name) in enumerate(selected):
        result = measure_case(benchmarks, modules, cls, method, params, name,
                              args, index % 2)
        report['results'].append(result)
        report['summary'] = summarize(report['results'])
        save(args.output, report)
        old = result['median_seconds_per_call']['baseline']
        new = result['median_seconds_per_call']['candidate']
        print(f'[{index + 1}/{len(selected)}] {name}: '
              f'{old:.6g}s -> {new:.6g}s ({result["speedup"]:.3f}x)', flush=True)
    report['run_complete'] = True
    report['completed_at_utc'] = datetime.now(timezone.utc).isoformat()
    save(args.output, report)
    print(json.dumps(report['summary'], indent=2))


if __name__ == '__main__':
    main()
