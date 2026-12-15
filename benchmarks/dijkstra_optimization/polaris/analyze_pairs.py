#!/usr/bin/env python3
"""Recompute process-block effects and prespecified uncertainty from raw timings."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics

import numpy as np
import scipy
from scipy.stats import t


def interval(values):
    count = len(values)
    center = statistics.mean(values)
    standard_error = statistics.stdev(values) / math.sqrt(count) if count > 1 else None
    upper = (math.exp(center + t.ppf(.95, count - 1) * standard_error)
             if standard_error is not None else None)
    rng = np.random.default_rng(20261215)
    bootstrap = np.exp(np.mean(rng.choice(values, size=(10000, count), replace=True), axis=1))
    return {'process_blocks': count, 'geometric_mean_extra_time_ratio': math.exp(center),
            'standard_error_log_ratio': standard_error,
            'one_sided_95_upper_ratio': upper,
            'bootstrap_one_sided_95_upper_ratio': float(np.quantile(bootstrap, .95)),
            'within_5_percent_target': upper <= 1.05 if upper is not None else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--pilot', action='store_true')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    raw = json.loads(args.input.read_text())
    if not raw.get('run_complete'):
        raise RuntimeError('Incomplete benchmark run')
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
              'interval_method': 'one-sided 95% Student-t on process-pair mean log time ratios',
              'bootstrap': '10000 process-pair resamples; seed 20261215; sensitivity only',
              'familywise_claim': False,
              'cases': {}}
    for name, comparisons in effects.items():
        record['cases'][name] = {reference: interval(values)
                                 for reference, values in comparisons.items() if values}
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
