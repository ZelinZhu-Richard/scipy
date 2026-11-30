# CSR transpose preparation experiment

This experiment compares the current undirected preparation sequence
`graph.T.tocsr()` followed by `safely_cast_index_arrays` with a direct call to
the same private conversion kernel. It does not modify a shortest-path
implementation. Preparation speedups are measured; possible public-call
speedups are estimates that require a subsequent implementation benchmark.

## Reproduce

```bash
python benchmarks/dijkstra_optimization/experiments/transpose.py \
  --build-dir /absolute/path/to/builds-zero \
  --output benchmarks/dijkstra_optimization/experiments/transpose.json \
  --cpu 2
```

Select an available CPU. The supplied build directory must contain the
candidate extension and its `build.json`. The recorded run used the
zero-component candidate with extension SHA-256
`0c6a34b1f1498669b10bb6c3d15fe9736a7cf725960027093c32d828665d5f44`.
The report contains its complete build metadata.

Each graph has four stored arcs per vertex and a fixed seed. Direct CSR
construction intentionally retains unsorted indices, duplicate arcs, and
explicit zero weights. Both int32 and int64 input index arrays are measured.
The original safe cast to int32 is performed before either preparation timing,
because the caller already performs that cast before transposition.
Allocation and deallocation of transpose outputs are timed.

There are seven samples per operation, with independently calibrated batches
targeting at least 0.05 seconds and alternating operation order. Two complete
public calls are also measured: a single source with an unlimited distance
and the same source with `limit=0`.

## Results

Times are median microseconds per preparation call.

| Vertices | Input index dtype | Existing preparation | Direct preparation | Preparation speedup | Estimated full-call speedup | Estimated limit=0 speedup |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 10 | int32 | 34.139 | 2.284 | 14.95x | 1.63x | 1.79x |
| 10 | int64 | 30.596 | 1.953 | 15.67x | 1.69x | 1.70x |
| 100 | int32 | 32.160 | 2.794 | 11.51x | 1.56x | 1.70x |
| 100 | int64 | 34.236 | 2.868 | 11.94x | 1.63x | 1.76x |
| 1,000 | int32 | 45.324 | 14.859 | 3.05x | 1.15x | 1.56x |
| 1,000 | int64 | 51.709 | 16.016 | 3.23x | 1.17x | 1.61x |
| 100,000 | int32 | 5,858.523 | 5,835.983 | 1.004x | 1.001x | 1.004x |
| 100,000 | int64 | 6,254.594 | 6,184.990 | 1.011x | 1.002x | 1.010x |

The estimated full-call factor is `T / (T - old_prepare + direct_prepare)`,
where `T` is the separately measured current public-call time. This assumes
the preparation saving transfers unchanged into the Cython caller. It is a
screening estimate, not an observed speedup of a production patch.

The experiment supports trying this cleanup for small graphs and limited
searches. It shows no material preparation improvement on the large graph:
differences of about one percent there are smaller than sample variation.
Some small-case samples also vary substantially, especially the first case;
raw samples remain in `transpose.json`.

## Semantics and integration requirements

The source paths establishing the conversion behavior are
`scipy/sparse/_csr.py`, `scipy/sparse/_csc.py`,
`scipy/sparse/sparsetools/csr.h`, and
`scipy/sparse/sparsetools/sparsetools.cxx`.

`_csr_base.transpose` constructs a CSC view of the same arrays with the
dimensions swapped. `_csc_base.tocsr` then calls
`csr_tocsc(N, M, indptr, indices, data, output_indptr, output_indices,
output_data)`. For a square graph, the direct call therefore uses `(N, N)`.
The C++ kernel accepts unsorted input and writes sorted transpose row indices.
It copies every stored entry without summing duplicates or dropping zeros.

The Python wrapper requests contiguous input arrays without requiring them
to be writable. Both call paths consequently accept read-only arrays and
copy strided inputs as necessary. Eighteen semantic checks compared the
complete output arrays byte for byte and confirmed the input arrays remain
unchanged. These cover empty, singleton, and seven-vertex graphs; int32 and
int64 indices; contiguous, strided, and read-only storage; duplicates;
explicit zeros; and stored infinities and NaNs.

Direct conversion with int32 arrays should be guarded by
`N <= np.iinfo(np.int32).max`, preserving the existing route for larger
dimensions. `safely_cast_index_arrays` can permit a larger shape when its
actual stored indices still fit int32. The private converter chooses its
integer specialization from the arrays, not from scalar dimensions, whereas
the existing transpose explicitly selects a wider dtype for such shapes.
The experiment does not allocate a graph beyond that dimension limit.

Both measured paths use installed SciPy 1.17's sparse containers and private
conversion extension. The shortest-path candidate is compiled from the
working source separately. A full source build remains a separate validation
requirement.
