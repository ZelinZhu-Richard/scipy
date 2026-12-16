#!/usr/bin/env python3
"""Recompute process-block effects and prespecified uncertainty from raw timings."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

import numpy as np
import scipy
from scipy.stats import t


PRIMARY = ('Dijkstra', 'DijkstraDensity')


def validate_record(raw):
    """Reject truncated or malformed timing evidence before computing effects."""
    if raw.get('run_complete') is not True:
        raise ValueError('Incomplete benchmark run')
    arguments = raw['arguments']
    if arguments.get('inventory_only'):
        raise ValueError('An input inventory is not timing evidence')
    count, repeats = arguments['blocks'], arguments['repeats']
    if type(count) is not int or count < 1 or type(repeats) is not int or repeats < 1:
        raise ValueError('Expected positive block and sample counts')
    blocks = raw['blocks']
    if len(blocks) != count:
        raise ValueError('Process-block count differs from the protocol')
    pattern = re.compile(arguments['case_regex']) if arguments.get('case_regex') else None
    inventory = blocks[0]['metadata']['baseline']['inventory']
    expected = [case for case in inventory if pattern is None or pattern.search(case)]
    if not expected or len(set(expected)) != len(expected):
        raise ValueError('Expected a nonempty, unique case inventory')
    names = set(blocks[0]['metadata'])
    if not {'baseline', 'candidate'} <= names or names - {'baseline', 'candidate', 'previous'}:
        raise ValueError('Unexpected implementation inventory')
    for index, block in enumerate(blocks):
        if block['index'] != index or set(block['metadata']) != names:
            raise ValueError('Process-block implementation inventory differs')
        if any(value['inventory'] != inventory for value in block['metadata'].values()):
            raise ValueError('Worker case inventories differ')
        if [row['case'] for row in block['cases']] != expected:
            raise ValueError('Measured case inventory differs from the protocol')
        for row in block['cases']:
            if len(row['samples']) != repeats:
                raise ValueError('Sample count differs from the protocol')
            for repeat, pair in enumerate(row['samples']):
                if pair['repeat'] != repeat or sorted(pair['order']) != sorted(names):
                    raise ValueError('Sample order or implementation inventory differs')
                for name in names:
                    sample = pair[name]
                    number = sample['number']
                    if type(number) is not int or number < 1:
                        raise ValueError('Invalid timed-call count')
                    elapsed, per_call = sample['elapsed_seconds'], sample['seconds_per_call']
                    if not (math.isfinite(elapsed) and elapsed > 0 and
                            math.isfinite(per_call) and per_call > 0):
                        raise ValueError('Timing samples must be finite and positive')
                    if not math.isclose(elapsed / number, per_call, rel_tol=1e-12):
                        raise ValueError('Inconsistent elapsed and per-call timing')


def interval(values):
    count = len(values)
    center = statistics.mean(values)
    standard_error = statistics.stdev(values) / math.sqrt(count) if count > 1 else None
    upper = (math.exp(center + t.ppf(.95, count - 1) * standard_error)
             if standard_error is not None else None)
    two_sided = ([math.exp(center - t.ppf(.975, count - 1) * standard_error),
                  math.exp(center + t.ppf(.975, count - 1) * standard_error)]
                 if standard_error is not None else None)
    rng = np.random.default_rng(20261215)
    bootstrap = np.exp(np.mean(rng.choice(values, size=(10000, count), replace=True), axis=1))
    return {'process_blocks': count, 'geometric_mean_extra_time_ratio': math.exp(center),
            'geometric_mean_speedup': math.exp(-center),
            'standard_error_log_ratio': standard_error,
            'one_sided_95_upper_ratio': upper,
            'one_sided_95_speedup_lower': 1 / upper if upper is not None else None,
            'two_sided_95_ratio': two_sided,
            'two_sided_95_speedup': ([1 / two_sided[1], 1 / two_sided[0]]
                                   if two_sided is not None else None),
            'bootstrap_one_sided_95_upper_ratio': float(np.quantile(bootstrap, .95)),
            'within_5_percent_target': upper <= 1.05 if upper is not None else None,
            'relative_one_sided_margin': upper / math.exp(center) - 1 if upper is not None else None,
            'within_2_percent_precision_target': upper / math.exp(center) <= 1.02 if upper is not None else None,
            'joint_regression_and_precision_target': (upper <= 1.05 and upper / math.exp(center) <= 1.02)
                                                     if upper is not None else None}


def aggregate_intervals(effects, inventory):
    """Preserve within-block dependence while equally weighting case log ratios."""
    families = sorted({case.split('.')[0] for case in inventory})
    groups = {}
    for group in ('primary', 'additional', 'all', *families):
        if group in families:
            expected = [case for case in inventory if case.split('.')[0] == group]
        else:
            expected = [case for case in inventory if group == 'all' or
                        (case.split('.')[0] in PRIMARY) == (group == 'primary')]
        selected = [case for case in expected if case in effects]
        if not selected:
            continue
        result = {'expected_case_count': len(expected),
                  'measured_case_count': len(selected),
                  'complete_group_inventory': selected == expected,
                  'cases': selected, 'comparisons': {}}
        for reference in ('baseline', 'previous'):
            values = [effects[case][reference] for case in selected]
            if values[0]:
                block_means = [statistics.mean(block) for block in zip(*values, strict=True)]
                result['comparisons'][reference] = interval(block_means)
        groups[group] = result
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--pilot', action='store_true')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    raw = json.loads(args.input.read_text())
    validate_record(raw)
    if args.pilot and len(raw['blocks']) != 4:
        raise ValueError('The preregistered precision pilot requires four process pairs')
    effects = {}
    for block in raw['blocks']:
        for row in block['cases']:
            means = {name: statistics.mean(pair[name]['seconds_per_call']
                                           for pair in row['samples'])
                     for name in block['metadata']}
            value = effects.setdefault(row['case'], {'baseline': [], 'previous': []})
            value['baseline'].append(math.log(means['candidate'] / means['baseline']))
            if 'previous' in means:
                value['previous'].append(math.log(means['candidate'] / means['previous']))
    record = {'created_utc': datetime.now(timezone.utc).isoformat(),
              'raw_input': str(args.input.resolve()),
              'raw_sha256': hashlib.sha256(args.input.read_bytes()).hexdigest(),
              'analysis_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'analysis_dependencies': {'numpy': np.__version__, 'scipy': scipy.__version__},
              'point_estimator': 'geometric mean of paired process-mean candidate/reference time ratios',
              'interval_method': 'one-sided 95% Student-t on process-pair mean log time ratios',
              'bootstrap': '10000 process-pair resamples; seed 20261215; sensitivity only',
              'familywise_claim': False,
              'aggregate_method': 'equally weighted case log ratios inside each process block, then process-block inference',
              'regression_decision_scope': [
                  "DijkstraForests.time_multiple_sources(kind='cycle')",
                  "DijkstraComponentPolicy.time_all_pairs(kind='positive', limit=0.5)",
              ],
              'cases': {}}
    for name, comparisons in effects.items():
        record['cases'][name] = {reference: interval(values)
                                 for reference, values in comparisons.items() if values}
    record['groups'] = aggregate_intervals(
        effects, raw['blocks'][0]['metadata']['baseline']['inventory'])
    if args.pilot:
        choices = {}
        for name, comparisons in effects.items():
            deviation = statistics.stdev(comparisons['baseline'])
            chosen = next((n for n in range(12, 31)
                           if t.ppf(.95, n - 1) * deviation / math.sqrt(n) <= math.log(1.02)), 30)
            choices[name] = {'pilot_log_ratio_sd': deviation,
                             'selected_process_blocks': chosen,
                             'predicted_relative_one_sided_margin': math.exp(
                                 t.ppf(.95, chosen - 1) * deviation / math.sqrt(chosen)) - 1}
        record['precision_planning'] = choices
        record['recommended_fixed_blocks'] = max(x['selected_process_blocks'] for x in choices.values())
        record['planning_scope'] = 'forecast from four process pairs; not a guarantee of final precision'
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
