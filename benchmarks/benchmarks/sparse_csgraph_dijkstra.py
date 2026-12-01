"""benchmarks for the scipy.sparse.csgraph module"""
import numpy as np
import scipy.sparse

from .common import Benchmark, safe_import, is_xslow, require_memory

with safe_import():
    from scipy.sparse.csgraph import dijkstra, shortest_path


class Dijkstra(Benchmark):
    params = [
        [30, 300, 900],
        [True, False],
        ['random', 'star']
    ]
    param_names = ['n', 'min_only', 'format']

    def setup(self, n, min_only, format):
        rng = np.random.default_rng(1234)
        if format == 'random':
            # make a random connectivity matrix
            data = scipy.sparse.rand(n, n, density=0.2, format='lil',
                                     random_state=42, dtype=np.bool_)
            data.setdiag(np.zeros(n, dtype=np.bool_))
            self.data = data
        elif format == 'star':
            rows = [0 for i in range(n - 1)] + [i + 1 for i in range(n - 1)]
            cols = [i + 1 for i in range(n - 1)] + [0 for i in range(n - 1)]
            weights = [i + 1 for i in range(n - 1)] * 2
            self.data = scipy.sparse.csr_array((weights, (rows, cols)),
                                                shape=(n, n))
        # choose some random vertices
        v = np.arange(n)
        rng.shuffle(v)
        self.indices = v[:int(n*.1)]

    def time_dijkstra_multi(self, n, min_only, format):
        dijkstra(self.data,
                 directed=False,
                 indices=self.indices,
                 min_only=min_only)


class DijkstraDensity(Benchmark):
    """
    Benchmark performance of Dijkstra, adapted from [^1]

    [^1]: https://github.com/scipy/scipy/pull/20717#issuecomment-2562795171
    """
    params = [
        [10, 100, 1000],
        [0.1, 0.3, 0.5, 0.9],
    ]
    param_names = ["n", "density"]

    def setup(self, n, density):
        if n >= 1000 and not is_xslow():
            raise NotImplementedError("skipped")

        rng = np.random.default_rng(42)
        self.graph = scipy.sparse.random_array(
            shape=(n, n),
            density=density,
            format='csr',
            rng=rng,
            data_sampler=lambda size: rng.integers(100, size=size, dtype=np.uint32),
        )


    def time_test_shortest_path(self, n, density):
        shortest_path(self.graph, method="D", directed=False)


def _sparse_graph(n, kind, weights):
    """Construct sparse graphs without allocating a dense connectivity array."""
    rng = np.random.default_rng(1234)
    vertices = np.arange(n, dtype=np.int32)
    if kind == 'random':
        # A cycle guarantees reachability; seven extra edges per vertex give
        # a broad queue frontier without increasing density with graph size.
        rows = np.repeat(vertices, 8)
        cols = rng.integers(n, size=8 * n, dtype=np.int32)
        cols[::8] = (vertices + 1) % n
    elif kind == 'grid':
        width = int(np.sqrt(n))
        horizontal = vertices[(vertices % width != width - 1)
                              & (vertices + 1 < n)]
        vertical = vertices[vertices + width < n]
        starts = np.concatenate((horizontal, vertical))
        ends = np.concatenate((horizontal + 1, vertical + width))
        rows = np.concatenate((starts, ends))
        cols = np.concatenate((ends, starts))
    elif kind == 'star':
        leaves = vertices[1:]
        rows = np.concatenate((np.zeros(n - 1, dtype=np.int32), leaves))
        cols = np.concatenate((leaves, np.zeros(n - 1, dtype=np.int32)))
    else:
        raise ValueError(f"Unknown graph kind: {kind}")

    data = rng.uniform(0.25, 1.0, size=rows.size)
    graph = scipy.sparse.csr_array((data, (rows, cols)), shape=(n, n))
    if weights == 'unit':
        # Fill after CSR construction so coalesced duplicate edges also have
        # weight one. 'unweighted' deliberately retains nonuniform data.
        graph.data.fill(1)
    return graph


class DijkstraSparse(Benchmark):
    """Large sparse workloads, including implicit and explicit unit weights."""

    params = [
        ['random', 'grid', 'star'],
        ['random', 'unit', 'unweighted'],
    ]
    param_names = ['kind', 'weights']

    def setup(self, kind, weights):
        n = 100_000
        self.graph = _sparse_graph(n, kind, weights)
        self.indices = np.linspace(0, n - 1, 16, dtype=np.int32)
        self.unweighted = weights == 'unweighted'

    def time_single_source(self, kind, weights):
        dijkstra(self.graph, indices=0, unweighted=self.unweighted)

    def time_multiple_sources(self, kind, weights):
        dijkstra(self.graph, indices=self.indices, unweighted=self.unweighted)

    def time_min_only(self, kind, weights):
        dijkstra(self.graph, indices=self.indices, unweighted=self.unweighted,
                 min_only=True)


