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


def run_zero_component_cases(baseline, candidate, seed, iterations, progress):
    import numpy as np
    from numpy.testing import assert_array_equal
    from scipy.sparse import csr_array
    from scipy.sparse.csgraph._validation import validate_graph

    # Separate random stream preserves the default cases and their sequence.
    rng = np.random.default_rng(np.random.SeedSequence([seed, 1]))
    for iteration in range(iterations):
        n = int(rng.integers(2, 50))
        count = int(rng.integers(1, min(n, 8) + 1))
        components = np.array_split(rng.permutation(n), count)
        rows, cols, data = [], [], []
        for component in components:
            for u, v in zip(component[:-1], component[1:]):
                if rng.integers(2):
                    u, v = v, u
                rows.append(u)
                cols.append(v)
                data.append(-0. if rng.integers(2) else 0.)
        # Parallel nonfinite/positive entries must not erase a stored zero.
        if rows and iteration % 3 == 0:
            rows.extend([rows[0]] * 3)
            cols.extend([cols[0]] * 3)
            data.extend([np.nan, np.inf, 2.5])
        active = (np.concatenate(components[:-1])
                  if count > 1 and iteration % 5 == 0 else np.arange(n))
        m = int(rng.integers(n, n * 4))
        rows.extend(rng.choice(active, size=m))
        cols.extend(rng.choice(active, size=m))
        mode = iteration % 3
        if mode == 0:
            positive = rng.uniform(.01, 10., size=m)
        elif mode == 1:
            positive = np.ldexp(rng.uniform(1., 2., size=m),
                               rng.integers(-1074, 1023, size=m))
        else:
            positive = rng.choice([.25, .5, 1., 2.5, np.nextafter(1., 0.),
                                   np.nextafter(1., 2.), np.finfo(float).max,
                                   np.nextafter(0., 1.)], size=m)
        data.extend(positive)
        order = np.argsort(rows, kind='stable')
        sorted_rows = np.asarray(rows, dtype=int)[order]
        ptr = np.r_[0, np.cumsum(np.bincount(sorted_rows, minlength=n))]
        graph = csr_array((np.asarray(data)[order],
                           np.asarray(cols, dtype=int)[order], ptr), shape=(n, n))
        if iteration % 4 == 1:
            graph = graph.tocsc()
        elif iteration % 4 == 2:
            for name in ('data', 'indices', 'indptr'):
                old = getattr(graph, name)
                backing = np.empty(old.size * 2, old.dtype)
                view = backing[::2]
                view[:] = old
                view.flags.writeable = False
                setattr(graph, name, view)
        limits = [np.inf, 0., float(rng.choice(positive)), np.nan]
        for limit in limits:
            progress['current_case'] = {
                'family': 'zero_components', 'iteration': iteration,
                'nodes': n, 'planted_components': count, 'limit': repr(limit),
                'weight_mode': mode,
            }
            kwargs = dict(directed=False, limit=limit)
            expected = baseline.dijkstra(graph, **kwargs)
            actual = candidate.dijkstra(graph, **kwargs)
            assert_array_equal(actual, expected)
            # Explicit indices bypass the component-row specialization.
            separate = candidate.dijkstra(graph, indices=np.arange(n), **kwargs)
            assert_array_equal(actual, separate)
            if not np.isnan(limit):
                for component in components:
                    for member in component[1:]:
                        assert_array_equal(actual[member], actual[component[0]])
            if np.isinf(limit):
                result = candidate.dijkstra(graph, return_predecessors=True,
                                             **kwargs)
                assert_array_equal(result[0], expected)
                validated = validate_graph(graph, False, dense_output=False)
                edge_rows = np.repeat(np.arange(n), np.diff(validated.indptr))
                finite = np.isfinite(validated.data)
                weights = np.full((n, n), np.inf)
                np.minimum.at(weights,
                              (edge_rows[finite], validated.indices[finite]),
                              validated.data[finite])
                weights = np.minimum(weights, weights.T)
                check_paths(weights, np.arange(n), result, False)
            progress['cases_passed'] += 1
            progress['zero_cases_passed'] += 1
    progress.pop('current_case', None)


