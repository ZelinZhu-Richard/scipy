#!/usr/bin/env python3
"""Measure unchanged Dijkstra cases using separate complete SciPy installations.

Each process block has fresh baseline and candidate interpreters. No extension
is replaced or rebound across installations. The historical benchmark source
is read from Git, so upstream RNG-keyword edits cannot silently change inputs.
"""

import argparse
from datetime import datetime, timezone
import gc
import hashlib
import importlib
import itertools
import json
import math
import os
from pathlib import Path
import re
import resource
import statistics
import subprocess
import sys
import time
import types


REPO = Path(__file__).resolve().parents[3]
ENTRY_POINT = Path(__file__).resolve()
BENCHMARK = 'benchmarks/benchmarks/sparse_csgraph_dijkstra.py'
HISTORICAL = 'd55149bd3b96a72eaa85b8c0fe542cbf8596e3ee'
PRIMARY = ('Dijkstra', 'DijkstraDensity')
ADDITIONAL = (
    'DijkstraSparse', 'DijkstraLimited', 'DijkstraDuplicateSources',
    'DijkstraRepeatedSources', 'DijkstraUnitFrontier',
    'DijkstraZeroWeightConnectivity', 'DijkstraWideKeys',
    'DijkstraForests', 'DijkstraComponentPolicy', 'DijkstraIndexNormalization',
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def benchmark_module(ref):
    source = subprocess.check_output(
        ['git', '-C', str(REPO), 'show', f'{ref}:{BENCHMARK}'])
    sys.path.insert(0, str(REPO / 'benchmarks'))
    importlib.import_module('benchmarks')
    module = types.ModuleType('benchmarks._polaris_historical')
    module.__package__ = 'benchmarks'
    module.__file__ = f'git:{ref}:{BENCHMARK}'
    exec(compile(source, module.__file__, 'exec'), module.__dict__)
    return module, hashlib.sha256(source).hexdigest()


def enumerate_cases(module):
    answer = []
    for name in PRIMARY + ADDITIONAL:
        cls = getattr(module, name)
        for parameters in itertools.product(*cls.params):
            for method in sorted(x for x in dir(cls) if x.startswith('time_')):
                label = ', '.join(f'{key}={value!r}' for key, value in
                                  zip(cls.param_names, parameters))
                answer.append((cls, method, parameters,
                               f'{name}.{method}({label})'))
    if len(answer) != 88:
        raise AssertionError(f'Expected all 88 cases, found {len(answer)}')
    return answer


def array_record(value):
    import numpy as np
    value = np.asarray(value)
    return {'shape': list(value.shape), 'dtype': str(value.dtype),
            'sha256': hashlib.sha256(value.tobytes(order='C')).hexdigest()}


def input_record(instance):
    import numpy as np
    import scipy.sparse
    result = {}
    for name, value in vars(instance).items():
        if scipy.sparse.issparse(value):
            graph = value if value.format == 'csr' else value.tocsr()
            result[name] = {
                'type': type(value).__name__, 'format': value.format,
                'shape': list(value.shape), 'dtype': str(value.dtype),
                'data': array_record(graph.data),
                'indices': array_record(graph.indices),
                'indptr': array_record(graph.indptr),
            }
        elif isinstance(value, np.ndarray):
            result[name] = array_record(value)
        elif isinstance(value, (int, float, bool, str)):
            result[name] = value
        else:
            raise TypeError(f'Unrecorded input {name}: {type(value)}')
    return result


def capture_result(module, method, parameters):
    saved = {name: getattr(module, name) for name in ('dijkstra', 'shortest_path')}
    found = []

    def wrapped(function):
        def call(*args, **kwargs):
            result = function(*args, **kwargs)
            found.append(result)
            return result
        return call

    for name, function in saved.items():
        setattr(module, name, wrapped(function))
    try:
        method(*parameters)
    finally:
        for name, function in saved.items():
            setattr(module, name, function)
    if len(found) != 1:
        raise AssertionError('Expected exactly one public shortest-path call')
    output = found[0]
    parts = output if isinstance(output, tuple) else (output,)
    return {'distances': array_record(parts[0]),
            'return_shapes_dtypes': [
                {'shape': list(x.shape), 'dtype': str(x.dtype)} for x in parts]}


def batch(method, parameters, number):
    enabled = gc.isenabled()
    gc.disable()
    try:
        start = time.perf_counter_ns()
        for _ in range(number):
            method(*parameters)
        return (time.perf_counter_ns() - start) * 1e-9
    finally:
        if enabled:
            gc.enable()


def worker_main(args):
    import importlib.metadata
    import numpy as np
    import scipy
    import scipy.sparse.csgraph._shortest_path as extension
    if args.site and not Path(scipy.__file__).resolve().is_relative_to(args.site):
        raise RuntimeError(f'Wrong SciPy import: {scipy.__file__}')
    module, benchmark_hash = benchmark_module(args.benchmark_ref)
    inventory = enumerate_cases(module)
    instance = method = parameters = None
    for line in sys.stdin:
        request = json.loads(line)
        command = request['command']
        if command == 'metadata':
            packages = {}
            for name in ('numpy', 'Cython', 'meson', 'meson-python', 'pybind11',
                         'pythran', 'scipy-openblas32', 'sparse', 'numba'):
                try:
                    packages[name] = importlib.metadata.version(name)
                except importlib.metadata.PackageNotFoundError:
                    packages[name] = None
            answer = {
                'python': sys.version, 'executable': sys.executable,
                'scipy_version': scipy.__version__, 'scipy_path': scipy.__file__,
                'extension_path': extension.__file__,
                'extension_sha256': digest(extension.__file__),
                'benchmark_ref': args.benchmark_ref,
                'benchmark_sha256': benchmark_hash,
                'driver_sha256': digest(__file__), 'packages': packages,
                'entry_point_sha256': digest(ENTRY_POINT),
                'affinity': sorted(os.sched_getaffinity(0)),
                'threads': {x: os.environ.get(x) for x in
                            ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS',
                             'MKL_NUM_THREADS')},
                'inventory': [x[3] for x in inventory],
            }
        elif command == 'setup':
            # A bound method owns its instance. Release the previous graph
            # before generating the next one, outside the timed endpoint.
            method = instance = None
            cls, name, parameters, label = inventory[request['index']]
            instance = cls()
            instance.setup(*parameters)
            method = getattr(instance, name)
            answer = {'case': label, 'inputs': input_record(instance)}
            if request.get('check', True):
                answer['output'] = capture_result(module, method, parameters)
        elif command == 'warmup':
            for _ in range(request['number']):
                method(*parameters)
            answer = {'done': True}
        elif command == 'calibrate':
            number = 1
            while True:
                elapsed = batch(method, parameters, number)
                if elapsed >= request['target']:
                    break
                number *= max(2, min(20, math.ceil(
                    request['target'] / max(elapsed, 1e-9))))
            answer = {'number': number, 'elapsed_seconds': elapsed}
        elif command == 'batch':
            elapsed = batch(method, parameters, request['number'])
            answer = {'elapsed_seconds': elapsed, 'number': request['number'],
                      'seconds_per_call': elapsed / request['number']}
        elif command == 'usage':
            answer = {'peak_process_rss_bytes':
                      resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                      'scope': 'worker lifetime including graph setup and checks'}
        elif command == 'quit':
            return
        else:
            raise ValueError(command)
        print(json.dumps(answer, allow_nan=False), flush=True)


