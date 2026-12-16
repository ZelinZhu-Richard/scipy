from contextlib import nullcontext
from io import StringIO
import warnings
import numpy as np
from numpy.testing import assert_array_almost_equal, assert_array_equal, assert_allclose
from pytest import raises as assert_raises
from scipy.sparse.csgraph import (shortest_path, dijkstra, johnson,
                                  bellman_ford, construct_dist_matrix, yen,
                                  NegativeCycleError)
import scipy.sparse
from scipy.io import mmread
import pytest

from scipy._lib._testutils import IS_WASM

directed_G = np.array([[0, 3, 3, 0, 0],
                       [0, 0, 0, 2, 4],
                       [0, 0, 0, 0, 0],
                       [1, 0, 0, 0, 0],
                       [2, 0, 0, 2, 0]], dtype=float)

# Undirected version of directed_G
undirected_G = np.array([[0, 3, 3, 1, 2],
                         [3, 0, 0, 2, 4],
                         [3, 0, 0, 0, 0],
                         [1, 2, 0, 0, 2],
                         [2, 4, 0, 2, 0]], dtype=float)

unweighted_G = (directed_G > 0).astype(float)

# Correct shortest path lengths for directed_G and undirected_G
directed_SP = [[0, 3, 3, 5, 7],
               [3, 0, 6, 2, 4],
               [np.inf, np.inf, 0, np.inf, np.inf],
               [1, 4, 4, 0, 8],
               [2, 5, 5, 2, 0]]

directed_2SP_0_to_3 = [[-9999, 0, -9999, 1, -9999],
                       [-9999, 0, -9999, 4, 1]]

undirected_SP = np.array([[0, 3, 3, 1, 2],
                          [3, 0, 6, 2, 4],
                          [3, 6, 0, 4, 5],
                          [1, 2, 4, 0, 2],
                          [2, 4, 5, 2, 0]], dtype=float)

undirected_SP_limit_2 = np.array([[0, np.inf, np.inf, 1, 2],
                                  [np.inf, 0, np.inf, 2, np.inf],
                                  [np.inf, np.inf, 0, np.inf, np.inf],
                                  [1, 2, np.inf, 0, 2],
                                  [2, np.inf, np.inf, 2, 0]], dtype=float)

undirected_SP_limit_0 = np.ones((5, 5), dtype=float) - np.eye(5)
undirected_SP_limit_0[undirected_SP_limit_0 > 0] = np.inf

# Correct predecessors for directed_G and undirected_G
directed_pred = np.array([[-9999, 0, 0, 1, 1],
                          [3, -9999, 0, 1, 1],
                          [-9999, -9999, -9999, -9999, -9999],
                          [3, 0, 0, -9999, 1],
                          [4, 0, 0, 4, -9999]], dtype=float)

undirected_pred = np.array([[-9999, 0, 0, 0, 0],
                            [1, -9999, 0, 1, 1],
                            [2, 0, -9999, 0, 0],
                            [3, 3, 0, -9999, 3],
                            [4, 4, 0, 4, -9999]], dtype=float)

# Other graphs
directed_sparse_zero_G = scipy.sparse.csr_array(
    (
        [0, 1, 2, 3, 1],
        ([0, 1, 2, 3, 4], [1, 2, 0, 4, 3]),
    ),
    shape=(5, 5),
)

directed_sparse_zero_SP = [[0, 0, 1, np.inf, np.inf],
                      [3, 0, 1, np.inf, np.inf],
                      [2, 2, 0, np.inf, np.inf],
                      [np.inf, np.inf, np.inf, 0, 3],
                      [np.inf, np.inf, np.inf, 1, 0]]

undirected_sparse_zero_G = scipy.sparse.csr_array(
    (
        [0, 0, 1, 1, 2, 2, 1, 1],
        ([0, 1, 1, 2, 2, 0, 3, 4], [1, 0, 2, 1, 0, 2, 4, 3])
    ),
    shape=(5, 5),
)

undirected_sparse_zero_SP = [[0, 0, 1, np.inf, np.inf],
                        [0, 0, 1, np.inf, np.inf],
                        [1, 1, 0, np.inf, np.inf],
                        [np.inf, np.inf, np.inf, 0, 1],
                        [np.inf, np.inf, np.inf, 1, 0]]

directed_negative_weighted_G = np.array([[0, 0, 0],
                                         [-1, 0, 0],
                                         [0, -1, 0]], dtype=float)

directed_negative_weighted_SP = np.array([[0, np.inf, np.inf],
                                          [-1, 0, np.inf],
                                          [-2, -1, 0]], dtype=float)

methods = ['auto', 'FW', 'D', 'BF', 'J']


def test_dijkstra_limit():
    limits = [0, 2, np.inf]
    results = [undirected_SP_limit_0,
               undirected_SP_limit_2,
               undirected_SP]

    def check(limit, result):
        SP = dijkstra(undirected_G, directed=False, limit=limit)
        assert_array_almost_equal(SP, result)

    for limit, result in zip(limits, results):
        check(limit, result)


def test_directed():
    def check(method):
        SP = shortest_path(directed_G, method=method, directed=True,
                           overwrite=False)
        assert_array_almost_equal(SP, directed_SP)

    for method in methods:
        check(method)


def test_undirected():
    def check(method, directed_in):
        if directed_in:
            SP1 = shortest_path(directed_G, method=method, directed=False,
                                overwrite=False)
            assert_array_almost_equal(SP1, undirected_SP)
        else:
            SP2 = shortest_path(undirected_G, method=method, directed=True,
                                overwrite=False)
            assert_array_almost_equal(SP2, undirected_SP)

    for method in methods:
        for directed_in in (True, False):
            check(method, directed_in)


def test_directed_sparse_zero():
    # test directed sparse graph with zero-weight edge and two connected components
    def check(method):
        SP = shortest_path(directed_sparse_zero_G, method=method, directed=True,
                           overwrite=False)
        assert_array_almost_equal(SP, directed_sparse_zero_SP)

    for method in methods:
        check(method)


def test_undirected_sparse_zero():
    def check(method, directed_in):
        if directed_in:
            SP1 = shortest_path(directed_sparse_zero_G, method=method, directed=False,
                                overwrite=False)
            assert_array_almost_equal(SP1, undirected_sparse_zero_SP)
        else:
            SP2 = shortest_path(undirected_sparse_zero_G, method=method, directed=True,
                                overwrite=False)
            assert_array_almost_equal(SP2, undirected_sparse_zero_SP)

    for method in methods:
        for directed_in in (True, False):
            check(method, directed_in)


@pytest.mark.parametrize('directed, SP_ans',
                         ((True, directed_SP),
                          (False, undirected_SP)))
@pytest.mark.parametrize('indices', ([0, 2, 4], [0, 4], [3, 4], [0, 0]))
def test_dijkstra_indices_min_only(directed, SP_ans, indices):
    SP_ans = np.array(SP_ans)
    indices = np.array(indices, dtype=np.int64)
    min_ind_ans = indices[np.argmin(SP_ans[indices, :], axis=0)]
    min_d_ans = np.zeros(SP_ans.shape[0], SP_ans.dtype)
    for k in range(SP_ans.shape[0]):
        min_d_ans[k] = SP_ans[min_ind_ans[k], k]
    min_ind_ans[np.isinf(min_d_ans)] = -9999

    SP, pred, sources = dijkstra(directed_G,
                                 directed=directed,
                                 indices=indices,
                                 min_only=True,
                                 return_predecessors=True)
    assert_array_almost_equal(SP, min_d_ans)
    assert_array_equal(min_ind_ans, sources)
    SP = dijkstra(directed_G,
                  directed=directed,
                  indices=indices,
                  min_only=True,
                  return_predecessors=False)
    assert_array_almost_equal(SP, min_d_ans)


