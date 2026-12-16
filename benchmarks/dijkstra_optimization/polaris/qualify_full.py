#!/usr/bin/env python3
"""Qualify one ordinarily installed full package at a frozen source identity."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--source-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--tag', required=True)
    parser.add_argument('--baseline-site', type=Path)
    args = parser.parse_args()
    out = HERE / 'results'
    record_path = out / f'{args.tag}-qualification.json'
    if record_path.exists():
        parser.error('refusing to overwrite qualification')
    freeze = json.loads(args.freeze.read_text())
    for path, expected in freeze['source_sha256'].items():
        if digest(args.source_dir / path) != expected:
            raise ValueError(f'Frozen source changed: {path}')
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'site': str(args.site.resolve()), 'source_dir': str(args.source_dir.resolve()),
              'freeze': str(args.freeze.resolve()), 'freeze_sha256': digest(args.freeze),
              'runner_sha256': digest(__file__), 'phases': []}
    environment = os.environ.copy()
    environment.update(PYTHONPATH=str(args.site.resolve()),
                       PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', OPENBLAS_NUM_THREADS='1',
                       OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')

    def save():
        record_path.write_text(json.dumps(record, indent=2) + '\n')

    def run(name, command, env=environment):
        log = out / f'{args.tag}-{name}.log'
        monitor = out / f'{args.tag}-{name}-run.json'
        full = [sys.executable, str(HERE/'run_limited.py'), '--record', str(monitor),
                '--log', str(log), '--max-rss-gib', '3', '--timeout-seconds', '600',
                '--', *map(str, command)]
        record['phases'].append({'name': name, 'command': full, 'log': str(log),
                                 'monitor': str(monitor), 'pythonpath': env['PYTHONPATH']})
        save()
        subprocess.run(full, cwd='/tmp', env=env, check=True, stdout=subprocess.DEVNULL)

    save()
    try:
        manifest = out / f'{args.tag}-manifest.json'
        run('import', [sys.executable, HERE/'full_build_manifest.py', '--source-dir',
                      args.source_dir, '--build-dir', args.build_dir, '--site', args.site,
                      '--output', manifest])
        imported = json.loads(manifest.read_text())
        for path, expected in freeze['source_sha256'].items():
            if imported['source_sha256'][path] != expected:
                raise ValueError(f'Manifest source mismatch: {path}')
        record['manifest'] = str(manifest)
        record['manifest_sha256'] = digest(manifest)
        record['extension_sha256'] = imported['extension_sha256']
        run('csgraph-tests', [sys.executable, '-m', 'pytest', '--pyargs',
                            'scipy.sparse.csgraph', '-p', 'hypothesis.extra.pytestplugin',
                            '-p', 'pytest_timeout', '-q', '-ra',
                            '--hypothesis-seed=20261215',
                            f'--junitxml={out / (args.tag + "-csgraph-tests.xml")}'])
        run('numeric-oracle', [sys.executable, HERE/'numeric_witnesses.py', '--site',
                               args.site, '--output', out/f'{args.tag}-numeric-oracle.json'])
        run('bounded-witnesses', [sys.executable, HERE/'bounded_witnesses.py', '--site',
                                  args.site, '--output', out/f'{args.tag}-bounded-witnesses.json'])
        if args.baseline_site:
            reference_env = environment.copy()
            reference_env['PYTHONPATH'] = str(args.baseline_site.resolve())
            run('differential', [sys.executable, HERE/'full_fuzz.py', '--baseline-site',
                                args.baseline_site, '--candidate-site', args.site,
                                '--iterations', '500', '--zero-iterations', '300',
                                '--forest-iterations', '200', '--output',
                                out/f'{args.tag}-differential.json'], reference_env)
        record['status'] = 'passed'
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