class DijkstraLimited(Benchmark):
    """Include transpose preparation, bounded search, and path reconstruction."""

    params = [
        ['random', 'unit', 'unweighted'],
        [0, 4, np.inf],
    ]
    param_names = ['weights', 'limit']

    def setup(self, weights, limit):
        self.graph = _sparse_graph(100_000, 'grid', weights)
        self.unweighted = weights == 'unweighted'

    def time_dijkstra(self, weights, limit):
        dijkstra(self.graph, indices=50_000, directed=False,
                 unweighted=self.unweighted, limit=limit,
                 return_predecessors=True)


class DijkstraDuplicateSources(Benchmark):
    """Repeated source indices must not cause repeated adjacency scans."""

    params = [[1, 16, 256]]
    param_names = ['repeats']

    def setup(self, repeats):
        self.graph = _sparse_graph(100_000, 'star', 'random')
        self.indices = np.tile(np.array([0, 99_999], dtype=np.int32), repeats)

    def time_min_only(self, repeats):
        dijkstra(self.graph, indices=self.indices, min_only=True,
                 return_predecessors=True)


class DijkstraRepeatedSources(Benchmark):
    """Stress repeated hub indices in aggregated multi-source queries."""

    params = [['unit', 'random'], [10_000]]
    param_names = ['weights', 'repeats']

    def setup(self, weights, repeats):
        if not is_xslow():
            raise NotImplementedError("skipped")
        self.graph = _sparse_graph(100_000, 'star', weights)
        self.indices = np.tile(np.array([0, 99_999], dtype=np.int32), repeats)

    def time_min_only(self, weights, repeats):
        dijkstra(self.graph, indices=self.indices, min_only=True,
                 return_predecessors=True)


class DijkstraUnitFrontier(Benchmark):
    """Unit-weight graphs whose vertices are discovered before most scans."""

    params = [[512, 2048]]
    param_names = ['degree']

    def setup(self, degree):
        if not is_xslow():
            raise NotImplementedError("skipped")
        n = 20_000
        n_sources = 64
        # Allow for CSR construction/canonicalization and the dense output.
        require_memory(24 * n * degree + 8 * n_sources * n)
        rng = np.random.default_rng(1234)
        indices = rng.integers(n, size=n * degree, dtype=np.int32)
        indptr = np.arange(n + 1, dtype=np.int32) * degree
        data = np.ones(n * degree)
        self.graph = scipy.sparse.csr_array(
            (data, indices, indptr), shape=(n, n))
        self.graph.sum_duplicates()
        self.graph.data.fill(1)
        self.indices = np.linspace(0, n - 1, n_sources, dtype=np.int32)

    def time_multiple_sources(self, degree):
        dijkstra(self.graph, indices=self.indices, directed=True,
                 unweighted=False)


