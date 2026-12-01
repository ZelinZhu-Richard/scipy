#!/usr/bin/env python3
"""Run independent radix-heap stress under AddressSanitizer and UBSan.

The portable bucket-index fallback is selected in an isolated header copy.
The production header is not modified. This verifies the fallback algorithm
on this compiler, not compilation or ABI behavior on MSVC or a 32-bit platform.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
from datetime import datetime, timezone


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compiler', default='g++')
    parser.add_argument('--cpu', type=int)
    parser.add_argument('--header', type=Path,
                        help='Test an isolated header instead of the checkout header')
    parser.add_argument('--expect-fallback', action='store_true',
                        help='Assert adaptive fallback and persistence with a test-only probe')
    parser.add_argument('--expect-early-fallback', action='store_true',
                        help='Assert narrow/poor split triggers and excluded controls')
    parser.add_argument('--expect-binary-row-bypass', action='store_true',
                        help='Assert truthful state while borrowing the binary heap')
    parser.add_argument('--no-leak-detection', action='store_true',
                        help='Disable LeakSanitizer, for example under ptrace')
    args = parser.parse_args()
    args.expect_early_fallback = args.expect_early_fallback or args.expect_binary_row_bypass
    args.expect_fallback = args.expect_fallback or args.expect_early_fallback
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})
    directory = Path(__file__).resolve().parent
    repo = directory.parents[2]
    production_header = repo / 'scipy/sparse/csgraph/dijkstra_radix_heap.h'
    header_path = (args.header.resolve() if args.header is not None
                   else production_header)
    source_path = directory / 'radix_heap_stress.cpp'
    original = header_path.read_text()
    if args.expect_fallback:
        if 'bool binary_mode_' not in original:
            raise ValueError('The selected header has no adaptive fallback state')
        original = original.replace(
            'private:\n',
            '    bool experimental_binary_mode() const noexcept {\n'
            '        return binary_mode_;\n'
            '    }\n\nprivate:\n', 1)
    if args.expect_early_fallback:
        for field in ('narrow_extractions_', 'poor_rebases_', 'work_credit_'):
            if field not in original:
                raise ValueError(f'The selected header has no {field} state')
        original = original.replace(
            'private:\n',
            '    std::size_t experimental_narrow_extractions() const noexcept {\n'
            '        return narrow_extractions_;\n'
            '    }\n'
            '    unsigned int experimental_poor_rebases() const noexcept {\n'
            '        return poor_rebases_;\n'
            '    }\n'
            '    std::size_t experimental_work_credit() const noexcept {\n'
            '        return work_credit_;\n'
            '    }\n\nprivate:\n', 1)
    selector = '#if defined(__GNUC__) || defined(__clang__)'
    if original.count(selector) != 1:
        raise ValueError('Header bucket selector changed; review fallback forcing')
    records = []
    for mode in ('native', 'portable'):
        work = args.build_dir.resolve() / mode
        work.mkdir(parents=True, exist_ok=True)
        content = original if mode == 'native' else original.replace(selector, '#if 0')
        header = work / 'dijkstra_radix_heap.h'
        header.write_text(content)
        binary = work / 'radix_heap_stress'
        command = [args.compiler, '-std=c++17', '-O1', '-g', '-Wall', '-Wextra',
                   '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                   '-I', str(work), str(source_path), '-o', str(binary)]
        if args.expect_fallback:
            command.append('-DSCIPY_EXPECT_ADAPTIVE_FALLBACK')
        if args.expect_early_fallback:
            command.append('-DSCIPY_EXPECT_EARLY_FALLBACK')
        if args.expect_binary_row_bypass:
            command.append('-DSCIPY_EXPECT_BINARY_ROW_BYPASS')
        compiled = subprocess.run(command, capture_output=True, text=True,
                                  check=True, timeout=180)
        environment = os.environ.copy()
        # Some traced execution environments cannot run LeakSanitizer.
        # Disabling it must be explicit and is recorded in the output.
        leaks = 0 if args.no_leak_detection else 1
        environment['ASAN_OPTIONS'] = f'detect_leaks={leaks}:halt_on_error=1'
        environment['UBSAN_OPTIONS'] = 'halt_on_error=1:print_stacktrace=1'
        completed = subprocess.run([str(binary)], env=environment,
                                   capture_output=True, text=True,
                                   check=True, timeout=180)
        record = {'mode': mode, 'compile_command': command,
                  'header_sha256': digest(header), 'binary_sha256': digest(binary),
                  'compiler_stderr': compiled.stderr,
                  'sanitizer_stderr': completed.stderr,
                  'result': json.loads(completed.stdout)}
        records.append(record)
        print(f"{mode}: {record['result']}", flush=True)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'platform': platform.platform(),
        'compiler': subprocess.check_output([args.compiler, '--version'],
                                            text=True).splitlines()[0],
        'affinity': (sorted(os.sched_getaffinity(0))
                     if hasattr(os, 'sched_getaffinity') else None),
        'production_header_sha256': digest(production_header),
        'tested_header_sha256': digest(header_path),
        'tested_header_path': str(header_path),
        'fallback_assertions': args.expect_fallback,
        'early_fallback_assertions': args.expect_early_fallback,
        'binary_row_bypass_assertions': args.expect_binary_row_bypass,
        'test_probe': ('Injected a const state accessor into isolated header copies'
                       if args.expect_fallback else None),
        'stress_source_sha256': digest(source_path),
        'driver_sha256': digest(__file__),
        'sanitizers': ['AddressSanitizer', 'UndefinedBehaviorSanitizer'],
        'leak_detection': {
            'enabled': not args.no_leak_detection,
            'reason': ('Disabled explicitly through --no-leak-detection'
                       if args.no_leak_detection else None),
        },
        'portable_transformation': f'Replace the unique {selector!r} with "#if 0"',
        'limitations': [
            'Portable fallback is exercised on the host compiler, not MSVC or 32-bit hardware.',
            'This stresses the queue header, not the entire Cython extension under sanitizers.',
            'Only valid finite nonnegative monotone insertions are tested.',
            ('LeakSanitizer is disabled by request.' if args.no_leak_detection
             else 'LeakSanitizer is enabled.'),
        ],
        'runs': records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
