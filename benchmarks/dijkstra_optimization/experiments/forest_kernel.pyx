@cython.boundscheck(False)
cdef Py_ssize_t _dijkstra_forest_scan(
        const double[:] data, const int[:] indices, const int[:] indptr,
        int[:] parent, double[:] weights, int[:] order,
        int u, Py_ssize_t tail) noexcept nogil:
    cdef Py_ssize_t j
    cdef int v
    cdef double weight
    for j in range(indptr[u], indptr[u + 1]):
        v = indices[j]
        weight = data[j]
        if v == u or not weight < INFINITY:
            continue
        if parent[v] == -1:
            parent[v] = u
            weights[v] = weight
            order[tail] = v
            tail += 1
        elif parent[v] == u:
            weights[v] = min(weights[v], weight)
        elif parent[u] == v:
            weights[u] = min(weights[u], weight)
        else:
            return -1
    return tail


@cython.boundscheck(False)
cdef void _dijkstra_forest_run(
        const int[:] parent, const double[:] weights, const int[:] order,
        const int[:] source_indices, double[:, :] dist, int[:, :] pred,
        int[:] sources, bint min_only) noexcept nogil:
    cdef:
        Py_ssize_t n = parent.shape[0], row, i
        int u, v
        double candidate
        bint return_pred = pred.shape[1] != 0
        bint return_sources = sources.shape[0] != 0
    for row in range(dist.shape[0]):
        if min_only:
            for i in range(source_indices.shape[0]):
                u = source_indices[i]
                dist[row, u] = 0
                if return_sources:
                    sources[u] = u
        else:
            dist[row, source_indices[row]] = 0
        for i in range(n - 1, -1, -1):
            u = order[i]
            v = parent[u]
            if u == v:
                continue
            candidate = dist[row, u] + weights[u]
            if candidate < dist[row, v]:
                dist[row, v] = candidate
                if return_pred:
                    pred[row, v] = u
                if return_sources:
                    sources[v] = sources[u]
        for i in range(n):
            u = order[i]
            v = parent[u]
            if u == v:
                continue
            candidate = dist[row, v] + weights[u]
            if candidate < dist[row, u]:
                dist[row, u] = candidate
                if return_pred:
                    pred[row, u] = v
                if return_sources:
                    sources[u] = sources[v]


@cython.boundscheck(False)
cdef bint _dijkstra_forest(
        const int[:] source_indices,
        const double[:] data, const int[:] indices, const int[:] indptr,
        const double[:] dataT, const int[:] indicesT, const int[:] indptrT,
        double[:, :] dist, int[:, :] pred, int[:] sources, bint min_only):
    cdef:
        Py_ssize_t n = dist.shape[1], root, head = 0, tail = 0
        int u
        int[:] parent = np.full(n, -1, dtype=ITYPE)
        int[:] order = np.empty(n, dtype=ITYPE)
        double[:] weights = np.empty(n, dtype=DTYPE)
    with nogil:
        for root in range(n):
            if parent[root] != -1:
                continue
            parent[root] = root
            order[tail] = root
            tail += 1
            while head < tail:
                u = order[head]
                head += 1
                tail = _dijkstra_forest_scan(
                    data, indices, indptr, parent, weights, order, u, tail)
                if tail == -1:
                    return False
                tail = _dijkstra_forest_scan(
                    dataT, indicesT, indptrT, parent, weights, order, u, tail)
                if tail == -1:
                    return False
        _dijkstra_forest_run(
            parent, weights, order, source_indices, dist, pred, sources, min_only)
    return True
