#!/usr/bin/env python3
"""Check later bounded source rows after the radix-to-binary transition."""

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    assert Path(scipy.__file__).resolve().is_relative_to(args.site.resolve())
    manifest = json.loads(args.manifest.read_text())
    binary_hash = hashlib.sha256(Path(extension.__file__).read_bytes()).hexdigest()
    assert binary_hash == manifest['extension_sha256']
    n = 513
    vertices = np.arange(n - 1, dtype=np.int32)
    graph = csr_array((np.full(n - 1, .5), (vertices, vertices + 1)), shape=(n, n))
    for attr in ('data', 'indices', 'indptr'):
        getattr(graph, attr).flags.writeable = False
    before = tuple(getattr(graph, attr).tobytes() for attr in ('data', 'indices', 'indptr'))
    distance, predecessor = dijkstra(graph, directed=True, limit=256.25,
                                     return_predecessors=True)
    expected_distance = np.full((n, n), np.inf)
    expected_predecessor = np.full((n, n), -9999, dtype=np.int32)
    for source in range(n):
        expected_distance[source, source:] = np.arange(n - source) * .5
        expected_predecessor[source, source + 1:] = np.arange(source, n - 1)
    np.testing.assert_array_equal(distance, expected_distance)
    np.testing.assert_array_equal(predecessor, expected_predecessor)
    assert before == tuple(getattr(graph, attr).tobytes() for attr in ('data', 'indices', 'indptr'))
    record = {
        'status': 'passed', 'cases_passed': 1,
        'finished_utc': datetime.now(timezone.utc).isoformat(),
        'scipy_path': scipy.__file__, 'extension_path': extension.__file__,
        'extension_sha256': binary_hash,
        'source_sha256': manifest['source_sha256']['scipy/sparse/csgraph/_shortest_path.pyx'],
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'shape': [n, n], 'limit': 256.25, 'all_pairs': True, 'directed': True,
        'oracle': 'dist[i,j]=(j-i)/2 for j>=i, infinity otherwise; pred[i,j]=j-1 for j>i, -9999 otherwise',
        'transition_argument': (
            'The positive half-weight directed chain has frontier peak one. Row0 extracts '
            'vertices0..511: vertex512 is stored at256 but is terminal because256+0.5>256.25. '
            'Unique increasing labels require rebasing; after256 actual pops the frozen '
            'header narrow trigger (peak<=4) selects binary mode at the next top/rebase. '
            'The drained first row therefore leaves later independent bounded rows using '
            'the native binary specialization. This is a source-level route argument, '
            'not extra private instrumentation.'),
        'readonly_input_preserved': True,
    }
    args.output.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