@pytest.mark.parametrize('n', (10, 100, 1000))
def test_dijkstra_min_only_random(n):
    rng = np.random.default_rng(7345782358920239234)
    data = scipy.sparse.random_array((n, n), density=0.5, format='lil',
                                     rng=rng, dtype=np.float64)
    data.setdiag(np.zeros(n, dtype=np.bool_))
    # choose some random vertices
    v = np.arange(n)
    rng.shuffle(v)
    indices = v[:int(n*.1)]
    ds, pred, sources = dijkstra(data,
                                 directed=True,
                                 indices=indices,
                                 min_only=True,
                                 return_predecessors=True)
    for k in range(n):
        p = pred[k]
        s = sources[k]
        while p != -9999:
            assert sources[p] == s
            p = pred[p]


@pytest.mark.parametrize('n', (10, 100))
@pytest.mark.parametrize("method", ['FW', 'J', 'BF'])
@pytest.mark.parametrize('directed', (True, False))
def test_star_graph(n, method, directed):
    # Build the star graph
    star_arr = np.zeros((n, n), dtype=float)
    star_center_idx = 0
    star_arr[star_center_idx, :] = star_arr[:, star_center_idx] = range(n)
    G = scipy.sparse.csr_array(star_arr, shape=(n, n))
    # Build the distances matrix
    SP_solution = np.zeros((n, n), dtype=float)
    SP_solution[:] = star_arr[star_center_idx]
    for idx in range(1, n):
        SP_solution[idx] += star_arr[idx, star_center_idx]
    np.fill_diagonal(SP_solution, 0)

    SP = shortest_path(G, method=method, directed=directed)
    assert_allclose(
        SP_solution, SP
    )


def test_dijkstra_random():
    # reproduces the hang observed in gh-17782
    n = 10
    indices = [0, 4, 4, 5, 7, 9, 0, 6, 2, 3, 7, 9, 1, 2, 9, 2, 5, 6]
    indptr = [0, 0, 2, 5, 6, 7, 8, 12, 15, 18, 18]
    data = [0.33629, 0.40458, 0.47493, 0.42757, 0.11497, 0.91653, 0.69084,
            0.64979, 0.62555, 0.743, 0.01724, 0.99945, 0.31095, 0.15557,
            0.02439, 0.65814, 0.23478, 0.24072]
    graph = scipy.sparse.csr_array((data, indices, indptr), shape=(n, n))
    dijkstra(graph, directed=True, return_predecessors=True)


def test_gh_17782_segfault():
    text = """%%MatrixMarket matrix coordinate real general
                84 84 22
                2 1 4.699999809265137e+00
                6 14 1.199999973177910e-01
                9 6 1.199999973177910e-01
                10 16 2.012000083923340e+01
                11 10 1.422000026702881e+01
                12 1 9.645999908447266e+01
                13 18 2.012000083923340e+01
                14 13 4.679999828338623e+00
                15 11 1.199999973177910e-01
                16 12 1.199999973177910e-01
                18 15 1.199999973177910e-01
                32 2 2.299999952316284e+00
                33 20 6.000000000000000e+00
                33 32 5.000000000000000e+00
                36 9 3.720000028610229e+00
                36 37 3.720000028610229e+00
                36 38 3.720000028610229e+00
                37 44 8.159999847412109e+00
                38 32 7.903999328613281e+01
                43 20 2.400000000000000e+01
                43 33 4.000000000000000e+00
                44 43 6.028000259399414e+01
    """
    if IS_WASM:
        from threadpoolctl import threadpool_limits
        read_ctx = threadpool_limits(limits=1)
    else:
        read_ctx = nullcontext()
    with read_ctx:
        data = mmread(StringIO(text), spmatrix=False)
    dijkstra(data, directed=True, return_predecessors=True)


def test_shortest_path_indices():
    indices = np.arange(4)

    def check(func, indshape):
        outshape = indshape + (5,)
        SP = func(directed_G, directed=False,
                  indices=indices.reshape(indshape))
        assert_array_almost_equal(SP, undirected_SP[indices].reshape(outshape))

    for indshape in [(4,), (4, 1), (2, 2)]:
        for func in (dijkstra, bellman_ford, johnson, shortest_path):
            check(func, indshape)

    assert_raises(ValueError, shortest_path, directed_G, method='FW',
                  indices=indices)


def test_predecessors():
    SP_res = {True: directed_SP,
              False: undirected_SP}
    pred_res = {True: directed_pred,
                False: undirected_pred}

    def check(method, directed):
        SP, pred = shortest_path(directed_G, method, directed=directed,
                                 overwrite=False,
                                 return_predecessors=True)
        assert_array_almost_equal(SP, SP_res[directed])
        assert_array_almost_equal(pred, pred_res[directed])

    for method in methods:
        for directed in (True, False):
            check(method, directed)


def test_construct_shortest_path():
    def check(method, directed):
        SP1, pred = shortest_path(directed_G,
                                  directed=directed,
                                  overwrite=False,
                                  return_predecessors=True)
        SP2 = construct_dist_matrix(directed_G, pred, directed=directed)
        assert_array_almost_equal(SP1, SP2)

    for method in methods:
        for directed in (True, False):
            check(method, directed)


@pytest.mark.parametrize("directed", [True, False])
def test_construct_dist_matrix_input_unchanged(directed):
    graph = np.array([[0, 3, 0], [0, 0, 2], [1, 0, 0]], dtype=float)
    expected = graph.copy()
    _, pred = shortest_path(graph, directed=directed, return_predecessors=True)
    construct_dist_matrix(graph, pred, directed=directed)
    assert_array_equal(graph, expected)


@pytest.mark.parametrize("directed", [True, False])
def test_construct_dist_matrix_predecessors_error(directed):
    SP1, pred = shortest_path(directed_G,
                                directed=directed,
                                overwrite=False,
                                return_predecessors=True)
    assert_raises(TypeError, construct_dist_matrix,
                  directed_G, pred.astype(np.int64), directed)


def test_unweighted_path():
    def check(method, directed):
        SP1 = shortest_path(directed_G,
                            directed=directed,
                            overwrite=False,
                            unweighted=True)
        SP2 = shortest_path(unweighted_G,
                            directed=directed,
                            overwrite=False,
                            unweighted=False)
        assert_array_almost_equal(SP1, SP2)

    for method in methods:
        for directed in (True, False):
            check(method, directed)


def test_negative_cycles():
    # create a small graph with a negative cycle
    graph = np.ones([5, 5])
    graph.flat[::6] = 0
    graph[1, 2] = -2

    def check(method, directed):
        assert_raises(NegativeCycleError, shortest_path, graph, method,
                      directed)

    for directed in (True, False):
        for method in ['FW', 'J', 'BF']:
            check(method, directed)

        assert_raises(NegativeCycleError, yen, graph, 0, 1, 1,
                      directed=directed)


@pytest.mark.parametrize("method", ['FW', 'J', 'BF'])
def test_negative_weights(method):
    SP = shortest_path(directed_negative_weighted_G, method, directed=True)
    assert_allclose(SP, directed_negative_weighted_SP, atol=1e-10)


