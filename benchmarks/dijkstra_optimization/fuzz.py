"""Reproduce full-API Dijkstra differential checks with recorded provenance.

Build both modules with build.py first. This checks exact distance equality
and valid predecessor/source paths, without requiring identical tied paths.
"""

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import warnings


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_paths(weights, indices, result, min_only):
    import numpy as np
    from numpy.testing import assert_array_equal

    distances, predecessors = result[:2]
    n = weights.shape[0]
    assert distances.dtype == np.float64
    assert predecessors.dtype == np.int32
    if min_only:
        sources = result[2]
        assert sources.dtype == np.int32
        assert_array_equal(sources[indices], indices)
        assert_array_equal(sources[np.isinf(distances)], -9999)
    for row, (dist, pred) in enumerate(zip(distances.reshape(-1, n),
                                         predecessors.reshape(-1, n))):
        assert_array_equal(pred[np.isinf(dist)], -9999)
        for target in np.flatnonzero(np.isfinite(dist)):
            source = sources[target] if min_only else indices[row]
            assert source in indices
            assert dist[source] == 0
            assert pred[source] == -9999
            visited = set()
            node = target
            while node != source:
                assert node not in visited
                visited.add(node)
                parent = pred[node]
                assert 0 <= parent < n
                assert np.isfinite(weights[parent, node])
                assert dist[node] == dist[parent] + weights[parent, node]
                if min_only:
                    assert sources[parent] == source
                node = parent


def run_cases(baseline, candidate, seed, iterations, progress):
    import numpy as np
    from numpy.testing import assert_array_equal
    from scipy.sparse import csr_array
    from scipy.sparse.csgraph._validation import validate_graph

    rng = np.random.default_rng(seed)
    for iteration in range(iterations):
        n = int(rng.integers(1, 35))
        m = int(rng.integers(0, n * 5))
        rows = np.sort(rng.integers(n, size=m))
        cols = rng.integers(n, size=m)
        mode = iteration % 5
        if mode == 0:
            data = np.ones(m)
        elif mode == 1:
            data = np.ones(m)
            if m:
                data[-1] = np.nextafter(1., 2.)
        elif mode == 2:
            data = rng.choice([0., .25, 1., 2., np.inf, np.nan], size=m)
        elif mode == 3:
            data = rng.choice([0., np.nextafter(0., 1.), 1.,
                               np.finfo(float).max], size=m)
        else:
            data = rng.random(m) * 10
        ptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=n))]
        graph = csr_array((data, cols, ptr), shape=(n, n))
        form = iteration % 8
        if form == 1:
            graph = graph.tocsc()
        elif form == 2:
            graph = graph.tocoo()
        elif form == 3:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', RuntimeWarning)
                graph = graph.toarray()
        elif form == 4:
            graph = np.ma.masked_array(graph.toarray(),
                                       mask=rng.random((n, n)) < .4)
        elif form == 5:
            for name in ('data', 'indices', 'indptr'):
                old = getattr(graph, name)
                backing = np.empty(old.size * 2, old.dtype)
                view = backing[::2]
                view[:] = old
                view.flags.writeable = False
                setattr(graph, name, view)
        source_mode = iteration % 6
        if source_mode == 0:
            indices = None
        elif source_mode == 1:
            indices = -1
        elif source_mode == 2:
            indices = rng.integers(-n, n, size=(2, 3))
        elif source_mode == 3:
            indices = []
        elif source_mode == 4:
            indices = np.empty((2, 0), dtype=int)
        else:
            indices = np.zeros(n * 3, dtype=int)
        normalized = (np.arange(n) if indices is None
                      else np.asarray(indices, dtype=int).ravel() % n)
        for directed in [True, False]:
            validated = validate_graph(graph, directed, dense_output=False)
            edge_rows = np.repeat(np.arange(n), np.diff(validated.indptr))
            for unweighted in [True, False]:
                weights = np.full((n, n), np.inf)
                values = (np.ones(validated.nnz) if unweighted
                          else validated.data)
                finite = np.isfinite(values)
                np.minimum.at(weights,
                              (edge_rows[finite], validated.indices[finite]),
                              values[finite])
                if not directed:
                    weights = np.minimum(weights, weights.T)
                for min_only in [True, False]:
                    limit = rng.choice([0., .5, 1., 2., 3.5, np.inf, np.nan])
                    kwargs = dict(indices=indices, directed=directed,
                                  min_only=min_only, unweighted=unweighted,
                                  limit=limit)
                    progress['current_case'] = {
                        'iteration': iteration, 'kwargs': repr(kwargs),
                        'nodes': n, 'stored_entries_before_conversion': m,
                        'format_mode': form, 'weight_mode': mode,
                    }
                    expected = baseline.dijkstra(
                        graph, **kwargs, return_predecessors=True)
                    actual = candidate.dijkstra(
                        graph, **kwargs, return_predecessors=True)
                    assert_array_equal(actual[0], expected[0])
                    check_paths(weights, normalized, actual, min_only)
                    assert_array_equal(candidate.dijkstra(graph, **kwargs),
                                       expected[0])
                    progress['cases_passed'] += 1
    progress.pop('current_case', None)


