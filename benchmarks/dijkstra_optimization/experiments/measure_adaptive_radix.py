#!/usr/bin/env python3
"""Compare capped and work-budget radix variants on the same public-API cases."""

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from datetime import datetime, timezone

from radix_adversarial import digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-build-dir', type=Path, required=True)
    parser.add_argument('--capped-build-dir', type=Path, required=True)
    parser.add_argument('--adaptive-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--count', type=int, default=100_000)
    parser.add_argument('--samples', type=int, default=3)
    parser.add_argument('--cpu', type=int, default=2)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    worker = directory/'radix_adversarial.py'
    variants = [
        ('baseline', args.baseline_build_dir.resolve(), 'dijkstra_baseline'),
        ('capped', args.capped_build_dir.resolve(), 'dijkstra_capped'),
        ('adaptive8', args.adaptive_build_dir.resolve()/'8', 'dijkstra_adaptive8'),
        ('adaptive16', args.adaptive_build_dir.resolve()/'16', 'dijkstra_adaptive16'),
    ]
    builds = {name: json.loads((path/'build.json').read_text())
              for name, path, _ in variants}
    baseline = builds['baseline']['baseline']
    for name in ('capped', 'adaptive8', 'adaptive16'):
        assert builds[name]['configuration'] == baseline['configuration']
    environment = os.environ.copy()
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        environment[key] = '1'
    records = []
    cases = [('adversarial', 1), ('adversarial', 16), ('random', 16)]
    for case, sources in cases:
        for sample in range(args.samples):
            group = []
            order = variants[sample % len(variants):] + variants[:sample % len(variants)]
            for name, path, module in order:
                spec = {'case': case, 'sources': sources, 'variant': name,
                        'build_dir': str(path), 'module': module,
                        'cpu': args.cpu, 'count': args.count}
                completed = subprocess.run(
                    [sys.executable, str(worker), '--worker', json.dumps(spec)],
                    env=environment, capture_output=True, text=True,
                    check=True, timeout=180)
                record = json.loads(completed.stdout)
                expected_hash = (baseline['binary_sha256'] if name == 'baseline'
                                 else builds[name]['binary_sha256'])
                assert record['binary_sha256'] == expected_hash
                record['sample'] = sample
                records.append(record)
                group.append(record)
            for field in ('graph_sha256', 'result_sha256'):
                assert len({r[field] for r in group}) == 1, (case, sources, field)
    summary = []
    for case, sources in cases:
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
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'driver_sha256': digest(__file__), 'worker_sha256': digest(worker),
        'build_metadata': builds,
        'settings': {'count': args.count, 'samples': args.samples, 'cpu': args.cpu},
        'summary': summary, 'samples': records,
        'limitations': [
            'Fresh-process single-call timings are diagnostic, not calibrated ASV measurements.',
            'RSS includes Python, libraries, input/output arrays, and allocator retention.',
            'All compared builds have matching recorded configuration and checked binary hashes.',
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
