#!/usr/bin/env python3
"""Portable full-package GCC reproduction from a pinned source or source patch."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, required=True)
    parser.add_argument('--expected-revision', required=True)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--install-prefix', type=Path, required=True)
    parser.add_argument('--pkg-config-path', type=Path, required=True)
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--baseline-site', type=Path)
    parser.add_argument('--cc', default='gcc')
    parser.add_argument('--cxx', default='g++')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--max-rss-gib', type=float, default=3.2)
    parser.add_argument('--timeout-seconds', type=int, default=7200)
    parser.add_argument('--tag', required=True)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 3 or not args.tag.replace('-', '').replace('_', '').isalnum():
        parser.error('use 1..3 jobs and an alphanumeric tag with optional hyphens/underscores')
    args.source_dir = args.source_dir.resolve()
    args.build_dir = args.build_dir.resolve()
    args.install_prefix = args.install_prefix.resolve()
    args.pkg_config_path = args.pkg_config_path.resolve()
    if args.freeze:
        args.freeze = args.freeze.resolve()
    if args.baseline_site:
        args.baseline_site = args.baseline_site.resolve()
    out = HERE/'results'
    record_path = out/f'{args.tag}-build.json'
    if record_path.exists() or args.build_dir.exists() or args.install_prefix.exists():
        parser.error('refusing to overwrite a build, installation or record')
    revision = subprocess.check_output(['git', '-C', str(args.source_dir), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != args.expected_revision:
        raise ValueError(f'Source revision is {revision}, expected {args.expected_revision}')
    dirty = subprocess.check_output(['git', '-C', str(args.source_dir), 'diff', '--name-only', 'HEAD'], text=True)
    if args.freeze:
        allowed = {'benchmarks/benchmarks/sparse_csgraph_dijkstra.py',
                   'scipy/sparse/csgraph/_shortest_path.pyx',
                   'scipy/sparse/csgraph/dijkstra_radix_heap.h',
                   'scipy/sparse/csgraph/tests/test_shortest_path.py'}
        untracked = subprocess.check_output(
            ['git', '-C', str(args.source_dir), 'ls-files', '--others', '--exclude-standard'],
            text=True).splitlines()
        if (set(dirty.splitlines()) | set(untracked)) - allowed:
            raise ValueError('Candidate has source changes outside the four production paths')
        freeze = json.loads(args.freeze.read_text())
        for path, expected in freeze['source_sha256'].items():
            if sha256(args.source_dir/path) != expected:
                raise ValueError(f'Frozen production source changed: {path}')
    else:
        if dirty:
            raise ValueError('Baseline must have no tracked source changes')
        paths = ['scipy/sparse/csgraph/_shortest_path.pyx',
                 'scipy/sparse/csgraph/tests/test_shortest_path.py']
        args.freeze = out/f'{args.tag}-source-freeze.json'
        if args.freeze.exists():
            raise ValueError('Refusing to overwrite a baseline source freeze')
        args.freeze.write_text(json.dumps({'source_revision': revision,
                                           'source_sha256': {path: sha256(args.source_dir/path)
                                                             for path in paths}}, indent=2)+'\n')
    cc, cxx = shutil.which(args.cc), shutil.which(args.cxx)
    if not cc or not cxx:
        parser.error('Both C and C++ compilers must be installed')
    environment = os.environ.copy()
    environment.update(CC=cc, CXX=cxx, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    environment['PATH'] = str(Path(sys.executable).parent) + os.pathsep + environment['PATH']
    meson, ninja = Path(sys.executable).parent/'meson', Path(sys.executable).parent/'ninja'
    record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'source_revision': revision, 'tracked_changes': dirty.splitlines(),
              'freeze': str(args.freeze.resolve()), 'freeze_sha256': sha256(args.freeze),
              'compiler_versions': {name: subprocess.check_output([path, '--version'], text=True)
                                    for name, path in [('c', cc), ('cpp', cxx)]},
              'jobs': args.jobs, 'sampled_rss_limit_gib': args.max_rss_gib,
              'runner_sha256': sha256(__file__), 'phases': []}

    def save():
        record_path.write_text(json.dumps(record, indent=2)+'\n')

    def run(phase, command, timeout=600):
        monitor, log = out/f'{args.tag}-{phase}-run.json', out/f'{args.tag}-{phase}.log'
        full = [sys.executable, str(HERE/'run_limited.py'), '--record', str(monitor),
                '--log', str(log), '--max-rss-gib', str(args.max_rss_gib),
                '--timeout-seconds', str(timeout), '--', *map(str, command)]
        record['phases'].append({'phase': phase, 'command': full, 'monitor': str(monitor), 'log': str(log)})
        save()
        subprocess.run(full, cwd=args.source_dir, env=environment, check=True)

    save()
    try:
        run('setup', [meson, 'setup', args.build_dir, args.source_dir, '--prefix', args.install_prefix,
                      '--buildtype', 'release', '--libdir', 'lib', '--python.install-env', 'prefix',
                      '--pkg-config-path', args.pkg_config_path, '-Dblas=scipy-openblas', '-Dlapack=scipy-openblas'])
        run('compile', [sys.executable, HERE/'compile_installed.py', '--build-dir', args.build_dir,
                        '--record', out/f'{args.tag}-installed-closure.json', '--jobs', args.jobs,
                        '--ninja', ninja], timeout=args.timeout_seconds)
        run('install', [meson, 'install', '-C', args.build_dir, '--no-rebuild'])
        site = args.install_prefix/f'lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages'
        gate = [sys.executable, HERE/'qualify_full.py', '--site', site,
                '--source-dir', args.source_dir, '--build-dir', args.build_dir,
                '--freeze', args.freeze, '--tag', args.tag]
        if args.baseline_site:
            gate += ['--baseline-site', args.baseline_site]
        run('qualification', gate, timeout=1200)
        record['status'] = 'passed'
    except BaseException as error:
        record['status'] = 'failed'
        record['failure'] = repr(error)
        raise
    finally:
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()


if __name__ == '__main__':
    main()
