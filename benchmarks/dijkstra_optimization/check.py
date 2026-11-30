"""Run checkout csgraph tests against an isolated shortest-path extension."""

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import sys


def load_support(directory, csgraph):
    """Load verified checkout modules before the shortest-path extension."""
    import scipy

    metadata = json.loads((directory / 'support.json').read_text())
    for name, expected in metadata['output_sha256'].items():
        actual = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f'Support file {name} differs from build metadata')

    # Only this process's import paths change. No installed files are modified.
    scipy.__path__.insert(0, str(directory / 'scipy'))
    module_dir = directory / 'scipy/sparse/csgraph'
    csgraph.__path__.insert(0, str(module_dir))
    modules = [
        ('_tools', ('construct_dist_matrix', 'reconstruct_path',
                    'csgraph_from_dense', 'csgraph_to_dense',
                    'csgraph_masked_from_dense', 'csgraph_from_masked',
                    'csgraph_to_masked')),
        ('_validation', ()),
        ('_matching', ('maximum_bipartite_matching',
                       'min_weight_full_bipartite_matching')),
        ('_flow', ('maximum_flow',)),
        ('_traversal', ('breadth_first_order', 'depth_first_order',
                        'breadth_first_tree', 'depth_first_tree',
                        'connected_components')),
        ('_min_spanning_tree', ('minimum_spanning_tree',)),
        ('_reordering', ('reverse_cuthill_mckee', 'structural_rank')),
        ('_laplacian', ('laplacian',)),
    ]
    for name, exports in modules:
        full_name = 'scipy.sparse.csgraph.' + name
        paths = [directory / path for path in metadata['output_sha256']
                 if Path(path).name.startswith(name + '.')
                 and Path(path).parent == Path('scipy/sparse/csgraph')]
        if len(paths) != 1:
            raise RuntimeError(f'Expected one built support module for {name}')
        spec = importlib.util.spec_from_file_location(full_name, paths[0])
        module = importlib.util.module_from_spec(spec)
        sys.modules[full_name] = module
        spec.loader.exec_module(module)
        setattr(csgraph, name, module)
        for export in exports:
            setattr(csgraph, export, getattr(module, export))
    print(f"Using pinned csgraph support from {metadata['source_commit']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--variant", choices=("baseline", "candidate"),
                        default="candidate")
    parser.add_argument("--all-csgraph", action="store_true")
    parser.add_argument("--support-dir", type=Path,
                        help="pinned support modules produced by build_support.py")
    args, pytest_args = parser.parse_known_args()
    build_dir = args.build_dir.resolve()
    support_dir = args.support_dir.resolve() if args.support_dir else None
    os.chdir(build_dir)
    sys.path.insert(0, str(build_dir))

    import scipy.sparse.csgraph as csgraph
    import scipy._lib._testutils as testutils
    if support_dir is not None:
        load_support(support_dir, csgraph)
    module = importlib.import_module("dijkstra_" + args.variant)
    os.environ.setdefault("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    import pytest

    # SciPy 1.17 support modules predate this constant used by main's tests.
    if not hasattr(testutils, "IS_WASM"):
        testutils.IS_WASM = sys.platform in ("emscripten", "wasi")
    names = ("dijkstra", "shortest_path", "bellman_ford", "johnson",
             "floyd_warshall", "yen", "NegativeCycleError")
    for name in names:
        setattr(csgraph, name, getattr(module, name))
    sys.modules["scipy.sparse.csgraph._shortest_path"] = module
    csgraph._shortest_path = module
    tests = Path(__file__).resolve().parents[2] / "scipy/sparse/csgraph/tests"
    target = tests if args.all_csgraph else tests / "test_shortest_path.py"
    raise SystemExit(pytest.main([
        str(target), "--confcutdir", str(tests), "-o", "addopts=",
        "--import-mode=importlib", "-q", *pytest_args,
    ]))


if __name__ == "__main__":
    main()