def test_masked_input():
    np.ma.masked_equal(directed_G, 0)

    def check(method):
        SP = shortest_path(directed_G, method=method, directed=True,
                           overwrite=False)
        assert_array_almost_equal(SP, directed_SP)

    for method in methods:
        check(method)


def test_overwrite():
    G = np.array([[0, 3, 3, 1, 2],
                  [3, 0, 0, 2, 4],
                  [3, 0, 0, 0, 0],
                  [1, 2, 0, 0, 2],
                  [2, 4, 0, 2, 0]], dtype=float)
    foo = G.copy()
    shortest_path(foo, overwrite=False)
    assert_array_equal(foo, G)


@pytest.mark.parametrize('method', methods)
def test_buffer(method):
    # Smoke test that sparse matrices with read-only buffers (e.g., those from
    # joblib workers) do not cause::
    #
    #     ValueError: buffer source array is read-only
    #
    G = scipy.sparse.csr_array([[1.]])
    G.data.flags['WRITEABLE'] = False
    shortest_path(G, method=method)


def test_NaN_warnings():
    with warnings.catch_warnings(record=True) as record:
        shortest_path(np.array([[0, 1], [np.nan, 0]]))
    for r in record:
        assert r.category is not RuntimeWarning


def test_sparse_matrices():
    # Test that using lil,csr and csc sparse matrix do not cause error
    G_dense = np.array([[0, 3, 0, 0, 0],
                        [0, 0, -1, 0, 0],
                        [0, 0, 0, 2, 0],
                        [0, 0, 0, 0, 4],
                        [0, 0, 0, 0, 0]], dtype=float)
    SP = shortest_path(G_dense)
    G_csr = scipy.sparse.csr_array(G_dense)
    G_csc = scipy.sparse.csc_array(G_dense)
    G_lil = scipy.sparse.lil_array(G_dense)
    assert_array_almost_equal(SP, shortest_path(G_csr))
    assert_array_almost_equal(SP, shortest_path(G_csc))
    assert_array_almost_equal(SP, shortest_path(G_lil))


def test_yen_directed():
    distances, predecessors = yen(
                            directed_G,
                            source=0,
                            sink=3,
                            K=2,
                            return_predecessors=True
                        )
    assert_allclose(distances, [5., 9.])
    assert_allclose(predecessors, directed_2SP_0_to_3)


def test_yen_dense():
    dense_undirected_G = np.array([
                       [0, 3, 3, 1, 2],
                       [3, 0, 7, 6, 5],
                       [3, 7, 0, 4, 0],
                       [1, 6, 4, 0, 2],
                       [2, 5, 0, 2, 0]], dtype=float)
    distances = yen(
                dense_undirected_G,
                source=0,
                sink=4,
                K=5,
                directed=False,
            )
    assert_allclose(distances, [2., 3., 8., 9., 11.])


def test_yen_undirected():
    distances = yen(
        undirected_G,
        source=0,
        sink=3,
        K=4,
        directed=False,
    )
    assert_allclose(distances, [1., 4., 5., 8.])


def test_yen_unweighted():
    # Ask for more paths than there are, verify only the available paths are returned
    distances, predecessors = yen(
        directed_G,
        source=0,
        sink=3,
        K=4,
        unweighted=True,
        return_predecessors=True,
    )
    assert_allclose(distances, [2., 3.])
    assert_allclose(predecessors, directed_2SP_0_to_3)


def test_yen_no_paths():
    distances = yen(
        directed_G,
        source=2,
        sink=3,
        K=1,
    )
    assert distances.size == 0


def test_yen_negative_weights():
    distances = yen(
        directed_negative_weighted_G,
        source=2,
        sink=0,
        K=1,
    )
    assert_allclose(distances, [-2.])


@pytest.mark.parametrize('source, sink', [(0, -1), (10000, 1), (2, 6)])
def test_yen_source_sink_validation(source, sink):
    # directed_G has shape (6, 6)
    with pytest.raises(ValueError, match="must have 0 <="):
        yen(directed_G, source, sink, 2)


@pytest.mark.parametrize("min_only", (True, False))
@pytest.mark.parametrize("directed", (True, False))
@pytest.mark.parametrize("return_predecessors", (True, False))
@pytest.mark.parametrize("index_dtype", (np.int32, np.int64))
@pytest.mark.parametrize("indices", (None, [1]))
def test_20904(min_only, directed, return_predecessors, index_dtype, indices):
    """Test two failures from gh-20904: int32 and indices-as-None."""
    adj_mat = scipy.sparse.eye_array(4, format="csr")
    adj_mat = scipy.sparse.csr_array(
        (
            adj_mat.data,
            adj_mat.indices.astype(index_dtype),
            adj_mat.indptr.astype(index_dtype),
        ),
    )
    dijkstra(
        adj_mat,
        directed,
        indices=indices,
        min_only=min_only,
        return_predecessors=return_predecessors,
    )


def _check_dijkstra_paths(weights, indices, result, min_only):
    """Check paths without requiring a particular choice between tied paths."""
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


@pytest.mark.parametrize('directed', [True, False])
@pytest.mark.parametrize('min_only', [True, False])
@pytest.mark.parametrize('limit', [0, 0.9, 1, 2.5, np.inf, np.nan])
def test_dijkstra_unweighted_sparse_structure(directed, min_only, limit):
    # Stored zeros and nonfinite weights are edges for unweighted CSR input.
    # Include unsorted/duplicate edges, self-loops and disconnected components.
    graph = scipy.sparse.csr_array(
        ([np.nan, 0, 3, 1, np.inf, 0, 0, 5, 4, 3, 0],
         [2, 1, 2, 0, 3, 2, 4, 4, 5, 3, 7],
         [0, 4, 5, 6, 8, 9, 10, 11, 11]), shape=(8, 8)
    )
    original = [a.copy() for a in (graph.data, graph.indices, graph.indptr)]
    indices = np.array([0, 3, 0], dtype=np.int32)
    unit_graph = graph.copy()
    unit_graph.data.fill(1)
    expected = shortest_path(unit_graph, method='FW', directed=directed)
    expected = expected[indices]
    expected = np.where(expected <= limit, expected, np.inf)
    expected[np.arange(len(indices)), indices] = 0
    if min_only:
        expected = expected.min(axis=0)

    result = dijkstra(graph, directed=directed, indices=indices,
                      unweighted=True, min_only=min_only, limit=limit,
                      return_predecessors=True)
    assert_array_equal(result[0], expected)
    assert_array_equal(
        dijkstra(graph, directed=directed, indices=indices, unweighted=True,
                 min_only=min_only, limit=limit), expected
    )
    weights = np.where(unit_graph.toarray() != 0, 1., np.inf)
    if not directed:
        weights = np.minimum(weights, weights.T)
    _check_dijkstra_paths(weights, indices, result, min_only)
    for actual, before in zip((graph.data, graph.indices, graph.indptr), original):
        assert_array_equal(actual, before)