class DijkstraZeroWeightConnectivity(Benchmark):
    """All-pairs queries with connected or disconnected zero-weight edges."""

    params = [['connected', 'disconnected', 'positive']]
    param_names = ['kind']

    def setup(self, kind):
        n = 1000
        rng = np.random.default_rng(1234)
        self.graph = scipy.sparse.random_array(
            shape=(n, n), density=0.02, format='csr', rng=rng,
            data_sampler=lambda size: rng.uniform(0.25, 1, size=size))
        # Explicit zeros form an undirected spanning path. Set them after
        # constructing CSR so any random edges at those positions are replaced.
        self.graph.setdiag(0 if kind != 'positive' else 0.5, k=1)
        if kind == 'disconnected':
            self.graph[n // 2 - 1, n // 2] = 0.5

    def time_all_pairs(self, kind):
        dijkstra(self.graph, directed=False)


class DijkstraWideKeys(Benchmark):
    """Stress redistribution work and retained storage across binary64 keys."""

    params = [[100_000]]
    param_names = ['dominant_leaves']

    def setup(self, dominant_leaves):
        # Proper bit prefixes successively rebase a large cluster of equal
        # maximum-finite keys. All distances are exactly the incident weights.
        maximum = 0x7fefffffffffffff
        prefixes = sorted({maximum & ~((1 << bit) - 1)
                           for bit in range(62, 0, -1)})
        n = dominant_leaves + len(prefixes) + 1
        # Include the uncapped radix implementation's possible allocations,
        # so comparisons against it do not unexpectedly exhaust memory.
        require_memory(16 * 65 * 2 * n + 8 * 16 * n)
        bits = np.empty(n - 1, dtype=np.uint64)
        bits[:dominant_leaves] = maximum
        bits[dominant_leaves:] = prefixes
        indices = np.arange(1, n, dtype=np.int32)
        indptr = np.full(n + 1, n - 1, dtype=np.int32)
        indptr[0] = 0
        self.graph = scipy.sparse.csr_array(
            (bits.view(np.float64), indices, indptr), shape=(n, n))
        # Repeated root indices exercise queue reuse inside a single call.
        self.indices = np.zeros(16, dtype=np.int32)

    def time_single_source(self, dominant_leaves):
        dijkstra(self.graph, directed=True, indices=0)

    def time_multiple_sources(self, dominant_leaves):
        dijkstra(self.graph, directed=True, indices=self.indices)


class DijkstraForests(Benchmark):
    """Repeated undirected searches, including forest-rejection overhead."""

    params = [['chain', 'random_tree', 'disconnected', 'cycle']]
    param_names = ['kind']

    def setup(self, kind):
        n = 100_000
        require_memory(8 * 16 * n + 80 * n)
        rng = np.random.default_rng(4567)
        vertices = np.arange(n, dtype=np.int32)
        if kind == 'random_tree':
            cols = vertices[1:]
            rows = rng.integers(0, cols, dtype=np.int32)
        elif kind == 'cycle':
            rows = vertices
            cols = (vertices + 1) % n
        else:
            rows = vertices[:-1]
            if kind == 'disconnected':
                # Each source reaches only a ten-vertex component.
                rows = rows[(rows + 1) % 10 != 0]
            cols = rows + 1
        data = rng.uniform(0.25, 1.0, size=rows.size)
        self.graph = scipy.sparse.csr_array(
            (data, (rows, cols)), shape=(n, n))
        self.indices = np.linspace(0, n - 1, 16, dtype=np.int32)

    def time_multiple_sources(self, kind):
        dijkstra(self.graph, directed=False, indices=self.indices)


class DijkstraComponentPolicy(Benchmark):
    """Exercise dense-component selection and its sparse/limited controls."""

    params = [
        ['positive', 'sparser', 'disconnected', 'duplicates', 'nonfinite'],
        [0.5, np.inf],
    ]
    param_names = ['kind', 'limit']

    def setup(self, kind, limit):
        n = 384
        # Include CSR preparation, the dense output, and dense graph scratch.
        require_memory(48 * n * n)
        rng = np.random.default_rng(92821)
        if kind == 'disconnected':
            # Positive self-loops make nnz exactly n*n/2 while keeping two
            # disconnected components with no zero-cost contractions.
            blocks = [scipy.sparse.csr_array(
                rng.uniform(0.25, 1.25, size=(n // 2, n // 2)))
                for _ in range(2)]
            self.graph = scipy.sparse.block_diag(blocks, format='csr')
        else:
            density = {'sparser': 0.25, 'duplicates': 0.015625}.get(kind, 0.5)
            self.graph = scipy.sparse.random_array(
                (n, n), density=density, format='csr', rng=rng,
                data_sampler=lambda size: rng.uniform(0.25, 1.25, size=size))
            if kind == 'duplicates':
                # Preserve all 32 copies in raw CSR: their stored density is
                # one half, although the underlying simple graph is sparse.
                graph = self.graph
                self.graph = scipy.sparse.csr_array(
                    (np.repeat(graph.data, 32), np.repeat(graph.indices, 32),
                     graph.indptr * 32), shape=(n, n))
            elif kind == 'nonfinite':
                self.graph.data[::2] = np.inf
                self.graph.data[1::2] = np.nan

    def time_all_pairs(self, kind, limit):
        dijkstra(self.graph, directed=False, limit=limit)


class DijkstraIndexNormalization(Benchmark):
    """Normalize and seed long nonnegative or mixed-sign source arrays."""

    params = [['nonnegative', 'mixed']]
    param_names = ['kind']

    def setup(self, kind):
        if not is_xslow():
            raise NotImplementedError("skipped")
        count = 1_000_000
        # Include source copies, masks, and the original duplicate-seed heap.
        require_memory(64 * count)
        n = 10
        self.graph = scipy.sparse.csr_array((n, n), dtype=np.float64)
        self.indices = np.arange(count, dtype=np.int32) % n
        if kind == 'mixed':
            self.indices[::2] -= n

    def time_min_only(self, kind):
        dijkstra(self.graph, indices=self.indices, min_only=True)
