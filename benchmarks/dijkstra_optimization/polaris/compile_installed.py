#!/usr/bin/env python3
"""Compile every Meson-installed target and its full Ninja dependency closure.

SciPy's current default graph also builds an unused, uninstalled second HiGHS
archive. Refuse this selection if any omitted command is unrelated to that
archive, or if the archive acquires a consumer other than the phony all target.
"""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--record', type=Path, required=True)
    parser.add_argument('--jobs', type=int, required=True)
    parser.add_argument('--ninja', default='ninja')
    args = parser.parse_args()
    build = args.build_dir.resolve()
    if args.record.exists():
        parser.error('refusing to overwrite evidence')
    targets_file = build / 'meson-info/intro-targets.json'
    targets = json.loads(targets_file.read_text())
    installed = [target for target in targets if target.get('installed')]
    outputs = sorted({str(Path(path).relative_to(build))
                      for target in installed for path in target['filename']})
    # Retain this other default, uninstalled archive so the sole omitted
    # default target is the independently verified redundant HiGHS build.
    ancillary = ['scipy/_build_utils/libblas_lapack_wrapper_lib_ilp64.a']
    requested = outputs + ancillary
    archive = 'subprojects/highs/highs/libhighs.a'
    archive_target, = [target for target in targets
                       if target['filename'] == [str(build / archive)]]
    if archive_target['installed']:
        raise RuntimeError('Duplicate archive is now installed')
    prefix = [args.ninja, '-C', str(build)]
    query = subprocess.check_output(prefix + ['-t', 'query', archive], text=True)
    consumers = [line.strip() for line in query.split('  outputs:', 1)[1].splitlines()
                 if line.strip()]
    if consumers != ['all']:
        raise RuntimeError(f'Duplicate archive has a real consumer: {consumers}')
    commands = subprocess.check_output(prefix + ['-t', 'commands', *requested], text=True)
    all_commands = subprocess.check_output(prefix + ['-t', 'commands', 'all'], text=True)
    omitted = list((Counter(all_commands.splitlines()) - Counter(commands.splitlines())).elements())
    if not omitted or not all(archive in line for line in omitted):
        raise RuntimeError('Omission is not limited to the unused second HiGHS archive')
    args.record.parent.mkdir(parents=True, exist_ok=True)
    compressed = args.record.with_suffix('.commands.txt.gz')
    compressed.write_bytes(gzip.compress(commands.encode(), mtime=0))
    omitted_file = args.record.with_suffix('.omitted-commands.txt.gz')
    omitted_file.write_bytes(gzip.compress(('\n'.join(omitted) + '\n').encode(), mtime=0))
    command = prefix + ['-j', str(args.jobs), *requested]
    record = {
        'scope': 'complete installed SciPy targets and their dependency closure; not default Ninja all',
        'build_dir': str(build), 'jobs': args.jobs, 'command': command,
        'target_inventory_sha256': hashlib.sha256(targets_file.read_bytes()).hexdigest(),
        'installed_target_count': len(installed), 'installed_output_count': len(outputs),
        'retained_ancillary_targets': ancillary,
        'installed_targets': [{key: target.get(key) for key in
                                ('name', 'id', 'type', 'filename', 'install_filename')}
                               for target in installed],
        'closure_command_count': len(commands.splitlines()),
        'closure_commands_sha256': hashlib.sha256(commands.encode()).hexdigest(),
        'closure_commands_file': str(compressed),
        'omitted_command_count': len(omitted), 'omitted_archive': archive,
        'omitted_archive_installed': False, 'omitted_archive_consumers': consumers,
        'omitted_commands_file': str(omitted_file),
        'status': 'running',
    }
    args.record.write_text(json.dumps(record, indent=2) + '\n')
    result = subprocess.run(command)
    record['exit_code'] = result.returncode
    record['missing_installed_outputs'] = [name for name in outputs if not (build / name).exists()]
    record['status'] = ('passed' if result.returncode == 0 and
                        not record['missing_installed_outputs'] else 'failed')
    args.record.write_text(json.dumps(record, indent=2) + '\n')
    return 0 if record['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
