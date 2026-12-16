#!/usr/bin/env python3
"""Prepare or build one bounded diagnostic through the ordinary Meson tree.

The original complete installation is never modified. A diagnostic is
installed with Meson's DESTDIR support into its own complete package prefix.
Production source is restored after the build. The unchecked-push diagnostic
is unsafe on allocation failure and must never be released.
"""

import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SOURCE = 'scipy/sparse/csgraph/_shortest_path.pyx'
BASE = '7c5b12b5315e94d0c35f8b79400e0ff2d51a1659'
EXPECTED = 'c58a847e1764842c8876d953562ccde1ecba3ecef3beb7c1aa80bf3e990cf3e1'
VARIANTS = ('no_forest', 'no_components', 'binary', 'unchecked_push',
            'no_forest_binary', 'profile', 'bounded', 'bounded_leaf')
PHASES = ('validation', 'indices_output_allocation', 'weight_checks_index_casts',
          'zero_components', 'distance_initialization', 'transpose',
          'forest_route', 'search')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace(source, before, after, count=1):
    if source.count(before) != count:
        raise ValueError(f'Expected {count} exact anchors: {before!r}')
    return source.replace(before, after)


def variant_source(source, variant):
    if variant in ('bounded', 'bounded_leaf'):
        from bounded_prototype import generate, forest_leaf_guard
        source = generate(source)
        return forest_leaf_guard(source) if variant == 'bounded_leaf' else source
    if variant in ('no_forest', 'no_forest_binary'):
        source = replace(source,
                         'if (not min_only and len(indices) >= 2 and not directed',
                         'if (False and not min_only and len(indices) >= 2 and not directed')
    if variant == 'no_components':
        source = replace(source,
                         'if (all_pairs and not directed and not return_predecessors',
                         'if (False and all_pairs and not directed and not return_predecessors')
        # The disabled branch is the sole binding of n_components. Here the
        # representatives value is always None, so this guard is always true.
        source = replace(source,
                         '(zero_representatives is None or n_components == N)',
                         'True')
    if variant in ('binary', 'no_forest_binary'):
        source = replace(source, 'cdef bint use_radix = (not negative_weights',
                         'cdef bint use_radix = (False and not negative_weights')
    if variant == 'unchecked_push':
        source = replace(source, 'void push(const dist_index_pair_t&) except +',
                         'void push(const dist_index_pair_t&)', count=2)
    if variant == 'profile':
        start = source.index('def dijkstra(')
        end = source.index('\n\n@cython.boundscheck(False)\ncdef bint _dijkstra_normalize_indices', start)
        body = source[start:end]
        body = replace(body, '    # validate csgraph and convert to csr\n',
                       '    # validate csgraph and convert to csr\n'
                       '    cdef long long _polaris_stamp[9]\n'
                       '    _polaris_stamp[0] = polaris_clock_ns()\n')
        body = replace(body, '    N = csgraph.shape[0]\n',
                       '    N = csgraph.shape[0]\n'
                       '    _polaris_stamp[1] = polaris_clock_ns()\n')
        anchors = (
            '    # With unit weights, first discovery in a FIFO traversal is optimal.\n',
            '    zero_representatives = None\n',
            '    # The component shortcuts above write every output element. Other paths\n',
            '    if directed:\n        # for null transposed CSR\n',
            '    # Forest preprocessing is shared by independent source rows. Keep bounded\n',
            '    if min_only:\n        if unit_weights:\n',
        )
        for index, anchor in enumerate(anchors, 2):
            body = replace(body, anchor,
                           f'    _polaris_stamp[{index}] = polaris_clock_ns()\n' + anchor)
        anchor = '    if return_predecessors:\n        if min_only:\n            return ('
        values = ', '.join(f'_polaris_stamp[{i+1}] - _polaris_stamp[{i}]' for i in range(8))
        body = replace(body, anchor,
                       '    _polaris_stamp[8] = polaris_clock_ns()\n'
                       f'    _polaris_profile.append(({values}))\n\n' + anchor)
        clock = '''_polaris_profile = []
cdef extern from * nogil:
    """
    #include <chrono>
    static long long polaris_clock_ns() noexcept {
        return std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
    }
    """
    long long polaris_clock_ns() noexcept


'''
        source = source[:start] + clock + body + source[end:]
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant', choices=VARIANTS, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--record', type=Path, required=True)
    parser.add_argument('--build-dir', type=Path)
    parser.add_argument('--install-prefix', type=Path)
    parser.add_argument('--meson', default='meson')
    parser.add_argument('--ninja', default='ninja')
    parser.add_argument('--build', action='store_true')
    args = parser.parse_args()
    args.output_dir = args.output_dir.resolve()
    args.record = args.record.resolve()
    if args.build_dir:
        args.build_dir = args.build_dir.resolve()
    if args.output_dir.exists() or args.record.exists():
        parser.error('refusing to overwrite a diagnostic or evidence')
    if args.build and (not args.build_dir or not args.install_prefix):
        parser.error('--build requires --build-dir and --install-prefix')
    original = subprocess.check_output(['git', '-C', str(REPO), 'show', f'{BASE}:{SOURCE}'])
    if digest(original) != EXPECTED:
        raise ValueError('Reference production source changed')
    path = REPO / SOURCE
    if path.read_bytes() != original:
        raise ValueError('Working production source is not the frozen original')
    candidate = variant_source(original.decode(), args.variant).encode()
    args.output_dir.mkdir(parents=True)
    args.record.parent.mkdir(parents=True, exist_ok=True)
    (args.output_dir/'original.pyx').write_bytes(original)
    (args.output_dir/'candidate.pyx').write_bytes(candidate)
    patch_path = args.record.with_suffix('.patch')
    patch_path.write_text(''.join(difflib.unified_diff(
        original.decode().splitlines(keepends=True),
        candidate.decode().splitlines(keepends=True),
        fromfile='a/' + SOURCE, tofile='b/' + SOURCE)))
    record = {
        'created_utc': datetime.now(timezone.utc).isoformat(), 'variant': args.variant,
        'base_ref': BASE, 'original_source_sha256': EXPECTED,
        'candidate_source_sha256': digest(candidate),
        'generator_sha256': digest(Path(__file__).read_bytes()),
        'output_dir': str(args.output_dir.resolve()), 'patch': str(patch_path.resolve()),
        'patch_sha256': digest(patch_path.read_bytes()), 'status': 'prepared',
        'releasable': False,
        'warning': ('Unsafe on allocation failure: exception translation disabled'
                    if args.variant == 'unchecked_push' else 'Causal diagnostic only'),
        'profile_phase_names': PHASES if args.variant == 'profile' else None,
        'commands': [], 'source_restored': True,
        'build_tree_note': 'After source restoration, rebuild before installing another source identity',
    }

    def save():
        args.record.write_text(json.dumps(record, indent=2) + '\n')

    def run(command, phase, environment=None, cwd=REPO):
        monitor_record = args.record.with_suffix(f'.{phase}.json')
        monitor_log = args.record.with_suffix(f'.{phase}.log')
        monitored = [sys.executable, str(HERE/'run_limited.py'), '--record',
                     str(monitor_record), '--log', str(monitor_log),
                     '--max-rss-gib', '3.5', '--timeout-seconds', '600', '--', *command]
        record['commands'].append({'phase': phase, 'command': monitored,
                                   'cwd': str(cwd), 'record': str(monitor_record)})
        save()
        subprocess.run(monitored, cwd=cwd, env=environment, check=True)

    save()
    if not args.build:
        print(json.dumps(record, indent=2))
        return
    try:
        path.write_bytes(candidate)
        record['status'] = 'building'
        record['source_restored'] = False
        save()
        targets = json.loads((args.build_dir/'meson-info/intro-targets.json').read_text())
        target, = [t for t in targets if t['name'].startswith('_shortest_path.')]
        binary = Path(target['filename'][0])
        run([args.ninja, '-C', str(args.build_dir), '-j', '1',
             str(binary.relative_to(args.build_dir))], 'compile')
        compiled = {'source_sha256': digest(candidate),
                    'extension_sha256': digest(binary.read_bytes()),
                    'generator_record': str(args.record),
                    'variant': args.variant}
        (args.build_dir/'polaris-last-built.json').write_text(
            json.dumps(compiled, indent=2) + '\n')
        destination = args.output_dir.resolve() / 'installed'
        run([args.meson, 'install', '-C', str(args.build_dir), '--no-rebuild',
             '--destdir', str(destination)], 'install')
        site = destination / args.install_prefix.resolve().relative_to('/') / 'lib/python3.12/site-packages'
        environment = os.environ.copy()
        environment['PYTHONPATH'] = str(site)
        manifest = args.record.with_suffix('.manifest.json')
        run([sys.executable, str(HERE/'full_build_manifest.py'), '--source-dir', str(REPO),
             '--build-dir', str(args.build_dir), '--site', str(site),
             '--output', str(manifest)], 'import', environment, Path('/tmp'))
        imported = json.loads(manifest.read_text())
        if imported['source_sha256'][SOURCE] != digest(candidate):
            raise ValueError('Installed diagnostic manifest does not match generated source')
        if imported['extension_sha256'] != compiled['extension_sha256']:
            raise ValueError('Installed diagnostic differs from the freshly compiled extension')
        record['site'] = str(site)
        record['manifest'] = str(manifest)
        record['extension_sha256'] = imported['extension_sha256']
        record['status'] = 'built'
    except BaseException as error:
        record['status'] = 'failed'
        record['failure'] = repr(error)
        raise
    finally:
        if path.read_bytes() == candidate:
            path.write_bytes(original)
        record['source_restored'] = path.read_bytes() == original
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save()
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
