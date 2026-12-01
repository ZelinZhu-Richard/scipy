"""Export and verify the production-only Dijkstra patch against pinned SciPy.

The experiment dossier is intentionally excluded. Verification uses a temporary
Git index and does not change the user's index, checkout, or branch references.
Existing exports remain untouched until verification of all targets succeeds.
"""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

BASELINE = '9b093b82af8ffbc0ef8256af5ef57482c46e8926'
PRODUCTION_PATHS = (
    'scipy/sparse/csgraph/_shortest_path.pyx',
    'scipy/sparse/csgraph/dijkstra_radix_heap.h',
    'scipy/sparse/csgraph/tests/test_shortest_path.py',
    'benchmarks/benchmarks/sparse_csgraph_dijkstra.py',
)


def git(repo, *args, env=None):
    return subprocess.check_output(['git', '-C', str(repo), *args], env=env)


def entry(repo, ref, path):
    result = git(repo, 'ls-tree', ref, '--', path).decode().strip()
    mode, kind, rest = result.split(maxsplit=2)
    blob, actual_path = rest.split('\t', 1)
    if kind != 'blob' or actual_path != path:
        raise RuntimeError(f'Unexpected tree entry: {result}')
    contents = git(repo, 'show', f'{ref}:{path}')
    return {
        'path': path, 'mode': mode, 'git_blob': blob, 'bytes': len(contents),
        'sha256': hashlib.sha256(contents).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-ref', default=BASELINE)
    parser.add_argument('--code-ref', default='HEAD')
    parser.add_argument('--verify-ref', action='append', default=[],
                        help='Also verify application to this commit (repeatable)')
    parser.add_argument('--output-dir', type=Path,
                        default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    baseline = git(repo, 'rev-parse',
                   f'{args.baseline_ref}^{{commit}}').decode().strip()
    code = git(repo, 'rev-parse', f'{args.code_ref}^{{commit}}').decode().strip()
    dirty = subprocess.run(
        ['git', '-C', str(repo), 'diff', '--quiet', code, '--', *PRODUCTION_PATHS],
        check=False)
    if dirty.returncode != 0:
        raise RuntimeError('Commit the reviewed production files before exporting')
    paths = git(repo, 'diff', '--name-only', baseline, code,
                '--', *PRODUCTION_PATHS).decode().splitlines()
    if set(paths) != set(PRODUCTION_PATHS):
        raise RuntimeError(f'Unexpected production path set: {paths}')
    patch = git(repo, 'diff', '--binary', '--full-index', baseline, code,
                '--', *PRODUCTION_PATHS)
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    patch_path = output / 'scipy-dijkstra.patch'
    manifest_path = output / 'scipy-dijkstra.json'
    expected = [entry(repo, code, path) for path in paths]

    targets = [baseline]
    targets.extend(git(repo, 'rev-parse', f'{ref}^{{commit}}').decode().strip()
                   for ref in args.verify_ref)
    # Stage on the output filesystem so publishing each verified file uses an
    # atomic replacement. A failed target check cannot mix a new patch with an
    # earlier successful manifest or otherwise overwrite the existing pair.
    with tempfile.TemporaryDirectory(prefix='scipy-dijkstra-export-',
                                     dir=output) as staging:
        staged_patch = Path(staging) / patch_path.name
        staged_manifest = Path(staging) / manifest_path.name
        staged_patch.write_bytes(patch)
        verified = []
        for target in dict.fromkeys(targets):
            with tempfile.TemporaryDirectory(
                    prefix='scipy-dijkstra-index-') as temporary:
                env = os.environ.copy()
                env['GIT_INDEX_FILE'] = str(Path(temporary) / 'index')
                git(repo, 'read-tree', target, env=env)
                git(repo, 'apply', '--check', '--cached', str(staged_patch), env=env)
                git(repo, 'apply', '--cached', str(staged_patch), env=env)
                changed = git(repo, 'diff', '--cached', '--name-only', target,
                              env=env).decode().splitlines()
                if changed != paths:
                    raise RuntimeError(
                        f'Applied patch changes unexpected paths: {changed}')
                applied_tree = git(repo, 'write-tree', env=env).decode().strip()
                actual = [entry(repo, applied_tree, path) for path in paths]
                if actual != expected:
                    raise RuntimeError(
                        'Applied patch does not reproduce committed file bytes')
                verified.append({'base_commit': target, 'applied_tree': applied_tree,
                                 'production_files_match': True})

        manifest = {
            'baseline_commit': baseline, 'code_commit': code,
            'patch': patch_path.name, 'patch_bytes': len(patch),
            'patch_sha256': hashlib.sha256(patch).hexdigest(),
            'scope': ('Implementation, private header, regression tests, '
                      'ASV additions only'),
            'verification': ('git apply --check and apply in a temporary baseline '
                             'index; changed paths, modes, Git blobs, and SHA-256 '
                             'bytes match code commit'),
            'verified_applications': verified,
            'files': expected,
            'diff_stat': git(repo, 'diff', '--stat', baseline, code,
                             '--', *PRODUCTION_PATHS).decode(),
            'excluded': ('Benchmark dossier, historical experiments, result files, '
                         'and figures'),
        }
        staged_manifest.write_text(json.dumps(manifest, indent=2) + '\n')
        staged_patch.replace(patch_path)
        staged_manifest.replace(manifest_path)
    print(json.dumps({'patch': str(patch_path), 'manifest': str(manifest_path),
                      'patch_sha256': manifest['patch_sha256'],
                      'verified': True}, indent=2))


if __name__ == '__main__':
    main()