def run_forest_cases(baseline, candidate, seed, iterations, progress):
    import numpy as np
    from numpy.testing import assert_array_equal
    from scipy.sparse import csr_array

    rng = np.random.default_rng(np.random.SeedSequence([seed, 2]))
    for iteration in range(iterations):
        n = int(rng.integers(2, 65))
        count = int(rng.integers(1, min(n, 6) + 1))
        components = np.array_split(rng.permutation(n), count)
        rows, cols = [], []
        edges = set()
        for component in components:
            for position in range(1, len(component)):
                u = int(component[position])
                v = int(component[rng.integers(position)])
                edges.add(tuple(sorted((u, v))))
                if rng.integers(2):
                    u, v = v, u
                rows.append(u)
                cols.append(v)
        m = len(rows)
        mode = iteration % 3
        if mode == 0:
            data = list(rng.uniform(.01, 10., size=m))
        elif mode == 1:
            data = list(np.ldexp(rng.uniform(1., 2., size=m),
                                rng.integers(-1074, 1023, size=m)))
        else:
            data = list(rng.choice([0., -0., np.nextafter(0., 1.), .25, 1.,
                                    np.nextafter(1., 2.), np.finfo(float).max],
                                   size=m))
        # Sometimes query a cycle, or leave it in an unrelated component.
        cycle_mode = iteration % 5
        cycle_added = False
        if cycle_mode < 2:
            component = components[-1]
            for i, u in enumerate(component):
                for v in component[i + 1:]:
                    if tuple(sorted((int(u), int(v)))) not in edges:
                        rows.append(int(u))
                        cols.append(int(v))
                        data.append(.75)
                        cycle_added = True
                        break
                if cycle_added:
                    break
        # Sparse storage stays within the forest dispatch bound. Parallel
        # edges, self-loops, and nonfinite bridges need not form a simple CSR.
        extra_count = int(rng.integers(0, min(n, 2 * n - len(rows)) + 1))
        for extra in range(extra_count):
            kind = extra % 3
            if kind == 0 and m:
                edge = int(rng.integers(m))
                u, v = rows[edge], cols[edge]
                if rng.integers(2):
                    u, v = v, u
                value = rng.choice([data[edge], .25, 0., np.nan, np.inf])
            elif kind == 1:
                u = v = int(rng.integers(n))
                value = rng.choice([0., 2.5, np.nan, np.inf])
            else:
                u, v = rng.integers(n, size=2)
                value = rng.choice([np.nan, np.inf])
            rows.append(u)
            cols.append(v)
            data.append(value)
        if all(value == 1. for value in data):
            rows.append(0)
            cols.append(0)
            data.append(2.5)
        order = np.argsort(rows, kind='stable')
        rows_array = np.asarray(rows, dtype=int)
        cols_array = np.asarray(cols, dtype=int)
        data_array = np.asarray(data)
        ptr = np.r_[0, np.cumsum(np.bincount(rows_array, minlength=n))]
        graph = csr_array((data_array[order], cols_array[order], ptr),
                           shape=(n, n))
        assert graph.nnz <= 2 * n
        if iteration % 3 == 1:
            graph = graph.tocsc()
        elif iteration % 3 == 2:
            for name in ('data', 'indices', 'indptr'):
                original = getattr(graph, name)
                backing = np.empty(2 * original.size, dtype=original.dtype)
                backing[::2] = original
                setattr(graph, name, backing[::2])
        before = [array.copy() for array in
                  (graph.data, graph.indices, graph.indptr)]
        for array in (graph.data, graph.indices, graph.indptr):
            array.flags.writeable = False
        pool = (np.concatenate(components[:-1])
                if cycle_mode == 0 and count > 1 else np.arange(n))
        indices = rng.choice(pool, size=(2, 3))
        if cycle_mode == 1 and cycle_added:
            indices[0, 0] = components[-1][0]
        if iteration % 4 == 1:
            indices = indices.ravel()
        elif iteration % 4 == 2:
            indices = np.repeat(indices[0, 0], 2)
        elif iteration % 4 == 3 and not (cycle_mode == 0 and count > 1):
            indices = None
        if indices is not None:
            indices = indices - n * rng.integers(2, size=indices.shape)
        normalized = (np.arange(n) if indices is None
                      else indices.ravel() % n)
        weights = np.full((n, n), np.inf)
        finite = np.isfinite(data_array)
        np.minimum.at(weights, (rows_array[finite], cols_array[finite]),
                      data_array[finite])
        limit = float(rng.choice([0., np.nextafter(0., 1.), .5, 3.25, np.nan]))
        for directed, min_only, cutoff in [
                (False, False, np.inf), (False, False, limit),
                (False, True, np.inf), (True, False, np.inf)]:
            progress['current_case'] = {
                'family': 'forests', 'iteration': iteration, 'nodes': n,
                'planted_components': count, 'cycle_added': cycle_added,
                'cycle_mode': cycle_mode, 'weight_mode': mode,
                'indices': repr(indices), 'directed': directed,
                'min_only': min_only, 'limit': repr(cutoff),
            }
            kwargs = dict(indices=indices, directed=directed,
                          min_only=min_only, limit=cutoff)
            expected = baseline.dijkstra(graph, return_predecessors=True,
                                          **kwargs)
            actual = candidate.dijkstra(graph, return_predecessors=True,
                                         **kwargs)
            assert_array_equal(actual[0], expected[0])
            check_paths(weights if directed else np.minimum(weights, weights.T),
                        normalized, actual, min_only)
            assert_array_equal(candidate.dijkstra(graph, **kwargs), expected[0])
            progress['cases_passed'] += 1
            progress['forest_cases_passed'] += 1
        for actual, original in zip(
                (graph.data, graph.indices, graph.indptr), before):
            assert_array_equal(actual, original)
            assert not actual.flags.writeable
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
    parser.add_argument('--zero-iterations', type=int, default=0,
                        help='additional planted zero-component graphs')
    parser.add_argument('--forest-iterations', type=int, default=0,
                        help='additional planted sparse forest graphs')
    args = parser.parse_args()
    if args.iterations <= 0 or args.seed < 0:
        parser.error('iterations must be positive and seed nonnegative')
    if args.zero_iterations < 0:
        parser.error('zero-iterations must be nonnegative')
    if args.forest_iterations < 0:
        parser.error('forest-iterations must be nonnegative')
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
        'zero_cases_passed': 0,
        'forest_cases_passed': 0,
        'seed': args.seed,
        'iterations': args.iterations,
        'zero_iterations': args.zero_iterations,
        'forest_iterations': args.forest_iterations,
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
        if args.zero_iterations:
            report['coverage'].extend([
                'planted interleaved zero components and isolated components',
                'continuous and broad-exponent positive bridge weights',
                'parallel zero, nonfinite, and positive entries',
                'exact all-pairs, explicit-index, and baseline comparisons',
            ])
            run_zero_component_cases(baseline, candidate, args.seed,
                                     args.zero_iterations, report)
        if args.forest_iterations:
            report['coverage'].extend([
                'sparse forests with same-component and different-component queries',
                'queried cycles and unrelated disconnected cycles',
                'asymmetric parallel edges, self-loops, and nonfinite bridges',
                'source-order floating sums with subnormal and overflow edges',
            ])
            run_forest_cases(baseline, candidate, args.seed,
                             args.forest_iterations, report)
        report['status'] = 'passed'
    except Exception:
        report['status'] = 'failed'
        report['failure'] = traceback.format_exc()
    report['elapsed_seconds'] = time.monotonic() - start
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in
                      ('status', 'cases_passed', 'zero_cases_passed',
                       'forest_cases_passed', 'seed', 'iterations',
                       'zero_iterations', 'forest_iterations',
                       'elapsed_seconds')},
                     indent=2))
    if report['status'] == 'failed':
        print(report['failure'], file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
