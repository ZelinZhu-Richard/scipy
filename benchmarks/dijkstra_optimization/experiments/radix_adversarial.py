#!/usr/bin/env python3
"""Reproduce retained radix-bucket capacity through the public Dijkstra API."""

import argparse
import gc
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rss():
    for line in Path('/proc/self/smaps_rollup').read_text().splitlines():
        if line.startswith('Rss:'):
            return int(line.split()[1]) * 1024
    raise RuntimeError('Missing resident-memory field')


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024


def make_star(count):
    import numpy as np
    from scipy.sparse import csr_array

    maximum = 0x7fefffffffffffff
    prefixes = sorted({maximum & ~((1 << bit) - 1) for bit in range(62, 0, -1)})
    assert len(prefixes) == 61 and all(0 < key < maximum for key in prefixes)
    bits = np.empty(count + len(prefixes), dtype=np.uint64)
    bits[:count] = maximum
    bits[count:] = prefixes
    data = bits.view(np.float64)
    n = data.size + 1
    columns = np.arange(1, n, dtype=np.int32)
    indptr = np.full(n + 1, data.size, dtype=np.int32)
    indptr[0] = 0
    graph = csr_array((data, columns, indptr), shape=(n, n))
    return graph, {'dominant_equal_keys': count, 'prefix_keys': len(prefixes)}


def worker(spec):
    import numpy as np

    os.sched_setaffinity(0, {spec['cpu']})
    sys.path.insert(0, spec['build_dir'])
    module = importlib.import_module(spec['module'])
    if spec['case'] == 'adversarial':
        graph, details = make_star(spec['count'])
        indices = 0 if spec['sources'] == 1 else np.zeros(spec['sources'], dtype=np.int32)
    else:
        from scipy.sparse import csr_array
        rng = np.random.default_rng(48291)
        n = spec['count']
        columns = rng.integers(n, size=8*n, dtype=np.int32)
        weights = rng.random(8*n)
        indptr = np.arange(n+1, dtype=np.int32)*8
        graph = csr_array((weights, columns, indptr), shape=(n, n))
        indices = np.arange(spec['sources'], dtype=np.int32)
        details = {'degree': 8}
    graph_hash = hashlib.sha256()
    for array in (graph.data, graph.indices, graph.indptr):
        graph_hash.update(memoryview(array).cast('B'))
    gc.collect()
    historical_peak = peak()
    Path('/proc/self/clear_refs').write_text('5\n')
    start_rss = rss()
    start_peak = max(start_rss, peak())
    start = time.perf_counter_ns()
    result = module.dijkstra(graph, directed=True, indices=indices)
    elapsed = (time.perf_counter_ns() - start) * 1e-9
    final_rss = rss()
    reported_peak = peak()
    observed_peak = max(reported_peak, final_rss)
    # Verify only after memory/timing capture, while keeping the output alive.
    if spec['case'] == 'adversarial':
        expected = np.r_[0., graph.data]
        for row in np.atleast_2d(result):
            np.testing.assert_array_equal(row, expected)
    return {
        'case': spec['case'], 'variant': spec['variant'],
        'vertices': graph.shape[0], 'stored_edges': graph.nnz,
        'sources_in_one_call': spec['sources'], 'details': details,
        'graph_sha256': graph_hash.hexdigest(),
        'result_sha256': hashlib.sha256(memoryview(result).cast('B')).hexdigest(),
        'binary_sha256': digest(module.__file__),
        'output_bytes': result.nbytes, 'setup_historical_peak_bytes': historical_peak,
        'setup_current_rss_bytes': start_rss, 'setup_peak_bytes': start_peak,
        'reported_peak_bytes': reported_peak, 'observed_peak_bytes': observed_peak,
        'incremental_peak_bytes': max(0, observed_peak-start_peak),
        'rss_with_output_bytes': final_rss, 'seconds': elapsed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path)
    parser.add_argument('--capped-build-dir', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--count', type=int, default=100_000)
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--include-multisource', action='store_true')
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(json.loads(args.worker))))
        return
    if args.build_dir is None or args.output is None:
        parser.error('--build-dir and --output are required')
    experiments = [('adversarial', 1)]
    if args.include_multisource:
        experiments.extend([('adversarial', 16), ('random', 16)])
    variants = [
        ('baseline', args.build_dir.resolve(), 'dijkstra_baseline'),
        ('candidate', args.build_dir.resolve(), 'dijkstra_candidate'),
    ]
    if args.capped_build_dir is not None:
        variants.append(('capped', args.capped_build_dir.resolve(), 'dijkstra_capped'))
    environment = os.environ.copy()
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        environment[name] = '1'
    records = []
    for case, sources in experiments:
        for sample in range(args.samples):
            group = []
            order = variants[sample % len(variants):] + variants[:sample % len(variants)]
            for name, directory, module in order:
                spec = {'case': case, 'sources': sources, 'variant': name,
                        'build_dir': str(directory), 'module': module,
                        'cpu': args.cpu, 'count': args.count}
                completed = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()),
                     '--worker', json.dumps(spec)], env=environment,
                    capture_output=True, text=True, check=True, timeout=180)
                record = json.loads(completed.stdout)
                record['sample'] = sample
                group.append(record)
                records.append(record)
            for field in ('graph_sha256', 'result_sha256'):
                assert len({r[field] for r in group}) == 1, (case, sources, field)
    summary = []
    for case, sources in experiments:
        for name, _, _ in variants:
            group = [r for r in records if r['case'] == case
                     and r['sources_in_one_call'] == sources and r['variant'] == name]
            row = {'case': case, 'sources': sources, 'variant': name}
            for field in ('observed_peak_bytes', 'incremental_peak_bytes', 'seconds'):
                row[field] = statistics.median(r[field] for r in group)
            summary.append(row)
            print(case, sources, name,
                  f"total={row['observed_peak_bytes']/2**20:.2f}MiB",
                  f"increment={row['incremental_peak_bytes']/2**20:.2f}MiB",
                  f"time={row['seconds']:.4f}s", flush=True)
    build_metadata = {name: json.loads((directory/'build.json').read_text())
                      for name, directory, _ in variants}
    report = {'timestamp_utc': datetime.now(timezone.utc).isoformat(),
              'driver_sha256': digest(__file__), 'build_metadata': build_metadata,
              'settings': {'count': args.count, 'samples': args.samples, 'cpu': args.cpu},
              'summary': summary, 'samples': records,
              'limitations': [
                  'Fresh-process single-call timings are diagnostic, not calibrated ASV results.',
                  'RSS includes Python, libraries, input/output arrays, and allocator retention.',
                  'Linux high-water reset and smaps_rollup are required.',
                  'All compared variants must use equivalent build configurations.',
              ]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
