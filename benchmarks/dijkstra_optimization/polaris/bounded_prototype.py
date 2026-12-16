"""One registered H5 prototype, generated from the frozen M1 source."""


def replace(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Expected one anchor: {before!r}')
    return source.replace(before, after)


def generate(source):
    source = replace(source,
        '    # The component shortcuts above write every output element. Other paths\n',
        '''    cdef DTYPE_t minimum_weight = 0
    if (all_pairs and not min_only and not unit_weights and not negative_weights
            and 0 <= limitf < INFINITY):
        # Reuse one lower bound across all independent bounded searches.
        minimum_weight = _dijkstra_minimum_weight(csr_data)

    # The component shortcuts above write every output element. Other paths
''')
    source = replace(source,
        '            limitf, unit_weights, use_radix, zero_representatives)',
        '            limitf, unit_weights, use_radix, zero_representatives,\n'
        '            minimum_weight)')
    scan_start = source.index('@cython.boundscheck(False)\ncdef int _dijkstra_scan_heap(')
    run_start = source.index('@cython.boundscheck(False)\ncdef int _dijkstra_run(', scan_start)
    run_end = source.index('\ncdef int _dijkstra(\n', run_start)
    scan = source[scan_start:run_start]
    scan = replace(scan, '_dijkstra_scan_heap(', '_dijkstra_scan_bounded_heap(')
    scan = replace(scan, 'DTYPE_t limit) except -1 nogil:',
                   'DTYPE_t limit, DTYPE_t minimum_weight) except -1 nogil:')
    scan = replace(scan,
        '                heap.push(dist_index_pair_t(-next_val, j_current))',
        '''                # A terminal label still belongs in the output. A later
                # shorter relaxation can enqueue this vertex when needed.
                if next_val + minimum_weight <= limit:
                    heap.push(dist_index_pair_t(-next_val, j_current))''')
    run = source[run_start:run_end]
    run = replace(run, '_dijkstra_run(', '_dijkstra_run_bounded(')
    run = replace(run, '            DTYPE_t limit,\n',
                   '            DTYPE_t limit, DTYPE_t minimum_weight,\n')
    run = run.replace('_dijkstra_scan_heap', '_dijkstra_scan_bounded_heap')
    if run.count('sources, return_sources, limit)') != 2:
        raise ValueError('Expected two bounded scan calls')
    run = run.replace('sources, return_sources, limit)',
                      'sources, return_sources, limit, minimum_weight)')
    run = replace(run,
        '        heap.push(dist_index_pair_t(-dist_matrix[j_source], j_source))',
        '''        if minimum_weight <= limit:
            heap.push(dist_index_pair_t(-dist_matrix[j_source], j_source))''')
    helper = '''@cython.boundscheck(False)
cdef DTYPE_t _dijkstra_minimum_weight(const double[:] weights) noexcept:
    cdef Py_ssize_t i
    cdef DTYPE_t minimum = INFINITY
    with nogil:
        for i in range(weights.shape[0]):
            if weights[i] < minimum:
                minimum = weights[i]
                if minimum == 0:
                    break
    return minimum


'''
    source = source[:scan_start] + helper + scan + run + source[scan_start:]
    start = source.index('@cython.boundscheck(False)\ncdef int _dijkstra_run_multi(')
    end = source.index('\n\n@cython.boundscheck(False)\ncdef int _dijkstra_multi_separate(', start)
    multi = source[start:end]
    multi = replace(multi, '            const int[:] zero_representatives) except -1 nogil:',
                    '            const int[:] zero_representatives,\n'
                    '            DTYPE_t minimum_weight) except -1 nogil:')
    multi = replace(multi, '        if dijkstra_queue_t is DijkstraRadixHeap:\n',
        '''        if minimum_weight > 0:
            if dijkstra_queue_t is DijkstraRadixHeap:
                if heap.binary_mode():
                    _dijkstra_run_bounded[DijkstraBinaryHeap](
                        heap.binary_heap(), source_view,
                        csr_weights, csr_indices, csr_indptr,
                        csrT_weights, csrT_indices, csrT_indptr,
                        dist_matrix[i], pred[i], sources[i], limit, minimum_weight)
                    continue
            _dijkstra_run_bounded(
                heap, source_view, csr_weights, csr_indices, csr_indptr,
                csrT_weights, csrT_indices, csrT_indptr,
                dist_matrix[i], pred[i], sources[i], limit, minimum_weight)
            continue
        if dijkstra_queue_t is DijkstraRadixHeap:
''')
    source = source[:start] + multi + source[end:]
    source = replace(source,
        '            const int[:] zero_representatives=None) except -1:',
        '            const int[:] zero_representatives=None,\n'
        '            DTYPE_t minimum_weight=0) except -1:')
    if source.count('                zero_representatives)') != 2:
        raise ValueError('Expected two independent multi calls')
    source = source.replace('                zero_representatives)',
                            '                zero_representatives, minimum_weight)')
    return source


def forest_leaf_guard(source):
    """H1 negative dispatch, independent of the H5 bounded search change."""
    source = replace(source,
        '        forest_done = _dijkstra_forest(\n',
        '''        forest_done = False
        if not _dijkstra_without_leaves(
                csr_data, csr_indices, csr_indptr,
                csrT_data, csrT_indices, csrT_indptr):
            forest_done = _dijkstra_forest(
''')
    # Indent the continued call only; parentheses already allow continuation.
    source = replace(source,
        '''            indices, csr_data, csr_indices, csr_indptr,
            csrT_data, csrT_indices, csrT_indptr,
            dist_matrix, predecessor_matrix)

    if min_only:''',
        '''                indices, csr_data, csr_indices, csr_indptr,
                csrT_data, csrT_indices, csrT_indptr,
                dist_matrix, predecessor_matrix)

    if min_only:''')
    helper = '''@cython.boundscheck(False)
cdef bint _dijkstra_without_leaves(
        const double[:] data, const int[:] indices, const int[:] indptr,
        const double[:] dataT, const int[:] indicesT, const int[:] indptrT
        ) noexcept:
    cdef Py_ssize_t u, j
    cdef int first, v
    cdef bint two_neighbors
    with nogil:
        for u in range(indptr.shape[0] - 1):
            first = -1
            two_neighbors = False
            for j in range(indptr[u], indptr[u + 1]):
                v = indices[j]
                if v == u or not data[j] < INFINITY:
                    continue
                if first == -1:
                    first = v
                elif v != first:
                    two_neighbors = True
                    break
            if not two_neighbors:
                for j in range(indptrT[u], indptrT[u + 1]):
                    v = indicesT[j]
                    if v == u or not dataT[j] < INFINITY:
                        continue
                    if first == -1:
                        first = v
                    elif v != first:
                        two_neighbors = True
                        break
            if not two_neighbors:
                return False
    return True


'''
    return replace(source,
        '@cython.boundscheck(False)\ncdef Py_ssize_t _dijkstra_forest_scan(',
        helper + '@cython.boundscheck(False)\ncdef Py_ssize_t _dijkstra_forest_scan(')
