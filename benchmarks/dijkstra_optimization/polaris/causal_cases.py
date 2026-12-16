"""Fixed adverse neighborhoods for the four M1 causal mechanisms.

These 33 controls are additional diagnostics, not replacements for or members
of the original 24/64/88 benchmark denominators. Setup is outside timing.
"""

import numpy as np
import scipy.sparse
from scipy.sparse.csgraph import dijkstra, shortest_path


SCENARIOS = {}


def add(label, kind, n, **options):
    SCENARIOS[label] = {'kind': kind, 'n': n, 'limit': np.inf,
                        'density': .5, 'broad': False, 'repeated': False,
                        'directed': False, **options}


for n in (25_000, 50_000, 100_000, 200_000):
    add(f'cycle_n{n}_distinct', 'cycle', n)
add('cycle_n100000_repeated', 'cycle', 100_000, repeated=True)
add('cycle_n100000_broad', 'cycle', 100_000, broad=True)
for n in (50_000, 100_000, 200_000):
    add(f'chain_n{n}', 'chain', n)
add('random_tree_n100000', 'random_tree', 100_000)
for n in (25_000, 100_000):
    add(f'tree_plus_edge_n{n}', 'tree_plus_edge', n)
for n in (128, 256, 512, 1024):
    add(f'random_degree8_n{n}', 'random', n, directed=True)
for n in (256, 512):
    add(f'random_degree8_n{n}_broad', 'random', n, broad=True, directed=True)
for n in (192, 384, 768):
    add(f'positive_n{n}_density0.5_limit0.5', 'positive', n, limit=.5)
for density in (.25, .49, .51):
    add(f'positive_n384_density{density}_limit0.5', 'positive', 384,
        density=density, limit=.5)
for density in (.49, .5, .51):
    add(f'positive_n384_density{density}_unlimited', 'positive', 384, density=density)
for limit in (.25, 1.):
    add(f'positive_n384_density0.5_limit{limit}', 'positive', 384, limit=limit)
add('positive_n384_nonfinite_limit0.5', 'nonfinite', 384, limit=.5)
add('duplicates_n384_limit0.5', 'duplicates', 384, limit=.5)
add('duplicates_n384_unlimited', 'duplicates', 384)
add('zero_rich_n384_limit0.5', 'zero_rich', 384, limit=.5)
assert len(SCENARIOS) == 33


class DijkstraRegressionNeighborhood:
    params = [list(SCENARIOS)]
    param_names = ['scenario']

    def setup(self, scenario):
        config = SCENARIOS[scenario]
        kind, n = config['kind'], config['n']
        self.kind, self.n = kind, n
        self.limit_label = str(config['limit'])
        self.density = config['density']
        self.directed = config['directed']
        self.broad = config['broad']
        self.repeated = config['repeated']
        if kind in ('positive', 'duplicates', 'nonfinite', 'zero_rich'):
            rng = np.random.default_rng(92821)
            density = .015625 if kind == 'duplicates' else config['density']
            self.graph = scipy.sparse.random_array(
                (n, n), density=density, format='csr', rng=rng,
                data_sampler=lambda size: rng.uniform(.25, 1.25, size=size))
            if kind == 'duplicates':
                graph = self.graph
                self.graph = scipy.sparse.csr_array(
                    (np.repeat(graph.data, 32), np.repeat(graph.indices, 32),
                     graph.indptr * 32), shape=(n, n))
            elif kind == 'nonfinite':
                self.graph.data[::5] = np.nan
                self.graph.data[1::7] = np.inf
            elif kind == 'zero_rich':
                self.graph.data[::8] = 0
            return
        rng = np.random.default_rng(4567)
        vertices = np.arange(n, dtype=np.int32)
        if kind in ('random_tree', 'tree_plus_edge'):
            cols = vertices[1:]
            rows = rng.integers(0, cols, dtype=np.int32)
            if kind == 'tree_plus_edge':
                endpoint = (int(rows[-1]) + 1) % (n - 1)
                rows = np.r_[rows, np.int32(n - 1)]
                cols = np.r_[cols, np.int32(endpoint)]
        elif kind == 'random':
            rows = np.repeat(vertices, 8)
            cols = rng.integers(n, size=rows.size, dtype=np.int32)
        elif kind == 'cycle':
            rows, cols = vertices, (vertices + 1) % n
        else:
            rows, cols = vertices[:-1], vertices[1:]
        if config['broad']:
            data = np.exp2(rng.uniform(-500, 500, size=rows.size))
        else:
            data = rng.uniform(.25, 1, size=rows.size)
        self.graph = scipy.sparse.csr_array((data, (rows, cols)), shape=(n, n))
        self.indices = (np.zeros(16, dtype=np.int32) if config['repeated'] else
                        np.linspace(0, n - 1, 16, dtype=np.int32))

    def time_public_dijkstra(self, scenario):
        dijkstra(self.graph, directed=self.directed,
                 indices=getattr(self, 'indices', None),
                 limit=SCENARIOS[scenario]['limit'])