class Worker:
    def __init__(self, args, name, site, block):
        environment = os.environ.copy()
        for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
            environment[key] = '1'
        environment['SCIPY_XSLOW'] = '1'
        if site:
            environment['PYTHONPATH'] = str(site)
        else:
            environment.pop('PYTHONPATH', None)
        self.log_path = args.output.with_suffix(f'.{name}.block{block}.stderr.txt')
        self.log = self.log_path.open('w')
        command = [sys.executable, str(ENTRY_POINT), '--worker',
                   '--benchmark-ref', args.benchmark_ref]
        if site:
            command += ['--site', str(site)]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=self.log,
                                        text=True, cwd='/tmp', env=environment)

    def call(self, command, **kwargs):
        self.process.stdin.write(json.dumps({'command': command, **kwargs}) + '\n')
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError(f'Worker exited; inspect {self.log_path}')
        return json.loads(line)

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.write('{"command":"quit"}\n')
            self.process.stdin.flush()
            self.process.wait(timeout=10)
        self.log.close()


def atomic_json(path, record):
    temporary = path.with_suffix(path.suffix + '.partial')
    temporary.write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def summarize(record):
    rows = {}
    for block in record['blocks']:
        for row in block['cases']:
            implementations = list(block['metadata'])
            target = rows.setdefault(row['case'], {name: [] for name in implementations})
            for name in target:
                target[name].append(statistics.mean(
                    pair[name]['seconds_per_call'] for pair in row['samples']))
    per_case = []
    for case, values in rows.items():
        medians = {name: statistics.median(times) for name, times in values.items()}
        result = {'case': case, 'process_means': values,
                  'median_process_mean': medians,
                  'speedup': medians['baseline'] / medians['candidate']}
        if 'previous' in medians:
            result['incremental_speedup'] = medians['previous'] / medians['candidate']
            result['previous_speedup'] = medians['baseline'] / medians['previous']
        per_case.append(result)
    groups = {}
    families = sorted({row['case'].split('.')[0] for row in per_case})
    for group in ('primary', 'additional', 'all', *families):
        if group in families:
            selected = [row for row in per_case if row['case'].split('.')[0] == group]
        else:
            selected = [r for r in per_case if group == 'all' or
                        (r['case'].split('.')[0] in PRIMARY) == (group == 'primary')]
        if selected:
            ratios = [r['speedup'] for r in selected]
            groups[group] = {'count': len(ratios),
                             'geometric_mean_speedup': math.exp(statistics.mean(
                                 math.log(x) for x in ratios)),
                             'median_speedup': statistics.median(ratios),
                             'minimum_speedup': min(ratios),
                             'maximum_speedup': max(ratios)}
            for key in ('incremental_speedup', 'previous_speedup'):
                if all(key in row for row in selected):
                    groups[group]['geometric_mean_' + key] = math.exp(
                        statistics.mean(math.log(row[key]) for row in selected))
    return {
        'per_case_estimator': 'ratio of median process mean call times',
        'aggregate_estimator': 'equally weighted geometric mean of per-case speedups',
        'per_case': per_case, 'groups': groups,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--site', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--baseline-site', type=Path)
    parser.add_argument('--candidate-site', type=Path)
    parser.add_argument('--previous-site', type=Path)
    parser.add_argument('--benchmark-ref', default=HISTORICAL)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--blocks', type=int, default=3)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--sample-time', type=float, default=0.05)
    parser.add_argument('--warmups', type=int, default=2)
    parser.add_argument('--cpu', type=int, default=2)
    parser.add_argument('--case-regex')
    parser.add_argument('--inventory-only', action='store_true')
    parser.add_argument('--baseline-manifest', type=Path)
    parser.add_argument('--candidate-manifest', type=Path)
    parser.add_argument('--previous-manifest', type=Path)
    parser.add_argument('--expected-inputs', type=Path,
                        help='prior inventory whose generated input hashes must match')
    args = parser.parse_args()
    if args.worker:
        return worker_main(args)
    if args.blocks < 1 or args.repeats < 1:
        parser.error('--blocks and --repeats must be positive')
    if not math.isfinite(args.sample_time) or args.sample_time <= 0:
        parser.error('--sample-time must be finite and positive')
    if args.warmups < 0:
        parser.error('--warmups must be nonnegative')
    try:
        pattern = re.compile(args.case_regex) if args.case_regex else None
    except re.error as error:
        parser.error(f'invalid --case-regex: {error}')
    if args.output is None:
        parser.error('--output is required')
    if args.output.exists():
        parser.error('refusing to overwrite existing evidence')
    if not args.inventory_only and (not args.baseline_site or not args.candidate_site):
        parser.error('two complete installation site directories are required')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    os.sched_setaffinity(0, {args.cpu})
    record = {'started_utc': datetime.now(timezone.utc).isoformat(),
              'driver_sha256': digest(__file__), 'arguments': {
                  k: str(v) if isinstance(v, Path) else v
                  for k, v in vars(args).items()},
              'run_complete': False, 'blocks': []}
    record['entry_point_sha256'] = digest(ENTRY_POINT)
    record['platform'] = list(os.uname())
    record['cpu_model'] = next((line.partition(':')[2].strip()
                               for line in Path('/proc/cpuinfo').read_text().splitlines()
                               if line.startswith('model name')), None)
    record['build_manifests'] = {}
    expected_inputs = None
    if args.expected_inputs:
        previous = json.loads(args.expected_inputs.read_text())
        if not previous.get('run_complete'):
            raise ValueError('Expected input inventory is incomplete')
        expected_inputs = {row['case']: row['setup']['baseline']['inputs']
                           for row in previous['blocks'][0]['cases']}
        record['expected_input_inventory_sha256'] = digest(args.expected_inputs)
    for name in ('baseline', 'candidate', 'previous'):
        path = getattr(args, f'{name}_manifest')
        if path:
            record['build_manifests'][name] = json.loads(path.read_text())
    atomic_json(args.output, record)
    for block_index in range(1 if args.inventory_only else args.blocks):
        names = ('baseline',) if args.inventory_only else ('baseline', 'candidate')
        if args.previous_site and not args.inventory_only:
            names = ('baseline', 'previous', 'candidate')
        workers = {name: Worker(args, name, getattr(args, f'{name}_site'), block_index)
                   for name in names}
        try:
            metadata = {name: worker.call('metadata') for name, worker in workers.items()}
            if len({value['benchmark_sha256'] for value in metadata.values()}) != 1:
                raise AssertionError('Workers loaded different benchmark definitions')
            for name, expected in record['build_manifests'].items():
                if name not in metadata:
                    continue  # Inventory-only mode starts only the baseline worker.
                if metadata[name]['extension_sha256'] != expected['extension_sha256']:
                    raise AssertionError(f'{name} binary differs from its build manifest')
                if metadata[name]['extension_path'] != expected['extension_path']:
                    raise AssertionError(f'{name} imported extension path changed')
            cases = metadata['baseline']['inventory']
            if any(value['inventory'] != cases for value in metadata.values()):
                raise AssertionError('Case inventories differ')
            selected = [(index, label) for index, label in enumerate(cases)
                        if pattern is None or pattern.search(label)]
            if not selected:
                raise ValueError('--case-regex selected no benchmark cases')
            block = {'index': block_index, 'metadata': metadata, 'cases': []}
            record['blocks'].append(block)
            for index, label in selected:
                setup = {name: worker.call('setup', index=index,
                                          check=not args.inventory_only)
                         for name, worker in workers.items()}
                if expected_inputs is not None:
                    for name in names:
                        if setup[name]['inputs'] != expected_inputs[label]:
                            raise AssertionError(f'{name} historical input mismatch: {label}')
                row = {'case': label, 'setup': setup}
                block['cases'].append(row)
                if args.inventory_only:
                    atomic_json(args.output, record)
                    continue
                for name in names[1:]:
                    if setup['baseline']['inputs'] != setup[name]['inputs']:
                        raise AssertionError(f'{name} input mismatch: {label}')
                    if setup['baseline']['output'] != setup[name]['output']:
                        raise AssertionError(f'{name} exact-distance/shape/dtype mismatch: {label}')
                row['correctness'] = 'exact_distance_bytes_and_return_shapes_dtypes'
                for worker in workers.values():
                    worker.call('warmup', number=args.warmups)
                calibration = {name: worker.call('calibrate', target=args.sample_time)
                               for name, worker in workers.items()}
                row['calibration'] = calibration
                row['samples'] = []
                for repeat in range(args.repeats):
                    offset = (repeat + index + block_index) % len(names)
                    order = names[offset:] + names[:offset]
                    if len(names) > 2 and block_index % 2:
                        order = order[::-1]
                    pair = {'order': list(order), 'repeat': repeat}
                    for name in order:
                        pair[name] = workers[name].call(
                            'batch', number=calibration[name]['number'])
                    row['samples'].append(pair)
                atomic_json(args.output, record)
                print(f'block {block_index + 1}/{args.blocks}: {label}', flush=True)
            block['resource_usage'] = {name: worker.call('usage')
                                       for name, worker in workers.items()}
        finally:
            for worker in workers.values():
                worker.close()
    record['run_complete'] = True
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    if not args.inventory_only:
        record['summary'] = summarize(record)
    atomic_json(args.output, record)


if __name__ == '__main__':
    main()
