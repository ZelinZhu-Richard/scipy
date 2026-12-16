#!/usr/bin/env python3
"""Run only the already registered final M1 measurements after both full gates."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'previous', 'candidate'):
        parser.add_argument(f'--{name}-site', type=Path, required=True)
        parser.add_argument(f'--{name}-manifest', type=Path, required=True)
    parser.add_argument('--gcc-qualification', type=Path, required=True)
    parser.add_argument('--clang-qualification', type=Path, required=True)
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--tag', default='final-m1')
    args = parser.parse_args()
    if not args.tag.replace('-', '').replace('_', '').isalnum():
        parser.error('tag must be alphanumeric with optional hyphens/underscores')
    out = HERE/'results'
    record_path = out/f'{args.tag}-measurement-run.json'
    if record_path.exists():
        parser.error('refusing to overwrite final measurements')
    freeze = json.loads(args.freeze.read_text())
    for path in (args.gcc_qualification, args.clang_qualification):
        gate = json.loads(path.read_text())
        if gate['status'] != 'passed' or gate['freeze_sha256'] != digest(args.freeze):
            raise ValueError(f'Full gate is not passed for the exact final freeze: {path}')
    identities = {}
    for name in ('baseline', 'previous', 'candidate'):
        manifest_path = getattr(args, f'{name}_manifest')
        manifest = json.loads(manifest_path.read_text())
        if digest(manifest['extension_path']) != manifest['extension_sha256']:
            raise ValueError(f'Installed binary changed: {name}')
        identities[name] = {'manifest': str(manifest_path.resolve()),
                            'manifest_sha256': digest(manifest_path),
                            'extension_sha256': manifest['extension_sha256']}
        if name == 'candidate':
            for source, expected in freeze['source_sha256'].items():
                if manifest['source_sha256'][source] != expected:
                    raise ValueError(f'Candidate source mismatch: {source}')
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'freeze_sha256': digest(args.freeze), 'identities': identities,
              'protocol_sha256': digest(HERE/'M1_FINAL_PROTOCOL.md'),
              'runner_sha256': digest(__file__), 'phases': [],
              'precision_decision': 'both UCB<=1.05 and relative one-sided margin<=0.02',
              'no_adaptive_stopping': True}

    def save():
        record_path.write_text(json.dumps(record, indent=2)+'\n')

    save()
    try:
        for phase, blocks, sample_time, pattern in (
                ('regression-confirmation', 30, '.10',
                 r'DijkstraForests.*cycle|DijkstraComponentPolicy.*positive.*0\.5'),
                ('all88', 3, '.05', None)):
            raw = out/f'{args.tag}-{phase}.json'
            command = [sys.executable, str(HERE/'full_bench.py'), '--output', str(raw),
                       '--blocks', str(blocks), '--repeats', '3', '--sample-time', sample_time,
                       '--warmups', '2', '--cpu', str(args.cpu), '--expected-inputs',
                       str(out/'historical-inputs-scipy117-v2.json')]
            for name in ('baseline', 'previous', 'candidate'):
                command += [f'--{name}-site', str(getattr(args, f'{name}_site')),
                            f'--{name}-manifest', str(getattr(args, f'{name}_manifest'))]
            if pattern:
                command += ['--case-regex', pattern]
            monitor, log = out/f'{args.tag}-{phase}-run.json', out/f'{args.tag}-{phase}.log'
            monitored = [sys.executable, str(HERE/'run_limited.py'), '--record', str(monitor),
                         '--log', str(log), '--max-rss-gib', '3.2', '--timeout-seconds', '1800',
                         '--', *command]
            record['phases'].append({'phase': phase, 'command': monitored,
                                     'raw': str(raw), 'monitor': str(monitor), 'log': str(log)})
            save()
            subprocess.run(monitored, cwd='/tmp', check=True, stdout=subprocess.DEVNULL)
            subprocess.run([sys.executable, str(HERE/'analyze_pairs.py'), '--input', str(raw),
                            '--output', str(out/f'{args.tag}-{phase}-analysis.json')],
                           cwd='/tmp', check=True, stdout=subprocess.DEVNULL)
            print(f'{phase}: complete', flush=True)
        record['status'] = 'passed inventory/execution gates; see statistical decisions separately'
    except BaseException as error:
        record['status'] = 'failed'
        record['failure'] = repr(error)
        raise
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
