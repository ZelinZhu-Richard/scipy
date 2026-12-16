#!/usr/bin/env python3
"""Independent binary64 simple-path checks for bounded-label pruning."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
import scipy
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra
import scipy.sparse.csgraph._shortest_path as extension


def fixtures():
    tiny = np.nextafter(0., 1.)
    largest = np.finfo(float).max
    return [
        ('absorbed_positive', 3, [(0, 1, 1.), (1, 2, 2.**-53)], 1.),
        ('later_improvement', 4, [(0, 1, .8), (0, 2, .3), (2, 1, .3), (1, 3, .3)], 1.),
        ('zero', 4, [(0, 1, .8), (1, 2, 0.), (2, 3, .2)], 1.),
        ('nonfinite', 4, [(0, 1, .3), (1, 2, np.nan), (1, 2, .3), (2, 3, np.inf), (1, 3, .3)], .6),
        ('subnormal', 4, [(0, 1, tiny), (1, 2, tiny), (2, 3, tiny)], 2 * tiny),
        ('overflow', 3, [(0, 1, largest), (1, 2, largest)], largest),
        ('nextafter', 4, [(0, 1, .25), (1, 2, np.nextafter(.25, np.inf)), (2, 3, .25)], .5),
        ('all_nonfinite', 3, [(0, 1, np.nan), (1, 2, np.inf)], 1.),
    ]


def run_checks():
    count = 0
    for name, n, edges, cutoff in fixtures():
        for directed in (False, True):
            for limit in (0., np.nextafter(cutoff, 0.), cutoff,
                          np.nextafter(cutoff, np.inf), np.inf, np.nan):
                edges = sorted(edges, key=lambda e: e[0])
                rows, cols, weights = map(np.asarray, zip(*edges))
                indptr = np.r_[0, np.cumsum(np.bincount(rows.astype(int), minlength=n))].astype(np.int32)
                graph = csr_array((weights, cols.astype(np.int32), indptr), shape=(n, n))
                for attr in ('data', 'indices', 'indptr'):
                    values = getattr(graph, attr)
                    backing = np.empty(values.size * 2, dtype=values.dtype)
                    backing[::2] = values
                    view = backing[::2]
                    view.flags.writeable = False
                    setattr(graph, attr, view)
                before = tuple(getattr(graph, a).tobytes() for a in ('data', 'indices', 'indptr'))
                adj = [[] for _ in range(n)]
                for u, v, w in edges:
                    adj[u].append((v, float(w)))
                    if not directed:
                        adj[v].append((u, float(w)))
                expected = np.full((n, n), np.inf)
                for source in range(n):
                    expected[source, source] = 0
                    stack = [(source, 0., {source})]
                    while stack:
                        u, value, visited = stack.pop()
                        for v, weight in adj[u]:
                            candidate = value + weight
                            if v not in visited and candidate <= limit and candidate < np.inf:
                                expected[source, v] = min(expected[source, v], candidate)
                                stack.append((v, candidate, visited | {v}))
                for predecessors in (False, True):
                    result = dijkstra(graph, directed=directed, limit=limit,
                                      return_predecessors=predecessors)
                    dist = result[0] if predecessors else result
                    np.testing.assert_array_equal(dist, expected, err_msg=f'{name}/{directed}/{limit}')
                    if predecessors:
                        pred = result[1]
                        for source in range(n):
                            for target in range(n):
                                if source == target or not np.isfinite(dist[source, target]):
                                    assert pred[source, target] == -9999
                                    continue
                                path = [target]
                                while path[-1] != source:
                                    path.append(int(pred[source, path[-1]]))
                                    assert 0 <= path[-1] < n and len(path) <= n
                                value = 0.
                                for u, v in zip(path[:0:-1], path[-2::-1]):
                                    value += min(w for x, w in adj[u] if x == v and not np.isnan(w))
                                assert value == dist[source, target]
                    assert before == tuple(getattr(graph, a).tobytes() for a in ('data', 'indices', 'indptr'))
                    count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    assert Path(scipy.__file__).resolve().is_relative_to(args.site.resolve())
    count = run_checks()
    record = {'status': 'passed', 'cases_passed': count,
              'finished_utc': datetime.now(timezone.utc).isoformat(),
              'scipy_path': scipy.__file__, 'extension': extension.__file__,
              'extension_sha256': hashlib.sha256(Path(extension.__file__).read_bytes()).hexdigest(),
              'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'oracle': 'enumerated source-order binary64 simple paths',
              'readonly_strided_inputs_unchanged': True}
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
