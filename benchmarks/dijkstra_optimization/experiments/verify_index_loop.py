#!/usr/bin/env python3
"""Check isolated index normalization against the frozen public implementation."""

import argparse
import importlib
import json
import os
from pathlib import Path
import sys
import warnings

import numpy as np
from scipy.sparse import csr_array

from build_index_loop import digest


def source_cases():
    readonly = np.arange(8, dtype=np.int64)[::-2]
    readonly.flags.writeable = False
    return {
        'none': None, 'zero': 0, 'negative_scalar': -1,
        'duplicates': [0, -1, 0], 'matrix': ((0, -1), (1, -2)),
        'empty': [], 'empty_matrix': [[], []],
        'empty_tensor': np.empty((2, 0, 3), dtype=np.int64),
        'numpy_scalar': np.int64(0), 'readonly_strided': readonly,
        'signed': np.array([-4, -1, 0, 3], dtype=np.int32),
        'int32_extremes': np.array([-2**31, 2**31-1], dtype=np.int32),
        'unsigned_wrap': np.array([2**31, 2**32-1], dtype=np.uint64),
        'floating': np.array([1.9, -1.9], dtype=np.float32),
        'booleans': np.array([True, False]),
        'objects': np.array([0, -1, '1'], dtype=object),
        'nan_array': np.array([np.nan]), 'infinite_array': np.array([np.inf]),
        'nan_scalar': np.nan, 'infinite_scalar': np.inf,
        'complex': np.array([0+1j, -1+3j]),
        'nonnative': np.array([-1, 0], dtype='>i4'),
        'too_large_python': [2**63], 'ragged': [[0], [1, 2]],
    }


def captured(function):
    with warnings.catch_warnings(record=True) as records:
        warnings.simplefilter('always')
        try:
            value = function()
            error = None
        except Exception as exception:
            value = None
            error = (type(exception).__name__, str(exception))
    messages = [(type(record.message).__name__, str(record.message)) for record in records]
    return value, error, messages


def same_results(left, right):
    if isinstance(left, tuple):
        assert isinstance(right, tuple) and len(left) == len(right)
        for a, b in zip(left, right):
            same_results(a, b)
    else:
        np.testing.assert_array_equal(left, right, strict=True)


def compare(function, other):
    left, right = captured(function), captured(other)
    assert left[1:] == right[1:], (left[1:], right[1:])
    if left[1] is None:
        same_results(left[0], right[0])
    return {'error': left[1], 'warnings': left[2]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-build-dir', type=Path, required=True)
    parser.add_argument('--index-build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int, default=4)
    args = parser.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    reference, candidate = args.reference_build_dir.resolve(), args.index_build_dir.resolve()
    old_info = json.loads((reference/'build.json').read_text())
    new_info = json.loads((candidate/'build.json').read_text())
    sys.path[:0] = [str(reference), str(candidate)]
    old = importlib.import_module('dijkstra_candidate')
    new = importlib.import_module(new_info['module'])
    assert digest(old.__file__) == old_info['candidate']['binary_sha256']
    assert digest(new.__file__) == new_info['binary_sha256']
    assert new_info['reference_build_metadata'] == old_info
    cases = source_cases()
    records = []
    for n in (0, 1, 4, 12):
        rows = np.arange(max(0, n-1))
        graph = csr_array((np.full(rows.size, 2.5), (rows, rows+1)), shape=(n, n))
        for label, indices in cases.items():
            snapshot = indices.copy() if isinstance(indices, np.ndarray) else None
            flags = ((indices.flags.writeable, indices.strides, indices.dtype)
                     if snapshot is not None else None)
            for minimum in (False, True):
                for predecessors in (False, True):
                    kwargs = dict(indices=indices, min_only=minimum,
                                  return_predecessors=predecessors)
                    result = compare(lambda: old.dijkstra(graph, **kwargs),
                                     lambda: new.dijkstra(graph, **kwargs))
                    if snapshot is not None:
                        np.testing.assert_array_equal(indices, snapshot, strict=True)
                        assert (indices.flags.writeable, indices.strides, indices.dtype) == flags
                    records.append({'n': n, 'case': label, 'min_only': minimum,
                                    'predecessors': predecessors, **result})
    normalization = []
    for n in (0, 1, 4, 2**31-1, 2**31, 2**32, 2**63-1):
        for label, indices in cases.items():
            if indices is None:
                continue
            result = compare(lambda: new._experimental_normalize(indices, n, False),
                             lambda: new._experimental_normalize(indices, n, True))
            normalization.append({'n': n, 'case': label, **result})
    report = {
        'status': 'passed', 'driver_sha256': digest(__file__),
        'build_metadata': new_info, 'public_calls': records,
        'normalization_cases': normalization,
        'scope': 'Exact outputs, shapes, warnings, error types/messages, and input immutability',
        'limitations': ['Huge dimensions are checked through the isolated normalization probe, '
                        'without allocating huge graph/output buffers.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print({'status': 'passed', 'public_calls': len(records),
           'normalization_cases': len(normalization)}, flush=True)


if __name__ == '__main__':
    main()
