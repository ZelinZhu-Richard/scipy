#!/usr/bin/env python3
"""Record source-instrumented phases for the two original regression controls.

This diagnostic is limited to these non-early-return routes. Forest_route
contains recognition only for the rejected cycle, but would include forest
searches for an accepted forest. It is not a final speedup measurement.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import time

import full_bench
from ablate import PHASES


CASES = (
    "DijkstraForests.time_multiple_sources(kind='cycle')",
    "DijkstraComponentPolicy.time_all_pairs(kind='positive', limit=0.5)",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--pilot', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--repeats', type=int, default=20)
    args = parser.parse_args()
    if args.output.exists() or args.repeats < 1:
        parser.error('require fresh output and positive repeat count')
    import scipy
    import scipy.sparse.csgraph._shortest_path as extension
    if not Path(scipy.__file__).resolve().is_relative_to(args.site.resolve()):
        raise ValueError('Incorrect complete installation imported')
    manifest = json.loads(args.manifest.read_text())
    if full_bench.digest(extension.__file__) != manifest['extension_sha256']:
        raise ValueError('Profile binary differs from its manifest')
    pilot = json.loads(args.pilot.read_text())
    if not pilot['run_complete']:
        raise ValueError('Reference pilot is incomplete')
    reference = {row['case']: row['setup']['baseline']
                 for row in pilot['blocks'][0]['cases']}
    module, benchmark_hash = full_bench.benchmark_module(full_bench.HISTORICAL)
    record = {
        'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'diagnostic phase wall times on two non-early-return routes; not final performance evidence',
        'phase_names': PHASES, 'repeats': args.repeats,
        'manifest_sha256': full_bench.digest(args.manifest),
        'extension_sha256': full_bench.digest(extension.__file__),
        'benchmark_sha256': benchmark_hash,
        'collector_sha256': full_bench.digest(__file__),
        'pilot_sha256': full_bench.digest(args.pilot), 'cases': [],
    }
    for cls, name, parameters, label in full_bench.enumerate_cases(module):
        if label not in CASES:
            continue
        instance = cls()
        instance.setup(*parameters)
        method = getattr(instance, name)
        if full_bench.input_record(instance) != reference[label]['inputs']:
            raise ValueError(f'Input differs from original pilot: {label}')
        if full_bench.capture_result(module, method, parameters) != reference[label]['output']:
            raise ValueError(f'Output differs from original baseline: {label}')
        method(*parameters)
        method(*parameters)
        extension._polaris_profile.clear()
        outer = []
        for _ in range(args.repeats):
            started = time.perf_counter_ns()
            method(*parameters)
            outer.append(time.perf_counter_ns() - started)
        phases = list(extension._polaris_profile)
        if len(phases) != args.repeats or any(len(row) != len(PHASES) for row in phases):
            raise ValueError('Profile coverage differs from the expected route')
        if any(value < 0 for row in phases for value in row):
            raise ValueError('Nonmonotone phase clock')
        record['cases'].append({
            'case': label, 'phase_nanoseconds': phases, 'outer_nanoseconds': outer,
            'median_phase_nanoseconds': {name: statistics.median(row[i] for row in phases)
                                         for i, name in enumerate(PHASES)},
            'median_outer_nanoseconds': statistics.median(outer),
            'outside_phase_nanoseconds': [total - sum(row) for total, row in zip(outer, phases)],
            'correctness': 'exact input and baseline-distance/shape/dtype hashes from original pilot',
        })
    if len(record['cases']) != len(CASES):
        raise ValueError('Missing original profile cases')
    record['status'] = 'passed'
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