def module_provenance(build_dir, variant, module, recorded):
    work = build_dir / (variant + '_source')
    binary = Path(module.__file__).resolve()
    sources = sorted(path for pattern in ('*.pyx', '*.pxi', '*.h', '*.hpp')
                     for path in work.glob(pattern))
    if not sources:
        raise RuntimeError(f'No copied build inputs found in {work}')
    provenance = {
        'module': module.__name__,
        'binary': str(binary),
        'binary_sha256': sha256(binary),
        'source_sha256': {path.name: sha256(path) for path in sources},
    }
    if ('binary_sha256' in recorded
            and recorded['binary_sha256'] != provenance['binary_sha256']):
        raise RuntimeError(f'{variant} binary differs from its build metadata')
    for name, expected in recorded.get('input_sha256', {}).items():
        copied_name = (module.__name__ + '.pyx'
                       if name == '_shortest_path.pyx' else name)
        if provenance['source_sha256'].get(copied_name) != expected:
            raise RuntimeError(f'{variant} copied input {name} changed after build')
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seed', type=int, default=20261130)
    parser.add_argument('--iterations', type=int, default=500)
    args = parser.parse_args()
    if args.iterations <= 0 or args.seed < 0:
        parser.error('iterations must be positive and seed nonnegative')
    if not __debug__:
        parser.error('run without Python -O so path assertions are enabled')
    build_dir = args.build_dir.resolve()
    output = args.output.resolve()
    build_metadata = json.loads((build_dir / 'build.json').read_text())
    os.chdir(build_dir)  # Avoid importing an unbuilt SciPy source checkout.
    sys.path.insert(0, str(build_dir))
    baseline = importlib.import_module('dijkstra_baseline')
    candidate = importlib.import_module('dijkstra_candidate')
    import numpy as np
    import scipy

    report = {
        'format_version': 1,
        'status': 'running',
        'cases_passed': 0,
        'seed': args.seed,
        'iterations': args.iterations,
        'python': sys.version,
        'numpy': np.__version__,
        'support_scipy': scipy.__version__,
        'runner_sha256': sha256(Path(__file__).resolve()),
        'baseline': module_provenance(build_dir, 'baseline', baseline,
                                      build_metadata['baseline']),
        'candidate': module_provenance(build_dir, 'candidate', candidate,
                                       build_metadata['candidate']),
        'build_metadata': build_metadata,
        'coverage': [
            'raw duplicate CSR, CSC, COO, dense, masked',
            'strided read-only data, indices, and indptr',
            'exact unit and adjacent-to-unit weights',
            'zero, NaN, infinity, subnormal, and overflow weights',
            'all, scalar, negative, multidimensional, empty, duplicate sources',
            'both directions, weighted modes, and min_only modes',
            'finite, fractional, infinite, and NaN limits',
            'exact baseline distances and valid predecessor/source paths',
        ],
    }
    start = time.monotonic()
    try:
        run_cases(baseline, candidate, args.seed, args.iterations, report)
        report['status'] = 'passed'
    except Exception:
        report['status'] = 'failed'
        report['failure'] = traceback.format_exc()
    report['elapsed_seconds'] = time.monotonic() - start
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in
                      ('status', 'cases_passed', 'seed', 'iterations',
                       'elapsed_seconds')}, indent=2))
    if report['status'] == 'failed':
        print(report['failure'], file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
