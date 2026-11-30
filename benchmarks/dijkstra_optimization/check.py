"""Run checkout csgraph tests against an isolated shortest-path extension."""

import argparse
import importlib
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--variant", choices=("baseline", "candidate"),
                        default="candidate")
    parser.add_argument("--all-csgraph", action="store_true")
    args, pytest_args = parser.parse_known_args()
    sys.path.insert(0, str(args.build_dir.resolve()))
    module = importlib.import_module("dijkstra_" + args.variant)

    import scipy.sparse.csgraph as csgraph
    import scipy._lib._testutils as testutils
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
    tests = Path(__file__).resolve().parents[2] / "scipy/sparse/csgraph/tests"
    target = tests if args.all_csgraph else tests / "test_shortest_path.py"
    raise SystemExit(pytest.main([
        str(target), "--confcutdir", str(tests), "-o", "addopts=",
        "--import-mode=importlib", "-q", *pytest_args,
    ]))


if __name__ == "__main__":
    main()