@pytest.mark.parametrize('directed', [True, False])
@pytest.mark.parametrize('min_only', [True, False])
@pytest.mark.parametrize('limit', [0, 2.5, np.inf])
def test_dijkstra_weighted_duplicate_edges(directed, min_only, limit):
    # Direct CSR construction preserves parallel edges and their ordering.
    # Exact binary fractions allow an exact comparison with Bellman-Ford.
    rng = np.random.default_rng(912843)
    n = 31
    rows = np.sort(rng.integers(n - 1, size=160))
    cols = rng.integers(n - 1, size=160)
    data = rng.choice([0., 0.25, 1., 2., 5.], size=160)
    indptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=n))]
    graph = scipy.sparse.csr_array((data, cols, indptr), shape=(n, n))
    indices = np.array([0, 7, 0], dtype=np.int32)
    expected = bellman_ford(graph, directed=directed, indices=indices)
    expected[expected > limit] = np.inf
    if min_only:
        expected = expected.min(axis=0)
    result = dijkstra(graph, directed=directed, indices=indices, limit=limit,
                      min_only=min_only, return_predecessors=True)
    assert_array_equal(result[0], expected)
    assert_array_equal(
        dijkstra(graph, directed=directed, indices=indices, limit=limit,
                 min_only=min_only), expected
    )
    weights = np.full((n, n), np.inf)
    np.minimum.at(weights, (rows, cols), data)
    if not directed:
        weights = np.minimum(weights, weights.T)
    _check_dijkstra_paths(weights, indices, result, min_only)


@pytest.mark.parametrize('unweighted', [True, False])
@pytest.mark.parametrize('min_only', [True, False])
@pytest.mark.parametrize('indices', [-1, [[0, -1], [0, 1]], [],
                                   np.empty((2, 0), dtype=int)])
def test_dijkstra_index_shapes(unweighted, min_only, indices):
    graph = scipy.sparse.csr_array([[0., 2., 0.],
                                    [0., 0., 3.],
                                    [0., 0., 0.]])
    index_array = np.asarray(indices, dtype=int)
    flat_indices = index_array.ravel() % graph.shape[0]
    result = dijkstra(graph, indices=indices, min_only=min_only,
                      unweighted=unweighted, return_predecessors=True)
    expected_shape = (3,) if min_only else index_array.shape + (3,)
    assert all(array.shape == expected_shape for array in result)
    expected = shortest_path(graph, method='FW', unweighted=unweighted)
    expected = expected[flat_indices]
    if min_only:
        expected = (expected.min(axis=0) if len(flat_indices)
                    else np.full(3, np.inf))
    else:
        expected = expected.reshape(expected_shape)
    assert_array_equal(result[0], expected)
    if not len(flat_indices):
        for array in result[1:]:
            assert_array_equal(array, np.full(expected_shape, -9999))


@pytest.mark.parametrize('unweighted', [True, False])
@pytest.mark.parametrize('directed', [True, False])
def test_dijkstra_strided_readonly_csr(unweighted, directed):
    graph = scipy.sparse.csr_array(directed_G)
    expected = dijkstra(graph, directed=directed, unweighted=unweighted,
                        indices=[0, 2], return_predecessors=True)
    # Each CSR buffer can be both noncontiguous and read-only.
    for name in ('data', 'indices', 'indptr'):
        original = getattr(graph, name)
        backing = np.empty(original.size * 2, dtype=original.dtype)
        buffer = backing[::2]
        buffer[:] = original
        buffer.flags.writeable = False
        setattr(graph, name, buffer)
    actual = dijkstra(graph, directed=directed, unweighted=unweighted,
                      indices=[0, 2], return_predecessors=True)
    for actual_array, expected_array in zip(actual, expected):
        assert_array_equal(actual_array, expected_array)


@pytest.mark.parametrize('unweighted', [True, False])
@pytest.mark.parametrize('min_only', [True, False])
@pytest.mark.parametrize('directed', [True, False])
def test_dijkstra_empty_graph(unweighted, min_only, directed):
    graph = scipy.sparse.csr_array((0, 0))
    result = dijkstra(graph, unweighted=unweighted, directed=directed,
                      min_only=min_only, return_predecessors=True)
    expected_shape = (0,) if min_only else (0, 0)
    assert all(array.shape == expected_shape for array in result)


@pytest.mark.parametrize('unweighted', [True, False])
@pytest.mark.parametrize('weight', [1., 2.5])
def test_dijkstra_many_duplicate_sources(unweighted, weight):
    # The source list can be longer than the number of vertices.
    graph = scipy.sparse.csr_array([[0., 1., 0.],
                                    [0., 0., 1.],
                                    [0., 0., 0.]])
    graph.data.fill(weight)
    indices = np.zeros(100, dtype=np.int32)
    distances, predecessors, sources = dijkstra(
        graph, indices=indices, min_only=True, unweighted=unweighted,
        return_predecessors=True
    )
    step = 1. if unweighted else weight
    assert_array_equal(distances, [0., step, 2 * step])
    assert_array_equal(predecessors, [-9999, 0, 1])
    assert_array_equal(sources, [0, 0, 0])


@pytest.mark.parametrize('min_only', [True, False])
def test_dijkstra_negative_weight_warning(min_only):
    # Preserve the existing warning and queue behavior for negative weights.
    # This DAG requires extracting a smaller label after a larger one, so it
    # must not use a priority queue restricted to nondecreasing labels.
    graph = scipy.sparse.csr_array([[0., 2., 1., 0.],
                                    [0., 0., -2., 0.],
                                    [0., 0., 0., 3.],
                                    [0., 0., 0., 0.]])
    indices = np.zeros(100 if min_only else 2, dtype=np.int32)
    expected = bellman_ford(graph, indices=indices)
    if min_only:
        expected = expected.min(axis=0)
    with pytest.warns(UserWarning, match='Graph has negative weights'):
        result = dijkstra(graph, indices=indices, min_only=min_only,
                          return_predecessors=True)
    assert_array_equal(result[0], expected)
    weights = graph.toarray()
    weights[weights == 0] = np.inf
    _check_dijkstra_paths(weights, indices, result, min_only)


def test_dijkstra_nonfinite_weights():
    # NaN and infinity cannot improve a weighted distance. Overflowing sums
    # must not introduce a reachable vertex, either.
    large = np.finfo(float).max
    tiny = np.nextafter(0., 1.)
    graph = scipy.sparse.csr_array(
        ([np.nan, np.inf, -0., large, tiny, large, tiny],
         ([0, 0, 0, 0, 0, 4, 5], [1, 2, 3, 4, 5, 6, 7])),
        shape=(8, 8)
    )
    distances, predecessors = dijkstra(graph, indices=0,
                                        return_predecessors=True)
    assert_array_equal(distances, [0., np.inf, np.inf, 0., large, tiny,
                                   np.inf, 2 * tiny])
    assert_array_equal(predecessors, [-9999, -9999, -9999, 0, 0, 0, -9999, 5])


@pytest.mark.parametrize('weight', [1., np.nextafter(1., 0.),
                                   np.nextafter(1., 2.)])
@pytest.mark.parametrize('directed', [True, False])
@pytest.mark.parametrize('min_only', [True, False])
@pytest.mark.parametrize('limit', [1., np.inf])
def test_dijkstra_unit_weight_boundary(weight, directed, min_only, limit):
    # A late non-unit edge must not be mistaken for a unit edge, even when it
    # differs by a single representable value and changes the limit decision.
    graph = scipy.sparse.csr_array(
        ([1., 1., 1., weight], ([0, 1, 2, 4], [1, 2, 3, 5])), shape=(7, 7)
    )
    indices = np.array([0, 4, 4], dtype=np.int32)
    expected = bellman_ford(graph, directed=directed, indices=indices)
    expected[expected > limit] = np.inf
    if min_only:
        expected = expected.min(axis=0)
    result = dijkstra(graph, directed=directed, indices=indices, limit=limit,
                      min_only=min_only, return_predecessors=True)
    assert_array_equal(result[0], expected)
    weights = graph.toarray()
    weights[weights == 0] = np.inf
    if not directed:
        weights = np.minimum(weights, weights.T)
    _check_dijkstra_paths(weights, indices, result, min_only)


