"""Short diagnostic profiles of fixed primary cases, not ASV measurements."""

import argparse
import cProfile
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import pstats
import statistics
import sys
import time

import numpy as np
import scipy
from scipy.sparse.csgraph._validation import validate_graph
from scipy.sparse._sputils import safely_cast_index_arrays
from scipy.sparse._sparsetools import csr_tocsc


REPO = Path(__file__).resolve().parents[3]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def loop(function, count):
    for _ in range(count):
        function()


def short_timings(function, count):
    function()
    samples = []
    for _ in range(3):
        start = time.perf_counter_ns()
        loop(function, count)
        samples.append((time.perf_counter_ns() - start) * 1e-9 / count)
    return {'count_per_sample': count, 'samples_seconds': samples,
            'median_seconds': statistics.median(samples)}


def profile(function, count):
    function()
    profiler = cProfile.Profile()
    profiler.runcall(loop, function, count)
    stats = pstats.Stats(profiler)
    functions = []
    for (filename, line, name), (primitive, calls, own, cumulative, _) in stats.stats.items():
        functions.append({'file': filename, 'line': line, 'function': name,
                          'primitive_calls': primitive, 'calls': calls,
                          'own_seconds': own, 'cumulative_seconds': cumulative})
    functions.sort(key=lambda row: row['cumulative_seconds'], reverse=True)
    return {'profiled_calls': count, 'total_profiled_seconds': stats.total_tt,
            'functions': functions}


def normalize_indices(indices, n):
    indices = np.array(indices, order='C', dtype=np.int32, copy=True)
    indices = np.atleast_1d(indices).reshape(-1)
    indices[indices < 0] += n
    if np.any(indices < 0) or np.any(indices >= n):
        raise ValueError('indices out of range 0...N')
    return indices


def transpose(graph, indices, indptr):
    n = graph.shape[0]
    out_ptr = np.empty(n + 1, dtype=np.int32)
    out_idx = np.empty(graph.nnz, dtype=np.int32)
    out_data = np.empty(graph.nnz, dtype=np.float64)
    csr_tocsc(n, n, indptr, indices, graph.data, out_ptr, out_idx, out_data)
    return out_ptr, out_idx, out_data


def min_only_outputs(n):
    return (np.full(n, np.inf), np.empty(0, dtype=np.int32),
            np.empty(0, dtype=np.int32))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=4)
    parser.add_argument('--count', type=int, default=20)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    build_dir = args.build_dir.resolve()
    sys.path.insert(0, str(build_dir))
    sys.path.insert(0, str(REPO / 'benchmarks'))
    benchmarks = importlib.import_module('benchmarks.sparse_csgraph_dijkstra')
    modules = {name: importlib.import_module(f'dijkstra_{name}')
               for name in ('baseline', 'candidate')}
    build = json.loads((build_dir / 'build.json').read_text())
    assert build['baseline']['configuration'] == build['candidate']['configuration']
    for variant, module in modules.items():
        assert digest(module.__file__) == build[variant]['binary_sha256']
    specifications = [
        ('Dijkstra', (30, True, 'star')),
        ('Dijkstra', (900, True, 'random')),
        ('DijkstraDensity', (10, 0.1)),
    ]
    report = {
        'scope': 'Short diagnostic only; cProfile overhead is not benchmark latency',
        'python': sys.version, 'numpy': np.__version__, 'scipy_support': scipy.__version__,
        'platform': platform.platform(), 'cpu_affinity': sorted(os.sched_getaffinity(0)),
        'driver_sha256': digest(__file__), 'build_metadata': build,
        'count': args.count,
        'limitations': [
            'Three short timing samples have no minimum-duration calibration.',
            'cProfile adds instrumentation overhead and misses native function detail.',
            'Cumulative profile times overlap between parent and child functions.',
            'Standalone component timings do not sum to a public-call latency.',
            'Prevalidated-input timings change the input representation and are diagnostic only.',
            'No bound on attainable speedup is inferred.',
        ],
        'cases': [],
    }
    for class_name, params in specifications:
        benchmark = getattr(benchmarks, class_name)()
        benchmark.setup(*params)
        graph = benchmark.data if class_name == 'Dijkstra' else benchmark.graph
        source_indices = benchmark.indices if class_name == 'Dijkstra' else None
        valid = validate_graph(graph, False, dtype=np.float64, dense_output=False)
        idx, ptr = safely_cast_index_arrays(valid, np.int32, msg='csgraph')
        n = graph.shape[0]
        row = {'class': class_name, 'params': list(params),
               'input_format': graph.format, 'input_dtype': str(graph.dtype),
               'vertices': n, 'stored_arcs': graph.nnz,
               'validated_dtype': str(valid.dtype), 'variants': {}}
        for variant, module in modules.items():
            if class_name == 'Dijkstra':
                call = lambda: module.dijkstra(graph, directed=False,
                                                indices=source_indices, min_only=True)
                prepared = lambda: module.dijkstra(valid, directed=False,
                                                    indices=source_indices, min_only=True)
            else:
                call = lambda: module.shortest_path(graph, method='D', directed=False)
                prepared = lambda: module.shortest_path(valid, method='D', directed=False)
            original_result = call()
            np.testing.assert_array_equal(original_result, prepared())
            row['variants'][variant] = {
                'ordinary_short_timings': short_timings(call, args.count),
                'prevalidated_input_short_timings': short_timings(prepared, args.count),
                'profile': profile(call, args.count),
            }
            if class_name == 'DijkstraDensity':
                # Same source input and public algorithm. This bypasses only
                # shortest_path's dispatch/prevalidation for diagnosis.
                direct = lambda: module.dijkstra(graph, directed=False)
                np.testing.assert_array_equal(original_result, direct())
                row['variants'][variant]['direct_dijkstra_short_timings'] = short_timings(
                    direct, args.count)
        components = {
            'validate_original': lambda: validate_graph(
                graph, False, dtype=np.float64, dense_output=False),
            'validate_already_float_csr': lambda: validate_graph(
                valid, False, dtype=np.float64, dense_output=False),
            'negative_weight_check': lambda: np.any(valid.data < 0),
            'safe_index_cast': lambda: safely_cast_index_arrays(valid, np.int32, msg='csgraph'),
            'direct_transpose': lambda: transpose(valid, idx, ptr),
        }
        if source_indices is not None:
            components['normalize_sources'] = lambda: normalize_indices(source_indices, n)
            components['allocate_min_only_outputs'] = lambda: min_only_outputs(n)
        row['components'] = {name: short_timings(function, args.count)
                             for name, function in components.items()}
        report['cases'].append(row)
        print(class_name, params,
              {key: round(value['ordinary_short_timings']['median_seconds'] * 1e6, 3)
               for key, value in row['variants'].items()}, flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
