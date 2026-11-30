#!/usr/bin/env python3
"""Measure shortest-path process memory in fresh, isolated subprocesses.

Graph construction precedes measurement. On Linux, an optional write of ``5``
to this process's /proc/self/clear_refs resets its RSS high-water mark after
setup. Both original and reset counters are recorded. This is a process RSS
experiment, not an exact count of heap allocations or a timing benchmark.
"""

import argparse
import gc
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import sysconfig
from datetime import datetime, timezone


CASES = {
    'float': ('float', 1),
    'integer': ('integer', 1),
    'broad_exponents': ('broad_exponents', 1),
    'repeated_queries': ('float', 16),
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def peak_rss_bytes():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Linux reports KiB; macOS reports bytes. Other systems must be checked
    # before treating these measurements as comparable.
    return int(value if sys.platform == 'darwin' else value * 1024)


def current_rss_bytes():
    # statm is documented as approximate. Prefer the slower accurate mapping
    # walk here: this experiment does not measure execution time.
    rollup = Path('/proc/self/smaps_rollup')
    if rollup.exists():
        for line in rollup.read_text().splitlines():
            if line.startswith('Rss:'):
                return int(line.split()[1]) * 1024
        raise RuntimeError('No Rss field in smaps_rollup')
    path = Path('/proc/self/statm')
    if not path.exists():
        return None
    resident_pages = int(path.read_text().split()[1])
    return resident_pages * os.sysconf('SC_PAGE_SIZE')


def verify_snapshot(build_dir):
    """Check immutable build inputs and binaries, without requiring current HEAD."""
    info = json.loads((build_dir / 'build.json').read_text())
    if info.get('format_version') != 2:
        raise ValueError('Run the current build.py before this experiment')
    for variant in ('baseline', 'candidate'):
        item = info[variant]
        module = 'dijkstra_' + variant
        binary = build_dir / (module + sysconfig.get_config_var('EXT_SUFFIX'))
        if sha256(binary) != item['binary_sha256']:
            raise ValueError(f'{variant} binary does not match build.json')
        for filename, expected in item['input_sha256'].items():
            name = module + '.pyx' if filename.endswith('.pyx') else filename
            source = build_dir / (variant + '_source') / name
            if sha256(source) != expected:
                raise ValueError(f'{variant} input snapshot changed: {filename}')
    if info['baseline']['configuration'] != info['candidate']['configuration']:
        raise ValueError('Baseline and candidate build settings differ')
    return info


def make_graph(kind, n, degree, seed):
    import numpy as np
    from scipy.sparse import csr_array

    if n < 1 or degree < 0 or n * degree >= np.iinfo(np.int32).max:
        raise ValueError('Require n > 0, degree >= 0, and n * degree < 2**31-1')
    rng = np.random.default_rng(seed)
    count = n * degree
    indices = rng.integers(0, n, size=count, dtype=np.int32)
    indptr = np.arange(n + 1, dtype=np.int32) * degree
    if kind == 'integer':
        weights = rng.integers(0, 100, size=count).astype(np.float64)
    elif kind == 'broad_exponents':
        weights = np.exp2(rng.integers(-1074, 1024, size=count).astype(float))
    else:
        weights = rng.random(count)
    # Direct CSR construction deliberately preserves duplicate edges, just as
    # dijkstra's public sparse input permits. Every vertex has degree entries.
    return csr_array((weights, indices, indptr), shape=(n, n))


def run_worker(spec):
    if spec['cpu'] is not None:
        if not hasattr(os, 'sched_setaffinity'):
            raise ValueError('CPU pinning is unavailable on this platform')
        os.sched_setaffinity(0, {spec['cpu']})
    build_dir = Path(spec['build_dir'])
    sys.path.insert(0, str(build_dir))
    module = importlib.import_module('dijkstra_' + spec['variant'])
    import numpy as np

    kind, count = CASES[spec['case']]
    graph = make_graph(kind, spec['n'], spec['degree'], spec['seed'])
    graph_digest = hashlib.sha256()
    for array in (graph.data, graph.indices, graph.indptr):
        graph_digest.update(memoryview(array).cast('B'))
    gc.collect()
    peak_before_reset = peak_rss_bytes()
    reset_error = None
    reset_succeeded = False
    if spec['reset_peak'] and sys.platform.startswith('linux'):
        try:
            # Linux's documented value 5 resets only this process's peak RSS.
            Path('/proc/self/clear_refs').write_text('5\n')
            reset_succeeded = True
        except OSError as error:
            reset_error = str(error)
    rss_at_start = current_rss_bytes()
    reported_peak_at_start = peak_rss_bytes()
    peak_at_start = max(reported_peak_at_start, rss_at_start or 0)
    snapshots = []
    result = None
    for iteration in range(count):
        # Release the preceding output before allocating the next one. This
        # models repeated independent requests, not retaining sixteen outputs.
        result = None
        source = (iteration * 7919) % spec['n']
        result = module.dijkstra(graph, directed=True, indices=source)
        rss_after_call = current_rss_bytes()
        snapshots.append({
            'query': iteration + 1,
            'source': source,
            'peak_rss_bytes': peak_rss_bytes(),
            'current_rss_bytes': rss_after_call,
        })
    reported_peak_during_calls = max(item['peak_rss_bytes'] for item in snapshots)
    peak_during_calls = max(reported_peak_during_calls,
                            *(item['current_rss_bytes'] or 0 for item in snapshots))
    # Capture memory before checksumming or inspecting the result.
    last_rss = snapshots[-1]['current_rss_bytes']
    result_hash = hashlib.sha256(memoryview(result).cast('B')).hexdigest()
    return {
        'case': spec['case'],
        'variant': spec['variant'],
        'n': spec['n'],
        'stored_edges': int(graph.nnz),
        'query_count': count,
        'graph_storage_bytes': sum(array.nbytes for array in
                                   (graph.data, graph.indices, graph.indptr)),
        'graph_sha256': graph_digest.hexdigest(),
        'result_sha256': result_hash,
        'result_bytes': result.nbytes,
        'finite_result_count': int(np.count_nonzero(np.isfinite(result))),
        'affinity': (sorted(os.sched_getaffinity(0))
                     if hasattr(os, 'sched_getaffinity') else None),
        'peak_reset_succeeded': reset_succeeded,
        'peak_reset_error': reset_error,
        'setup_historical_peak_rss_bytes': peak_before_reset,
        'setup_current_rss_bytes': rss_at_start,
        'current_rss_method': ('smaps_rollup' if Path('/proc/self/smaps_rollup').exists()
                               else 'statm' if rss_at_start is not None else None),
        'call_start_reported_peak_rss_bytes': reported_peak_at_start,
        'call_start_peak_rss_bytes': peak_at_start,
        'call_reported_peak_rss_bytes': reported_peak_during_calls,
        'call_peak_rss_bytes': peak_during_calls,
        'new_peak_above_call_start_bytes': max(0, peak_during_calls - peak_at_start),
        'peak_above_setup_current_bytes': (
            max(0, peak_during_calls - rss_at_start)
            if rss_at_start is not None else None),
        'rss_with_final_output_bytes': last_rss,
        'queries': snapshots,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--n', type=int, default=100_000)
    parser.add_argument('--degree', type=int, default=8)
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--seed', type=int, default=48291)
    parser.add_argument('--cpu', type=int)
    parser.add_argument('--case', choices=tuple(CASES), action='append')
    parser.add_argument('--no-reset-peak', action='store_true')
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(run_worker(json.loads(args.worker)), allow_nan=False))
        return
    if args.build_dir is None or args.output is None:
        parser.error('--build-dir and --output are required')
    if args.samples < 1:
        parser.error('--samples must be positive')
    if not (sys.platform.startswith('linux') or sys.platform == 'darwin'):
        parser.error('RSS units are validated only for Linux and macOS')
    build_dir = args.build_dir.resolve()
    provenance = verify_snapshot(build_dir)
    selected = args.case or list(CASES)
    records = []
    environment = os.environ.copy()
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        environment[key] = '1'
    for case in selected:
        for sample in range(args.samples):
            # Alternate order to reduce systematic environmental differences.
            variants = ('baseline', 'candidate') if sample % 2 == 0 else (
                'candidate', 'baseline')
            pair = []
            for variant in variants:
                spec = {
                    'build_dir': str(build_dir), 'variant': variant,
                    'case': case, 'n': args.n, 'degree': args.degree,
                    'seed': args.seed, 'cpu': args.cpu,
                    'reset_peak': not args.no_reset_peak,
                }
                completed = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()),
                     '--worker', json.dumps(spec)], env=environment,
                    check=True, capture_output=True, text=True, timeout=180,
                )
                record = json.loads(completed.stdout)
                record['sample'] = sample
                records.append(record)
                pair.append(record)
            for field in ('graph_sha256', 'result_sha256'):
                if pair[0][field] != pair[1][field]:
                    raise AssertionError(f'{case}: baseline/candidate {field} differs')
        print(f'{case}: {args.samples} independent samples per variant', flush=True)
    summary = []
    fields = ('call_peak_rss_bytes', 'new_peak_above_call_start_bytes',
              'peak_above_setup_current_bytes', 'rss_with_final_output_bytes')
    for case in selected:
        for variant in ('baseline', 'candidate'):
            group = [r for r in records if r['case'] == case and r['variant'] == variant]
            summary.append({
                'case': case, 'variant': variant,
                **{field + '_median': statistics.median(r[field] for r in group)
                   for field in fields if all(r[field] is not None for r in group)},
                'all_peak_resets_succeeded': all(r['peak_reset_succeeded'] for r in group),
            })
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'platform': platform.platform(), 'python': sys.version,
        'driver_sha256': sha256(__file__), 'build_metadata': provenance,
        'settings': {'n': args.n, 'degree': args.degree, 'samples': args.samples,
                     'seed': args.seed, 'cpu': args.cpu, 'cases': selected,
                     'reset_peak_requested': not args.no_reset_peak},
        'interpretation': [
            'Each sample uses a fresh process. Graph generation is outside the call interval.',
            'Total RSS includes Python, shared libraries, the graph, outputs, and allocator arenas.',
            'Observed peak is the maximum of ru_maxrss and the resident snapshots after each call.',
            'New peak above call start is an observed increase, not exact allocation volume.',
            'Current RSS uses smaps_rollup when available; statm is only a fallback.',
            'When peak reset fails or is disabled, setup high-water marks can hide call allocations.',
            'Peak above setup resident memory includes page residency changes and allocator retention.',
            'Repeated queries release each prior output; the final output remains live when RSS is read.',
            'Linux RSS counters are approximate and may disagree by several hundred KiB; '
            'page-accounting granularity and fresh-process variation limit precision.',
            'Build snapshots are verified; the current checkout may have advanced since those builds.',
            'This experiment measures memory only; concurrent workloads invalidate timing inferences.',
        ],
        'summary': summary, 'samples': records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    for row in summary:
        total = row['call_peak_rss_bytes_median'] / 2**20
        increment = row['new_peak_above_call_start_bytes_median'] / 2**20
        print(f"{row['case']:18} {row['variant']:9} total={total:7.2f}MiB "
              f"new_peak={increment:6.2f}MiB")


if __name__ == '__main__':
    main()