@pytest.mark.parametrize('min_only', [True, False])
def test_dijkstra_unit_weight_all_sources(min_only):
    graph = scipy.sparse.csr_array(np.ones((6, 6)))
    result = dijkstra(graph, min_only=min_only, return_predecessors=True)
    expected = np.zeros(6) if min_only else np.ones((6, 6)) - np.eye(6)
    assert_array_equal(result[0], expected)
    _check_dijkstra_paths(np.ones((6, 6)), np.arange(6), result, min_only)


def _dijkstra_zero_component_graph():
    # The zero edges connect all vertices only when directions are ignored.
    # Other stored edges include finite, infinite, and NaN weights.
    return scipy.sparse.csr_array(
        ([0., 0., 0., -0., 0., 0., 3., np.inf, np.nan, -0., 0.],
         ([0, 2, 2, 4, 5, 6, 0, 6, 1, 2, 0],
          [1, 1, 3, 3, 4, 5, 4, 0, 5, 2, 2])), shape=(7, 7)
    )


@pytest.mark.parametrize('limit', [0., 1.5, np.inf, np.nan])
@pytest.mark.parametrize('sparse_format', ['csr', 'csc'])
def test_dijkstra_zero_component_all_pairs(limit, sparse_format):
    graph = _dijkstra_zero_component_graph().asformat(sparse_format)
    before = [a.copy() for a in (graph.data, graph.indices, graph.indptr)]
    for array in (graph.data, graph.indices, graph.indptr):
        array.flags.writeable = False
    result = dijkstra(graph, directed=False, limit=limit)
    expected = np.zeros((7, 7))
    if np.isnan(limit):
        expected.fill(np.inf)
        np.fill_diagonal(expected, 0)
    assert_array_equal(result, expected)
    assert not np.any(np.signbit(result))
    for actual, original in zip((graph.data, graph.indices, graph.indptr), before):
        assert_array_equal(actual, original)


@pytest.mark.parametrize('limit', [0., 2., 2.5, np.inf, np.nan])
@pytest.mark.parametrize('bridge_weight', [2.5, np.nextafter(0., 1.)])
def test_dijkstra_zero_component_disconnected(limit, bridge_weight):
    graph = _dijkstra_zero_component_graph()
    graph[4, 3] = bridge_weight
    # Positive edges now connect two distinct zero-weight components.
    expected = bellman_ford(graph, directed=False)
    expected = np.where(expected <= limit, expected, np.inf)
    np.fill_diagonal(expected, 0)
    result = dijkstra(graph, directed=False, limit=limit)
    assert_array_equal(result, expected)


@pytest.mark.parametrize('directed, min_only, indices', [
    (True, False, None),
    (False, False, None),
    (False, False, [0, 4, 0]),
    (False, False, -1),
    (False, True, None),
    (False, True, [0, 4, 0]),
])
@pytest.mark.parametrize('limit', [0., np.inf, np.nan])
def test_dijkstra_zero_component_query_modes(directed, min_only, indices, limit):
    graph = _dijkstra_zero_component_graph()
    normalized = (np.arange(7) if indices is None
                  else np.asarray(indices, dtype=int).ravel() % 7)
    expected = bellman_ford(graph, directed=directed)[normalized]
    expected = np.where(expected <= limit, expected, np.inf)
    expected[np.arange(len(normalized)), normalized] = 0
    if min_only:
        expected = expected.min(axis=0)
    elif np.ndim(indices) == 0 and indices is not None:
        expected = expected[0]
    result = dijkstra(graph, directed=directed, indices=indices, limit=limit,
                      min_only=min_only, return_predecessors=True)
    assert_array_equal(result[0], expected)
    assert_array_equal(dijkstra(graph, directed=directed, indices=indices,
                                limit=limit, min_only=min_only), expected)
    weights = np.full((7, 7), np.inf)
    coo = graph.tocoo()
    finite = np.isfinite(coo.data)
    np.minimum.at(weights, (coo.row[finite], coo.col[finite]), coo.data[finite])
    if not directed:
        weights = np.minimum(weights, weights.T)
    _check_dijkstra_paths(weights, normalized, result, min_only)


@pytest.mark.parametrize('n', [1, 5])
@pytest.mark.parametrize('sparse_input', [True, False])
def test_dijkstra_zero_non_edges(n, sparse_input):
    graph = (scipy.sparse.csr_array((n, n)) if sparse_input
             else np.zeros((n, n)))
    expected = np.full((n, n), np.inf)
    np.fill_diagonal(expected, 0)
    assert_array_equal(dijkstra(graph, directed=False), expected)


@pytest.mark.parametrize('limit', [0., np.nextafter(0., 1.), 1., np.inf, np.nan])
def test_dijkstra_zero_components_floating_point(limit):
    # Reversing the nonzero additions changes rounding. Zero-connected rows
    # agree exactly, but the entire floating-point distance matrix need not
    # be symmetric, even though the graph is undirected.
    graph = scipy.sparse.csr_array(
        ([0., 1e16, 1., 1., 1., 0., np.nextafter(0., 1.)],
         (np.arange(7), np.arange(1, 8))), shape=(8, 8)
    )
    expected = np.stack([dijkstra(graph, directed=False, indices=source,
                                  limit=limit) for source in range(8)])
    result = dijkstra(graph, directed=False, limit=limit)
    assert_array_equal(result, expected)
    if np.isinf(limit):
        assert expected[0, 5] != expected[5, 0]
        assert_array_equal(expected[0], expected[1])
        assert_array_equal(expected[5], expected[6])


@pytest.mark.parametrize('limit', [0., 1., 3., np.inf, np.nan])
def test_dijkstra_interleaved_zero_components(limit):
    # Component members are interleaved by index; the final vertex is isolated.
    graph = scipy.sparse.csr_array(
        ([0., 0., 0., 0., 0., 0., 0., 2.5, 1., 7.],
         ([5, 9, 7, 4, 6, 3, 8, 9, 4, 2],
          [0, 5, 1, 7, 2, 6, 3, 7, 8, 0])), shape=(11, 11)
    )
    component_distances = np.array([[0., 2.5, 3.5, np.inf],
                                    [2.5, 0., 1., np.inf],
                                    [3.5, 1., 0., np.inf],
                                    [np.inf, np.inf, np.inf, 0.]])
    components = np.array([0, 1, 2, 2, 1, 0, 2, 1, 2, 0, 3])
    expected = component_distances[components[:, None], components]
    expected = np.where(expected <= limit, expected, np.inf)
    np.fill_diagonal(expected, 0)
    assert_array_equal(dijkstra(graph, directed=False, limit=limit), expected)


