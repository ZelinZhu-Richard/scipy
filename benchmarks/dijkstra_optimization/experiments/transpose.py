"""Measure transpose preparation, independently of shortest-path kernels."""

import argparse
import gc
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time

import numpy as np
import scipy
from scipy.sparse import csr_array
from scipy.sparse._sparsetools import csr_tocsc
from scipy.sparse._sputils import safely_cast_index_arrays


def old_prepare(graph, indices, indptr):
    transpose = graph.T.tocsr()
    output_indices, output_indptr = safely_cast_index_arrays(
        transpose, np.int32, msg='csgraph')
    return output_indptr, output_indices, transpose.data


def direct_prepare(graph, indices, indptr):
    n = graph.shape[0]
    output_indptr = np.empty(n + 1, dtype=np.int32)
    output_indices = np.empty(graph.nnz, dtype=np.int32)
    output_data = np.empty(graph.nnz, dtype=np.float64)
    csr_tocsc(n, n, indptr, indices, graph.data,
              output_indptr, output_indices, output_data)
    return output_indptr, output_indices, output_data


def make_graph(n, dtype):
    rng = np.random.default_rng(1234)
    degree = 4
    indices = rng.integers(n, size=n * degree, dtype=dtype)
    indptr = np.arange(n + 1, dtype=dtype) * degree
    data = rng.uniform(0.25, 1, size=n * degree)
    data[::11] = 0
    # Direct CSR preserves the deliberately unsorted and duplicate entries.
    return csr_array((data, indices, indptr), shape=(n, n))


def semantic_checks():
    checks = 0
    for n in (0, 1, 7):
        for dtype in (np.int32, np.int64):
            for layout in ('contiguous', 'strided', 'readonly'):
                graph = make_graph(n, dtype)
                if graph.data.size:
                    graph.data[:3] = [0, np.inf, np.nan]
                if layout == 'strided':
                    for attr in ('data', 'indices', 'indptr'):
                        original = getattr(graph, attr)
                        storage = np.empty(original.size * 2, dtype=original.dtype)
                        view = storage[::2]
                        view[:] = original
                        setattr(graph, attr, view)
                if layout == 'readonly':
                    for attr in ('data', 'indices', 'indptr'):
                        getattr(graph, attr).flags.writeable = False
                before = [getattr(graph, attr).tobytes()
                          for attr in ('data', 'indices', 'indptr')]
                indices, indptr = safely_cast_index_arrays(graph, np.int32)
                old = old_prepare(graph, indices, indptr)
                new = direct_prepare(graph, indices, indptr)
                for reference, candidate in zip(old, new):
                    assert reference.dtype == candidate.dtype
                    assert reference.shape == candidate.shape
                    assert reference.tobytes() == candidate.tobytes()
                after = [getattr(graph, attr).tobytes()
                         for attr in ('data', 'indices', 'indptr')]
                assert before == after
                checks += 1
    return checks


def batch(function, count):
    enabled = gc.isenabled()
    gc.disable()
    try:
        start = time.perf_counter_ns()
        for _ in range(count):
            function()
        return (time.perf_counter_ns() - start) * 1e-9
    finally:
        if enabled:
            gc.enable()


def measure(functions, repeats, target):
    counts = {}
    for name, function in functions.items():
        function()
        count = 1
        while batch(function, count) < target:
            count *= 2
        counts[name] = count
    samples = {name: [] for name in functions}
    elapsed = {name: [] for name in functions}
    names = list(functions)
    for repeat in range(repeats):
        order = names if repeat % 2 == 0 else names[::-1]
        for name in order:
            duration = batch(functions[name], counts[name])
            elapsed[name].append(duration)
            samples[name].append(duration / counts[name])
    return {'counts': counts, 'sample_elapsed_seconds': elapsed,
            'samples_seconds': samples,
            'medians_seconds': {name: statistics.median(values)
                                for name, values in samples.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--repeats', type=int, default=7)
    parser.add_argument('--sample-time', type=float, default=0.05)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    sys.path.insert(0, str(args.build_dir.resolve()))
    implementation = importlib.import_module('dijkstra_candidate')
    checks = semantic_checks()
    report = {
        'scope': 'transpose preparation microbenchmark; full-call speedups are estimates',
        'python': sys.version, 'numpy': np.__version__, 'scipy': scipy.__version__,
        'platform': platform.platform(), 'cpu_affinity': sorted(os.sched_getaffinity(0)),
        'extension_path': implementation.__file__,
        'extension_sha256': hashlib.sha256(Path(implementation.__file__).read_bytes()).hexdigest(),
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'build_metadata': json.loads((args.build_dir / 'build.json').read_text()),
        'semantic_cases_passed': checks,
        'note': 'Original int32 casting is excluded from both preparation timings '
                'because dijkstra already performs it before transposition. '
                'All allocation and output deallocation are included. '
                'No production implementation was modified.',
        'results': [],
    }
    for n in (10, 100, 1000, 100_000):
        for dtype in (np.int32, np.int64):
            graph = make_graph(n, dtype)
            indices, indptr = safely_cast_index_arrays(graph, np.int32)
            old = old_prepare(graph, indices, indptr)
            direct = direct_prepare(graph, indices, indptr)
            for reference, candidate in zip(old, direct):
                assert reference.tobytes() == candidate.tobytes()
            functions = {
                'old_prepare': lambda: old_prepare(graph, indices, indptr),
                'direct_prepare': lambda: direct_prepare(graph, indices, indptr),
                'full_call': lambda: implementation.dijkstra(
                    graph, directed=False, indices=0),
                'bounded_call': lambda: implementation.dijkstra(
                    graph, directed=False, indices=0, limit=0),
            }
            row = {'n': n, 'stored_arcs': graph.nnz,
                   'indices_dtype': str(graph.indices.dtype),
                   **measure(functions, args.repeats, args.sample_time)}
            med = row['medians_seconds']
            saving = med['old_prepare'] - med['direct_prepare']
            row['preparation_speedup'] = med['old_prepare'] / med['direct_prepare']
            row['estimated_full_call_speedup'] = med['full_call'] / (med['full_call'] - saving)
            row['estimated_bounded_call_speedup'] = med['bounded_call'] / (med['bounded_call'] - saving)
            report['results'].append(row)
            print(n, dtype.__name__, row['preparation_speedup'],
                  row['estimated_full_call_speedup'], row['estimated_bounded_call_speedup'],
                  flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
