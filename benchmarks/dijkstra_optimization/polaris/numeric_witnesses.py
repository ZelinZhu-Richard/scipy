#!/usr/bin/env python3
"""Check a full SciPy build against explicit simple-path enumeration.

For nonnegative finite additions, removing a cycle cannot increase a path's
computed label. Enumerating simple paths therefore gives an independent oracle
without reordering or regrouping additions. NaN edges never improve a label;
infinite/overflowed labels remain unreachable under the public convention.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import sys
import traceback

import numpy as np
import scipy
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra
import scipy.sparse.csgraph._shortest_path as extension


def enumerate_distances(n, rows, cols, weights, limit):
    adjacency = [[] for _ in range(n)]
    for u, v, weight in zip(rows, cols, weights):
        adjacency[u].append((v, float(weight)))
        adjacency[v].append((u, float(weight)))
    result = np.full((n, n), np.inf)
    for source in range(n):
        result[source, source] = 0

        def walk(u, value, visited):
            for v, weight in adjacency[u]:
                if v in visited:
                    continue
                candidate = value + weight
                if candidate <= limit:
                    if candidate < result[source, v]:
                        result[source, v] = candidate
                    if candidate < np.inf:
                        walk(v, candidate, visited | {v})

        walk(source, 0., {source})
    return result


def check(n, rows, cols, weights, limit):
    # Preserve duplicate edges instead of coalescing them during construction.
    order = np.argsort(rows, kind='stable')
    rows = np.asarray(rows, dtype=np.int32)[order]
    cols = np.asarray(cols, dtype=np.int32)[order]
    weights = np.asarray(weights, dtype=float)[order]
    ptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=n))].astype(np.int32)
    graph = csr_array((weights, cols, ptr), shape=(n, n))
    actual = dijkstra(graph, directed=False, limit=limit)
    expected = enumerate_distances(n, rows, cols, weights, limit)
    np.testing.assert_array_equal(actual, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    if not Path(scipy.__file__).resolve().is_relative_to(args.site.resolve()):
        raise RuntimeError(f'Incorrect full SciPy import: {scipy.__file__}')
    record = {'status': 'running', 'cases_passed': 0,
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'scipy': scipy.__version__, 'scipy_path': scipy.__file__,
              'extension': extension.__file__,
              'extension_sha256': hashlib.sha256(Path(extension.__file__).read_bytes()).hexdigest(),
              'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'oracle': 'source-order binary64 sums of all simple paths',
              'exhaustive_domain': '4 vertices, each undirected pair absent/zero/one',
              'random_seed': 20261215}
    try:
        pairs = list(itertools.combinations(range(4), 2))
        for choices in itertools.product((None, 0., 1.), repeat=len(pairs)):
            rows, cols, weights = [], [], []
            for (u, v), weight in zip(pairs, choices):
                if weight is not None:
                    # Two asymmetric alternatives exercise raw duplicate handling.
                    rows.extend((u, v))
                    cols.extend((v, u))
                    weights.extend((weight, weight + 2.))
            for limit in (0., 1., np.inf, np.nan):
                check(4, rows, cols, weights, limit)
                record['cases_passed'] += 1
        rng = np.random.default_rng(20261215)
        values = [0., -0., np.nextafter(0., 1.), .25, 1.,
                  np.nextafter(1., 2.), 1e16, np.finfo(float).max,
                  np.inf, np.nan]
        for _ in range(100):
            n = int(rng.integers(2, 7))
            count = int(rng.integers(1, n * 3))
            rows = rng.integers(n, size=count)
            cols = rng.integers(n, size=count)
            weights = rng.choice(values, size=count)
            for limit in (np.inf, 1e16, np.nextafter(1., 2.)):
                check(n, rows, cols, weights, limit)
                record['cases_passed'] += 1
        record['status'] = 'passed'
    except Exception:
        record['status'] = 'failed'
        record['failure'] = traceback.format_exc()
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))
    return 0 if record['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