@pytest.mark.skipif(IS_WASM, reason='ThreadPoolExecutor requires thread support')
@pytest.mark.parametrize('unweighted', [True, False])
def test_dijkstra_concurrent_readonly_graph(unweighted):
    from concurrent.futures import ThreadPoolExecutor

    rng = np.random.default_rng(687213)
    n, degree = 1000, 8
    graph = scipy.sparse.csr_array(
        (rng.uniform(.1, 1., size=n * degree),
         rng.integers(n, size=n * degree),
         np.arange(0, (n + 1) * degree, degree)), shape=(n, n)
    )
    for array in (graph.data, graph.indices, graph.indptr):
        array.flags.writeable = False

    def query(source):
        return dijkstra(graph, indices=[source, (source + 111) % n],
                        unweighted=unweighted, return_predecessors=True)

    sources = [0, 17, 203, 777, 0, 51, 999, 605]
    expected = [query(source) for source in sources]
    with ThreadPoolExecutor(max_workers=4) as executor:
        actual = list(executor.map(query, sources))
    for result, reference in zip(actual, expected):
        for array, expected_array in zip(result, reference):
            assert_array_equal(array, expected_array)


def test_dijkstra_broad_binary64_keys_and_heap_reuse():
    # These weights have successively longer common binary64 prefixes.
    # Include the full finite exponent range and reuse the drained queue
    # across independent sources, including an isolated source in between.
    prefixes = 2. - np.ldexp(1., -np.arange(53))
    weights = np.r_[np.repeat(prefixes, 8), np.nextafter(0., 1.),
                    np.finfo(float).tiny, np.ldexp(1., -500),
                    np.ldexp(1., 500), np.finfo(float).max]
    n = len(weights) + 3
    graph = scipy.sparse.csr_array(
        (np.r_[weights, weights[::-1]],
         (np.repeat([0, 1], len(weights)), np.tile(np.arange(3, n), 2))),
        shape=(n, n)
    )
    indices = [0, 2, 1, 0]
    expected = np.full((4, n), np.inf)
    expected[np.arange(4), indices] = 0
    expected[0, 3:] = expected[3, 3:] = weights
    expected[2, 3:] = weights[::-1]
    expected_predecessors = np.full((4, n), -9999, dtype=np.int32)
    expected_predecessors[0, 3:] = expected_predecessors[3, 3:] = 0
    expected_predecessors[2, 3:] = 1
    distances, predecessors = dijkstra(
        graph, indices=indices, return_predecessors=True
    )
    assert_array_equal(distances, expected)
    assert_array_equal(predecessors, expected_predecessors)


@pytest.mark.parametrize('sparse_format', ['csr', 'csc'])
@pytest.mark.parametrize('limit', [0., 1., 2., 1e16, np.inf, np.nan])
def test_dijkstra_zero_quotient_multigraph(sparse_format, limit):
    # Four interleaved zero components have minimum members 0, 2, 3, and 4;
    # vertex 12 is isolated. Representatives cannot serve as compact labels.
    # The 25 stored edges meet the finite-limit C*C <= nnz bound exactly.
    rows = np.array([0, 8, 5, 9, 3, 10, 7, 7,
                     8, 8, 2, 1, 5, 9, 9, 3, 5, 6, 11, 10,
                     0, 2, 3, 4, 12])
    cols = np.array([1, 1, 2, 5, 6, 3, 4, 11,
                     9, 9, 0, 5, 8, 10, 10, 2, 6, 7, 10, 11,
                     0, 2, 3, 4, 12])
    data = np.array([0., 0., 0., -0., 0., 0., 0., 0.,
                     1e16, 1e16 + 4., 1e16 + 8., np.nan, np.inf,
                     1., 3., 2., np.nan, 1., 4., np.inf,
                     2., 4., np.nan, np.inf, 7.])
    order = np.argsort(rows, kind='stable')
    indptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=13))]
    # Raw CSR construction preserves parallel edges with different weights.
    graph = scipy.sparse.csr_array(
        (data[order], cols[order], indptr), shape=(13, 13)
    ).asformat(sparse_format)
    assert graph.nnz == 25
    expected = bellman_ford(graph, directed=False)
    expected = np.where(expected <= limit, expected, np.inf)
    np.fill_diagonal(expected, 0)
    before = [a.copy() for a in (graph.data, graph.indices, graph.indptr)]
    for array in (graph.data, graph.indices, graph.indptr):
        array.flags.writeable = False

    result = dijkstra(graph, directed=False, limit=limit)
    assert_array_equal(result, expected)
    # Explicit indices also check the original per-source computation route.
    separate = dijkstra(graph, directed=False, indices=np.arange(13), limit=limit)
    assert_array_equal(result, separate)
    if np.isinf(limit):
        # Adjacency is symmetric, but reversing floating additions is not.
        assert result[0, 4] != result[4, 0]
        assert result[0, 2] == 1e16
    for actual, original in zip((graph.data, graph.indices, graph.indptr), before):
        assert_array_equal(actual, original)
        assert actual.dtype == original.dtype
        assert not actual.flags.writeable


@pytest.mark.parametrize('graph_format',
                         ['csr', 'csc', 'coo', 'bsr', 'dense', 'masked'])
@pytest.mark.parametrize('overwrite', [False, True])
@pytest.mark.parametrize('directed, indices, return_predecessors, unweighted', [
    (True, None, False, False),
    (False, [[0, -1], [1, 0]], True, False),
    (True, -1, True, True),
    (False, [0, 2], False, True),
])
def test_shortest_path_explicit_dijkstra(graph_format, overwrite, directed,
                                         indices, return_predecessors,
                                         unweighted):
    graph = np.array([[0., 2., 0., 0.],
                       [0., 0., 3., 0.],
                       [1., 0., 0., 4.],
                       [0., 0., 0., 0.]])
    if graph_format == 'masked':
        mask = graph == 0
        mask[0, 3] = False  # A real zero-weight edge in the masked graph.
        graph = np.ma.array(graph, mask=mask)
    elif graph_format == 'bsr':
        graph = scipy.sparse.csr_array(graph).tobsr(blocksize=(2, 2))
    elif graph_format != 'dense':
        graph = scipy.sparse.csr_array(graph).asformat(graph_format)
    before = graph.copy()
    kwargs = dict(directed=directed, indices=indices,
                  return_predecessors=return_predecessors, unweighted=unweighted)
    expected = dijkstra(graph, **kwargs)
    actual = shortest_path(graph, method='D', overwrite=overwrite, **kwargs)
    if return_predecessors:
        for actual_array, expected_array in zip(actual, expected):
            assert_array_equal(actual_array, expected_array)
    else:
        assert_array_equal(actual, expected)

    # overwrite applies only to Floyd-Warshall, including for dense inputs.
    assert graph.shape == before.shape
    assert graph.dtype == before.dtype
    if scipy.sparse.issparse(graph):
        assert graph.format == before.format
        for name in ('data', 'indices', 'indptr', 'row', 'col'):
            if hasattr(before, name):
                assert_array_equal(getattr(graph, name), getattr(before, name))
                assert getattr(graph, name).dtype == getattr(before, name).dtype
    elif np.ma.isMaskedArray(graph):
        assert_array_equal(graph.data, before.data)
        assert_array_equal(np.ma.getmaskarray(graph), np.ma.getmaskarray(before))
    else:
        assert_array_equal(graph, before)


@pytest.mark.parametrize('overwrite', [False, True])
@pytest.mark.parametrize('graph, indices, error', [
    (np.ones(3), None, ValueError),
    (np.zeros((2, 3)), None, ValueError),
    (np.zeros((2, 2, 1)), None, ValueError),
    (scipy.sparse.csr_array((2, 3)), None, ValueError),
    (np.array([['not a weight']]), None, TypeError),
    (np.eye(3), 3, ValueError),
    (np.eye(3), -4, ValueError),
    (np.eye(3), [0, 3], ValueError),
    (np.eye(3), 'not an index', ValueError),
])
def test_shortest_path_explicit_dijkstra_errors(graph, indices, error, overwrite):
    with pytest.raises(error):
        dijkstra(graph.copy(), indices=indices)
    with pytest.raises(error):
        shortest_path(graph.copy(), method='D', indices=indices,
                      overwrite=overwrite)


