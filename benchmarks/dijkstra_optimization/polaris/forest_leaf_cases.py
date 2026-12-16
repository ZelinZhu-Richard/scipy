"""Four prospectively added H1 leaf-dispatch controls, outside original 33."""

import numpy as np
import scipy.sparse
from scipy.sparse.csgraph import dijkstra, shortest_path

SCENARIOS = ('symmetric_tree', 'symmetric_star', 'duplicate_leaves', 'self_loop_neighbors')


class DijkstraForestLeafControls:
    params = [list(SCENARIOS)]
    param_names = ['scenario']

    def setup(self, scenario):
        n = 100_000
        rng = np.random.default_rng(13579)
        cols = np.arange(1, n, dtype=np.int32)
        if scenario == 'symmetric_star':
            rows = np.zeros(n - 1, dtype=np.int32)
        else:
            rows = rng.integers(0, cols, dtype=np.int32)
        data = rng.uniform(.25, 1., n - 1)
        if scenario.startswith('symmetric'):
            rows, cols = np.r_[rows, cols], np.r_[cols, rows]
            data = np.r_[data, data]
        elif scenario == 'duplicate_leaves':
            rows, cols, data = np.repeat(rows, 2), np.repeat(cols, 2), np.repeat(data, 2)
        else:
            rows = np.r_[np.int32(0), rows]
            cols = np.r_[np.int32(0), cols]
            data = np.r_[.75, data]
        order = np.argsort(rows, kind='stable')
        indptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=n))].astype(np.int32)
        self.graph = scipy.sparse.csr_array((data[order], cols[order], indptr), shape=(n, n))
        self.indices = np.linspace(0, n - 1, 16, dtype=np.int32)
        self.scenario = scenario

    def time_public_dijkstra(self, scenario):
        dijkstra(self.graph, directed=False, indices=self.indices)
