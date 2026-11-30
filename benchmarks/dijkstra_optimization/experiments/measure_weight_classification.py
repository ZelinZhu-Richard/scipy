#!/usr/bin/env python3
"""Verify and compare isolated weight classification, not full dijkstra calls."""

import argparse
import gc
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time
import warnings
from datetime import datetime, timezone

import numpy as np


METHODS = ('existing', 'combined_cython', 'combined_cpp')
LENGTHS = (0, 10, 1000, 400_000, 40_000_000)
PATTERNS = ('unit', 'random', 'near_end_negative')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_module(directory):
    sys.path.insert(0, str(directory))
    module = importlib.import_module('weight_classification')
    info = json.loads((directory / 'build.json').read_text())
    if info['binary_sha256'] != digest(module.__file__):
        raise ValueError('Classification binary does not match build.json')
    source = Path(__file__).resolve().parent
    for name, expected in info['input_sha256'].items():
        if digest(directory / name) != expected or digest(source / name) != expected:
            raise ValueError(f'Classification source changed since build: {name}')
    return module, info


def expected_flags(weights, check_unit):
    negative = int(np.any(weights < 0))
    nonunit = int(np.any(weights != 1)) if check_unit else 1
    return negative | (nonunit << 1)


def verify(module):
    values = {
        'empty': [],
        'unit': [1.] * 10,
        'nonnegative': [0., .25, 1., 2., 7.],
        'near_end_negative': [1.] * 9 + [-1e-307],
        'nonfinite': [1., np.nan, np.inf, -np.inf, 1.],
        'signed_zero_subnormal': [0., -0., np.nextafter(0., -1.),
                                  np.nextafter(0., 1.)],
    }
    cases = []
    for name, data in values.items():
        for layout in ('contiguous', 'stride_two', 'reverse'):
            array = np.asarray(data, dtype=np.float64)
            if layout == 'stride_two':
                storage = np.empty(array.size * 2)
                storage[::2] = array
                array = storage[::2]
            elif layout == 'reverse':
                array = array[::-1]
            array.flags.writeable = False
            before = array.tobytes()
            flags = {}
            for check_unit in (False, True):
                expected = expected_flags(array, check_unit)
                for method in METHODS:
                    actual = getattr(module, method)(array, check_unit)
                    if actual != expected:
                        raise AssertionError((name, layout, method, actual, expected))
                flags[str(check_unit)] = expected
            assert array.tobytes() == before
            cases.append({'case': name, 'layout': layout,
                          'length': array.size, 'strides': array.strides,
                          'read_only': True, 'expected_flags': flags})

    from scipy.sparse.csgraph._validation import validate_graph
    dtypes = ('bool', 'int8', 'int16', 'int32', 'int64',
              'uint8', 'uint16', 'uint32', 'uint64',
              'float16', 'float32', 'float64', 'longdouble',
              'complex64', 'complex128', 'clongdouble')
    dtype_cases = []
    for name in dtypes:
        dtype = np.dtype(name)
        negative = -1 if dtype.kind in 'ifc' else 1
        dense = np.array([[0, 1, 2], [negative, 0, 1], [2, 1, 0]], dtype=dtype)
        if dtype.kind == 'c':
            dense[0, 1] += 2j
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            try:
                validated = validate_graph(dense, True, np.float64,
                                           dense_output=False)
            except (TypeError, ValueError) as error:
                dtype_cases.append({'dtype': name, 'validation': 'rejected',
                                    'reason': str(error)})
                continue
        array = validated.data
        assert array.dtype == np.float64
        array.flags.writeable = False
        for check_unit in (False, True):
            expected = expected_flags(array, check_unit)
            for method in METHODS:
                assert getattr(module, method)(array, check_unit) == expected
        dtype_cases.append({'dtype': name, 'validation': 'accepted',
                            'validated_dtype': str(array.dtype),
                            'warnings': [str(item.message) for item in caught]})
    return {'semantic_inputs': cases, 'dtype_inputs': dtype_cases,
            'semantic_input_count': len(cases), 'dtype_input_count': len(dtype_cases),
            'all_methods_agreed': True}