@pytest.mark.parametrize('sparse_input', [False, True])
@pytest.mark.parametrize('complex_weights', [False, True])
@pytest.mark.parametrize('unweighted', [False, True])
def test_shortest_path_explicit_dijkstra_warnings(sparse_input, complex_weights,
                                                 unweighted):
    # No negative cycle: the warning is required even in unweighted mode.
    graph = np.array([[0., -2., 4.], [0., 0., 1.], [0., 0., 0.]])
    if complex_weights:
        graph = graph.astype(complex)
        graph[0, 1] += .5j
    if sparse_input:
        graph = scipy.sparse.csr_array(graph)
    kwargs = dict(indices=0, unweighted=unweighted, return_predecessors=True)
    with warnings.catch_warnings(record=True) as expected_warnings:
        warnings.simplefilter('always')
        expected = dijkstra(graph, **kwargs)
    with warnings.catch_warnings(record=True) as actual_warnings:
        warnings.simplefilter('always')
        actual = shortest_path(graph, method='D', overwrite=True, **kwargs)
    for actual_array, expected_array in zip(actual, expected):
        assert_array_equal(actual_array, expected_array)
    assert any('Graph has negative weights' in str(item.message)
               for item in actual_warnings)
    if complex_weights:
        assert any(issubclass(item.category, np.exceptions.ComplexWarning)
                   for item in actual_warnings)
    # A redundant validation formerly emitted an additional complex warning.
    # Warning categories, rather than duplicate warning counts, are contractual.
    assert {item.category for item in actual_warnings} == {
        item.category for item in expected_warnings
    }


def test_shortest_path_explicit_dijkstra_readonly_overwrite():
    graph = np.array([[0., 2., 0.], [0., 0., 3.], [0., 0., 0.]])
    before = graph.copy()
    graph.flags.writeable = False
    expected = dijkstra(graph, indices=[0, 2], return_predecessors=True)
    actual = shortest_path(graph, method='D', indices=[0, 2],
                           return_predecessors=True, overwrite=True)
    for actual_array, expected_array in zip(actual, expected):
        assert_array_equal(actual_array, expected_array)
    assert_array_equal(graph, before)
    assert not graph.flags.writeable


def _dijkstra_forest_multigraph():
    tiny = np.nextafter(0., 1.)
    large = np.finfo(float).max
    rows = np.array([0, 1, 2, 1, 4, 5, 6, 8, 9, 1, 0, 10, 3, 7, 0, 4, 9, 11])
    cols = np.array([1, 2, 3, 4, 5, 6, 7, 9, 10, 0, 1, 9, 8, 8, 0, 4, 9, 11])
    data = np.array([1e16, 1., 1., tiny, large, large, -0., .25, 2.,
                     1e16 + 4., 1e16 + 8., 3., np.nan, np.inf,
                     7., np.nan, np.inf, 0.])
    order = np.argsort(rows, kind='stable')
    indptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=14))]
    # Preserve duplicate and opposite-direction edges as separate entries.
    graph = scipy.sparse.csr_array(
        (data[order], cols[order], indptr), shape=(14, 14)
    )
    weights = np.full((14, 14), np.inf)
    finite = np.isfinite(data)
    np.minimum.at(weights, (rows[finite], cols[finite]), data[finite])
    return graph, weights


@pytest.mark.parametrize('layout', ['csr', 'csc', 'strided'])
@pytest.mark.parametrize('indices', [None, [[0, 3], [4, -7]], [8, 10, 11, 0, 0]])
@pytest.mark.parametrize('return_predecessors', [False, True])
def test_dijkstra_forest_multigraph(layout, indices, return_predecessors):
    graph, weights = _dijkstra_forest_multigraph()
    weights = np.minimum(weights, weights.T)
    if layout == 'csc':
        graph = graph.tocsc()
    elif layout == 'strided':
        for name in ('data', 'indices', 'indptr'):
            original = getattr(graph, name)
            backing = np.empty(2 * original.size, dtype=original.dtype)
            backing[::2] = original
            setattr(graph, name, backing[::2])
    before = [a.copy() for a in (graph.data, graph.indices, graph.indptr)]
    for array in (graph.data, graph.indices, graph.indptr):
        array.flags.writeable = False
    sources = np.arange(14) if indices is None else np.asarray(indices) % 14
    # Scalar queries exercise the general priority queue independently of
    # preprocessing shared by multiple source rows.
    expected = np.stack([dijkstra(graph, directed=False, indices=int(source))
                         for source in sources.ravel()])
    expected = expected.reshape(sources.shape + (14,))
    actual = dijkstra(graph, directed=False, indices=indices,
                      return_predecessors=return_predecessors)
    distances = actual[0] if return_predecessors else actual
    assert_array_equal(distances, expected)
    if return_predecessors:
        _check_dijkstra_paths(weights, sources.ravel(), actual, False)
    if indices is None:
        # Preserve source-to-target addition order, including overflow.
        assert distances[0, 3] == 1e16
        assert distances[3, 0] == 1e16 + 2.
        assert distances[4, 1] == np.nextafter(0., 1.)
        assert distances[4, 6] == np.inf
        assert distances[6, 7] == 0.
        assert distances[3, 8] == np.inf
    for actual_array, original in zip(
            (graph.data, graph.indices, graph.indptr), before):
        assert_array_equal(actual_array, original)
        assert actual_array.dtype == original.dtype
        assert not actual_array.flags.writeable


@pytest.mark.parametrize('indices', [[0, 3], [0, 4], [4, 0], [4, 6], [7, 7]])
def test_dijkstra_forest_queried_components(indices):
    # A cycle in an unqueried component cannot affect a tree query. A cycle
    # discovered after an earlier tree component must leave clean fallback
    # state for every requested row.
    graph = scipy.sparse.csr_array(
        ([2., 3., 4., 1.25, 2.5, .75, 5.],
         ([0, 1, 1, 4, 5, 6, 8], [1, 2, 3, 5, 6, 4, 9])), shape=(10, 10)
    )
    expected = bellman_ford(graph, directed=False, indices=indices)
    actual = dijkstra(graph, directed=False, indices=indices,
                      return_predecessors=True)
    assert_array_equal(actual[0], expected)
    weights = graph.toarray()
    weights[weights == 0] = np.inf
    weights = np.minimum(weights, weights.T)
    _check_dijkstra_paths(weights, np.asarray(indices), actual, False)


@pytest.mark.parametrize('options', [
    {'directed': True},
    {'limit': 0.},
    {'limit': .5},
    {'limit': 1e16},
    {'limit': np.nan},
    {'min_only': True},
    {'min_only': True, 'limit': 1e16},
    {'unweighted': True},
])
def test_dijkstra_forest_other_query_modes(options):
    graph, weights = _dijkstra_forest_multigraph()
    indices = np.array([[0, 3], [4, 0]])
    kwargs = dict(directed=False)
    kwargs.update(options)
    min_only = kwargs.pop('min_only', False)
    expected = np.stack([dijkstra(graph, indices=int(source), **kwargs)
                         for source in indices.ravel()])
    expected = (expected.min(axis=0) if min_only
                else expected.reshape(indices.shape + (14,)))
    actual = dijkstra(graph, indices=indices, min_only=min_only,
                      return_predecessors=True, **kwargs)
    assert_array_equal(actual[0], expected)
    if kwargs.get('unweighted', False):
        stored = graph.tocoo()
        weights[stored.row, stored.col] = 1.
    if not kwargs['directed']:
        weights = np.minimum(weights, weights.T)
    _check_dijkstra_paths(weights, indices.ravel(), actual, min_only)


