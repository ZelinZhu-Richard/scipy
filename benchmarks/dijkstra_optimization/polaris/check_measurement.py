#!/usr/bin/env python3
"""Check measurement validation and statistics using explicit diagnostic fixtures."""

import argparse
import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    analysis = load('analyze_pairs')
    runner = load('full_bench')
    raw = json.loads((HERE / 'results/benchmark-transport-smoke117.json').read_text())
    analysis.validate_record(raw)
    checks = [{'case': 'valid prior transport record', 'status': 'accepted'}]
    mutations = {
        'empty blocks': lambda x: x.update(blocks=[]),
        'truncated block count': lambda x: x['arguments'].update(blocks=2),
        'empty cases': lambda x: x['blocks'][0].update(cases=[]),
        'missing sample': lambda x: x['blocks'][0]['cases'][0].update(samples=[]),
        'zero timing': lambda x: x['blocks'][0]['cases'][0]['samples'][0]['candidate'].update(seconds_per_call=0),
        'infinite timing': lambda x: x['blocks'][0]['cases'][0]['samples'][0]['candidate'].update(seconds_per_call=float('inf')),
        'inconsistent elapsed': lambda x: x['blocks'][0]['cases'][0]['samples'][0]['candidate'].update(elapsed_seconds=1e6),
        'duplicate implementation': lambda x: x['blocks'][0]['cases'][0]['samples'][0].update(order=['candidate', 'candidate']),
    }
    for label, mutate in mutations.items():
        damaged = copy.deepcopy(raw)
        mutate(damaged)
        try:
            analysis.validate_record(damaged)
        except ValueError as error:
            checks.append({'case': label, 'status': 'rejected', 'reason': str(error)})
        else:
            raise AssertionError(label)
    with tempfile.TemporaryDirectory(prefix='m1-measurement-check-') as directory:
        for flag, value in [('--blocks', '0'), ('--blocks', '-1'), ('--repeats', '0'),
                            ('--sample-time', '0'), ('--sample-time', 'nan'),
                            ('--sample-time', 'inf'), ('--warmups', '-1')]:
            result = subprocess.run(
                [sys.executable, str(HERE/'full_bench.py'), '--output',
                 str(Path(directory)/'invalid.json'), flag, value],
                capture_output=True, text=True)
            assert result.returncode == 2, result.stderr
            checks.append({'case': f'{flag} {value}', 'status': 'rejected'})
        output = Path(directory) / 'empty.json'
        result = subprocess.run(
            [sys.executable, str(HERE/'full_bench.py'), '--output', str(output),
             '--inventory-only', '--case-regex', 'never_matches_any_registered_case',
             '--cpu', '6'], capture_output=True, text=True)
        assert result.returncode != 0 and 'selected no benchmark cases' in result.stderr
        assert json.loads(output.read_text())['run_complete'] is False
        checks.append({'case': 'empty regex', 'status': 'rejected without completion'})
    inventory = raw['blocks'][0]['metadata']['baseline']['inventory']
    # Deliberately synthetic constants test the formula, not SciPy performance.
    effects = {case: {'baseline': [math.log(2 if case.split('.')[0] in
                                           analysis.PRIMARY else .5)] * 4,
                      'previous': []} for case in inventory}
    groups = analysis.aggregate_intervals(effects, inventory)
    for group, count, speedup in [('primary', 24, .5), ('additional', 64, 2),
                                  ('all', 88, 2**(40/88))]:
        actual = groups[group]
        assert actual['complete_group_inventory'] and actual['measured_case_count'] == count
        assert math.isclose(actual['comparisons']['baseline']['geometric_mean_speedup'], speedup)
        checks.append({'case': f'{group} constant-ratio analytical fixture', 'status': 'passed'})
    stable = analysis.interval([math.log(1.04)] * 4)
    assert stable['within_5_percent_target']
    assert stable['within_2_percent_precision_target']
    assert stable['joint_regression_and_precision_target']
    checks.append({'case': 'known constant ratio passes both final criteria', 'status': 'passed'})
    wide = analysis.interval([math.log(.45), math.log(.55)] * 3)
    assert wide['within_5_percent_target']
    assert not wide['within_2_percent_precision_target']
    assert not wide['joint_regression_and_precision_target']
    checks.append({'case': 'fast but imprecise ratio cannot pass final precision criterion', 'status': 'passed'})
    summary = runner.summarize(raw)
    assert summary['per_case_estimator'] == 'ratio of median process mean call times'
    assert summary['groups']['all']['count'] == len(raw['blocks'][0]['cases'])
    checks.append({'case': 'descriptive estimator and inventory', 'status': 'passed'})
    record = {'status': 'passed', 'scope': 'harness and analytical fixtures; not performance evidence',
              'source_sha256': {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                                for name in ('full_bench.py', 'analyze_pairs.py',
                                             'check_measurement.py')}, 'checks': checks}
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps({'status': 'passed', 'checks': len(checks)}))


if __name__ == '__main__':
    main()