def make_input(length, pattern):
    result = np.empty(length, dtype=np.float64)
    if pattern == 'random':
        rng = np.random.default_rng(87431)
        for start in range(0, length, 1_000_000):
            stop = min(start + 1_000_000, length)
            result[start:stop] = rng.random(stop - start)
    else:
        result.fill(1.)
        if pattern == 'near_end_negative' and length:
            result[-1] = -1.
    result.flags.writeable = False
    return result


def batch(function, array, check_unit, count):
    start = time.perf_counter_ns()
    for _ in range(count):
        function(array, check_unit)
    return (time.perf_counter_ns() - start) * 1e-9


def calibrate(function, array, check_unit, target):
    count = 1
    while True:
        elapsed = batch(function, array, check_unit, count)
        if elapsed >= target:
            return count
        count *= max(2, min(20, int(target / max(elapsed, 1e-9)) + 1))


def measure(module, args):
    records = []
    for length in LENGTHS:
        for pattern in PATTERNS:
            array = make_input(length, pattern)
            # True matches unbounded weighted queries. False matches both
            # bounded weighted queries and explicit unweighted=True queries.
            for check_unit in (True, False):
                functions = {name: getattr(module, name) for name in METHODS}
                expected = expected_flags(array, check_unit)
                for function in functions.values():
                    assert function(array, check_unit) == expected
                counts = {name: calibrate(function, array, check_unit,
                                          args.sample_time)
                          for name, function in functions.items()}
                samples = {name: [] for name in METHODS}
                enabled = gc.isenabled()
                gc.disable()
                try:
                    for repeat in range(args.repeats):
                        order = METHODS[repeat % 3:] + METHODS[:repeat % 3]
                        for name in order:
                            elapsed = batch(functions[name], array, check_unit,
                                            counts[name])
                            samples[name].append(elapsed / counts[name])
                finally:
                    if enabled:
                        gc.enable()
                medians = {name: statistics.median(values)
                           for name, values in samples.items()}
                record = {
                    'length': length, 'pattern': pattern,
                    'check_unit': check_unit, 'read_only': True,
                    'counts': counts, 'seconds': medians, 'samples': samples,
                    'speedup': {name: medians['existing'] / medians[name]
                                for name in METHODS},
                }
                records.append(record)
                print(f"n={length:>8} {pattern:17} unit={check_unit!s:5} "
                      f"cython={record['speedup']['combined_cython']:.3f}x "
                      f"cpp={record['speedup']['combined_cpp']:.3f}x", flush=True)
            del array
            gc.collect()
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cpu', type=int)
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--repeats', type=int, default=6)
    parser.add_argument('--sample-time', type=float, default=.02)
    args = parser.parse_args()
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})
    if args.repeats < 1 or args.sample_time <= 0:
        parser.error('repeats and sample-time must be positive')
    module, build = load_module(args.build_dir.resolve())
    verification = verify(module)
    print(f"Verified {verification['semantic_input_count']} semantic inputs "
          f"and {verification['dtype_input_count']} input dtypes", flush=True)
    records = [] if args.verify_only else measure(module, args)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'platform': platform.platform(), 'python': sys.version,
        'affinity': (sorted(os.sched_getaffinity(0))
                     if hasattr(os, 'sched_getaffinity') else None),
        'driver_sha256': digest(__file__), 'build': build,
        'verification': verification, 'measurements': records,
        'settings': {'lengths': LENGTHS, 'patterns': PATTERNS,
                     'repeats': args.repeats, 'sample_seconds': args.sample_time,
                     'read_only': True, 'rotating_order': True},
        'limitations': [
            'Microbenchmarks isolate classification and include a Python wrapper call.',
            'They do not establish end-to-end dijkstra gains.',
            'check_unit=False represents both bounded weighted and explicit unweighted modes.',
            'Timed arrays are contiguous; noncontiguous and read-only behavior is verified separately.',
            'No fast-math options or assumptions about finite values are used.',
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