def test_dijkstra_narrow_frontier_heap_reuse():
    # A long directed chain keeps the priority queue narrow. Repeat searches
    # after it drains, including a terminal source and a partial traversal.
    # Exactly representable non-unit costs also avoid the unweighted route.
    n = 1025
    graph = scipy.sparse.csr_array(
        (np.full(n - 1, 2.5), (np.arange(n - 1), np.arange(1, n))),
        shape=(n, n)
    )
    indices = [0, n - 1, n // 2, 0]
    expected = np.full((len(indices), n), np.inf)
    expected_predecessors = np.full((len(indices), n), -9999, dtype=np.int32)
    for row, source in enumerate(indices):
        expected[row, source:] = 2.5 * np.arange(n - source)
        expected_predecessors[row, source + 1:] = np.arange(source, n - 1)
    distances, predecessors = dijkstra(
        graph, directed=True, indices=indices, return_predecessors=True
    )
    assert_array_equal(distances, expected)
    assert_array_equal(predecessors, expected_predecessors)


@pytest.mark.parametrize('limit', [np.inf, np.finfo(float).max, 1e16])
def test_dijkstra_dense_component_boundary(limit):
    expected = np.array([[0., 1e16, 1e16, 1e16],
                         [1e16, 0., 1., 2.],
                         [1e16, 1., 0., 1.],
                         [1e16 + 2., 2., 1., 0.]])
    expected = np.where(expected <= limit, expected, np.inf)
    for extra_self_loop in (False, True):
        # With four singleton components, E=7 misses the unlimited dense
        # threshold. An inert NaN self-loop makes E=8, exactly C*C == 2*E.
        # Neither graph meets the tighter C*C <= E bound for finite limits.
        data = [1e16, 2e16, 1e16 + 8., 1., 1e16 + 4., 1.]
        indices = [1, 3, 1, 2, 0, 3]
        if extra_self_loop:
            data.append(np.nan)
            indices.append(2)
        data.append(np.inf)
        indices.append(3)
        indptr = [0, 3, 5, 6 + extra_self_loop, 7 + extra_self_loop]
        # Raw CSR preserves the asymmetric and duplicate alternatives.
        graph = scipy.sparse.csr_array((data, indices, indptr), shape=(4, 4))
        assert graph.nnz == 7 + extra_self_loop
        actual = dijkstra(graph, directed=False, limit=limit)
        # In particular, reversing the 1e16 + 1 + 1 path changes its rounded
        # sum. At limit=1e16, only the reverse direction is beyond the cutoff.
        assert_array_equal(actual, expected)


@pytest.mark.parametrize('position', [0, 32, 64])
@pytest.mark.parametrize('invalid_index', [7, -8])
def test_dijkstra_invalid_readonly_strided_sources(position, invalid_index):
    graph = scipy.sparse.csr_array((7, 7))
    backing = np.arange(130, dtype=np.int32) % 7
    indices = backing[::2]
    indices[1::2] -= 7
    indices[position] = invalid_index
    before = backing.copy()
    indices.flags.writeable = False

    with pytest.raises(ValueError, match=r'^indices out of range 0\.\.\.N$'):
        dijkstra(graph, indices=indices)

    # Valid entries after an invalid one must not hide the error. Neither
    # normalization nor rejection may modify the caller's source array.
    assert_array_equal(backing, before)
    assert not indices.flags.writeable
    assert indices.strides == (2 * indices.itemsize,)


@pytest.mark.parametrize('directed', [False, True])
@pytest.mark.parametrize('edges, limit, expected, expected_pred', [
    ([(0, 1, 1.), (1, 2, 2.**-53)], 1., [0., 1., 1.], [-9999, 0, 1]),
    ([(0, 1, .8), (0, 2, .3), (2, 1, .3), (1, 3, .3)], 1.,
     [0., .3 + .3, .3, (.3 + .3) + .3], [-9999, 2, 0, 1]),
    ([(0, 1, .8), (1, 2, 0.), (2, 3, .2)], 1.,
     [0., .8, .8, 1.], [-9999, 0, 1, 2]),
    ([(0, 1, .3), (1, 2, np.nan), (1, 2, .3), (1, 3, .3)], .6,
     [0., .3, .6, .6], [-9999, 0, 1, 1]),
    ([(0, 1, np.nextafter(0., 1.)), (1, 2, np.nextafter(0., 1.)),
      (2, 3, np.nextafter(0., 1.))], 2 * np.nextafter(0., 1.),
     [0., np.nextafter(0., 1.), 2 * np.nextafter(0., 1.), np.inf],
     [-9999, 0, 1, -9999]),
    ([(0, 1, np.finfo(float).max), (1, 2, np.finfo(float).max)],
     np.finfo(float).max, [0., np.finfo(float).max, np.inf], [-9999, 0, -9999]),
    ([(0, 1, .25), (1, 2, np.nextafter(.25, np.inf)), (2, 3, .25)], .5,
     [0., .25, .5, np.inf], [-9999, 0, 1, -9999]),
    ([(0, 1, np.nan), (1, 2, np.inf)], 1.,
     [0., np.inf, np.inf], [-9999, -9999, -9999]),
    ([(0, 1, 1.), (1, 2, 1.)], 1., [0., 1., np.inf], [-9999, 0, -9999]),
])
def test_dijkstra_bounded_minimum_weight(
        directed, edges, limit, expected, expected_pred):
    # All-pairs bounded queries may omit queue entries whose next extension
    # exceeds the cutoff. Preserve terminal outputs and later rediscoveries.
    n = len(expected)
    edges = sorted(edges, key=lambda edge: edge[0])
    rows, cols, weights = map(np.asarray, zip(*edges))
    indptr = np.r_[0, np.cumsum(np.bincount(rows.astype(int), minlength=n))]
    graph = scipy.sparse.csr_array(
        (weights, cols.astype(np.int32), indptr.astype(np.int32)), shape=(n, n))
    for attr in ('data', 'indices', 'indptr'):
        values = getattr(graph, attr)
        backing = np.empty(2 * len(values), dtype=values.dtype)
        backing[::2] = values
        view = backing[::2]
        view.flags.writeable = False
        setattr(graph, attr, view)
    before = tuple(getattr(graph, attr).tobytes()
                   for attr in ('data', 'indices', 'indptr'))
    dist, pred = dijkstra(graph, directed=directed, limit=limit,
                         return_predecessors=True)
    assert_array_equal(dist[0], expected)
    assert_array_equal(pred[0], expected_pred)
    # Explicit sources retain the ordinary weighted search route.
    reference = dijkstra(graph, directed=directed, limit=limit,
                         indices=np.arange(n))
    assert_array_equal(dist, reference)
    assert_array_equal(dijkstra(graph, directed=directed, limit=limit), dist)
    assert before == tuple(getattr(graph, attr).tobytes()
                           for attr in ('data', 'indices', 'indptr'))
