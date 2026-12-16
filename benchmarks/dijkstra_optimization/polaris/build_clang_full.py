#!/usr/bin/env python3
"""Build and qualify frozen SciPy with a scoped Clang installation."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--install-prefix', type=Path, required=True)
    parser.add_argument('--compiler-prefix', type=Path, required=True)
    parser.add_argument('--pkg-config-path', type=Path, required=True)
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--max-rss-gib', type=float, default=3.2)
    parser.add_argument('--tag', default='final-clang')
    args = parser.parse_args()
    if not 1 <= args.jobs <= 3:
        parser.error('jobs must be between one and three')
    out = HERE / 'results'
    record_path = out / f'{args.tag}-build.json'
    if record_path.exists() or args.build_dir.exists() or args.install_prefix.exists():
        parser.error('refusing to overwrite a build, installation or record')
    freeze = json.loads(args.freeze.read_text())
    for path, expected in freeze['source_sha256'].items():
        if hashlib.sha256((args.source_dir/path).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Frozen source changed: {path}')
    compiler_bin = args.compiler_prefix/'usr/lib/llvm-19/bin'
    environment = os.environ.copy()
    environment.update(CC=str(compiler_bin/'clang'), CXX=str(compiler_bin/'clang++'),
                       OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    environment['PATH'] = str(Path(sys.executable).parent) + os.pathsep + environment['PATH']
    environment['LD_LIBRARY_PATH'] = str(args.compiler_prefix/'usr/lib/x86_64-linux-gnu')
    meson = Path(sys.executable).parent/'meson'
    ninja = Path(sys.executable).parent/'ninja'
    version = subprocess.check_output([environment['CC'], '--version'], env=environment, text=True)
    if not version.startswith('Debian clang version 19.1.7'):
        raise ValueError(f'Unexpected compiler: {version}')
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'compiler_version': version, 'environment_overrides':
              {key: environment[key] for key in ('CC', 'CXX', 'LD_LIBRARY_PATH', 'PATH',
                                                'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS')},
              'source_sha256': freeze['source_sha256'], 'freeze': str(args.freeze),
              'jobs': args.jobs, 'sampled_descendant_limit_gib': args.max_rss_gib,
              'scope': 'full installed-target closure, normal install, runtime qualification; no Clang timing claim',
              'phases': [], 'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}

    def save():
        record_path.write_text(json.dumps(record, indent=2) + '\n')

    def run(phase, command, timeout=600):
        monitor = out/f'{args.tag}-{phase}-run.json'
        log = out/f'{args.tag}-{phase}.log'
        command = [sys.executable, str(HERE/'run_limited.py'), '--record', str(monitor),
                   '--log', str(log), '--max-rss-gib', str(args.max_rss_gib),
                   '--timeout-seconds', str(timeout), '--', *map(str, command)]
        record['phases'].append({'phase': phase, 'command': command,
                                 'monitor': str(monitor), 'log': str(log)})
        save()
        subprocess.run(command, cwd=args.source_dir, env=environment, check=True,
                       stdout=subprocess.DEVNULL)

    save()
    try:
        run('setup', [meson, 'setup', args.build_dir, args.source_dir,
                      '--prefix', args.install_prefix, '--buildtype', 'release',
                      '--libdir', 'lib', '--python.install-env', 'prefix',
                      '--pkg-config-path', args.pkg_config_path,
                      '-Dblas=scipy-openblas', '-Dlapack=scipy-openblas'])
        run('compile', [sys.executable, HERE/'compile_installed.py', '--build-dir',
                        args.build_dir, '--record', out/f'{args.tag}-installed-closure.json',
                        '--jobs', args.jobs, '--ninja', ninja], timeout=3600)
        run('install', [meson, 'install', '-C', args.build_dir, '--no-rebuild'])
        record['build_status'] = 'passed'
        save()
        site = args.install_prefix/'lib/python3.12/site-packages'
        run('qualification', [sys.executable, HERE/'qualify_full.py', '--site', site,
                               '--source-dir', args.source_dir, '--build-dir', args.build_dir,
                               '--freeze', args.freeze, '--tag', args.tag], timeout=1200)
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
