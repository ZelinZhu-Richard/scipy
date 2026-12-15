#!/usr/bin/env python3
"""Run the existing exact differential families against two full installations.

The local pipe carries only trusted, generated test inputs. Each interpreter
imports its own complete SciPy installation. Sparse buffer strides and input
read-only flags are restored after transport.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pickle
import struct
import subprocess
import sys
import time
import traceback


HERE = Path(__file__).resolve().parent


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def send(stream, value):
    data = pickle.dumps(value, protocol=5)
    stream.write(struct.pack('<Q', len(data)))
    stream.write(data)
    stream.flush()


def receive(stream):
    header = stream.read(8)
    if not header:
        return None
    size, = struct.unpack('<Q', header)
    data = stream.read(size)
    if len(data) != size:
        raise RuntimeError('Incomplete local worker response')
    return pickle.loads(data)


def array_layout(array):
    return {'writeable': array.flags.writeable,
            'strided_1d': array.ndim == 1 and array.strides != (array.itemsize,)}


def restore_layout(array, layout):
    import numpy as np
    if layout['strided_1d'] and array.size:
        backing = np.empty(array.size * 2, dtype=array.dtype)
        view = backing[::2]
        view[:] = array
        array = view
    array.flags.writeable = layout['writeable']
    return array


def graph_layout(graph):
    import numpy as np
    import scipy.sparse
    if scipy.sparse.issparse(graph):
        names = [name for name in ('data', 'indices', 'indptr', 'row', 'col')
                 if hasattr(graph, name)]
        return {'sparse': {name: array_layout(getattr(graph, name)) for name in names}}
    if np.ma.isMaskedArray(graph):
        return {'masked': array_layout(graph.data)}
    return {'dense': array_layout(graph)}


def restore_graph(graph, layout):
    if 'sparse' in layout:
        for name, value in layout['sparse'].items():
            setattr(graph, name, restore_layout(getattr(graph, name), value))
    elif 'masked' in layout:
        graph.data.flags.writeable = layout['masked']['writeable']
    else:
        graph = restore_layout(graph, layout['dense'])
    return graph


def input_snapshot(graph, kwargs):
    import numpy as np
    import scipy.sparse

    def record(array):
        array = np.asarray(array)
        return (array.shape, str(array.dtype), array.strides,
                array.flags.writeable,
                hashlib.sha256(array.tobytes()).hexdigest())

    if scipy.sparse.issparse(graph):
        values = [graph.shape] + [record(getattr(graph, name))
                                  for name in ('data', 'indices', 'indptr', 'row', 'col')
                                  if hasattr(graph, name)]
    elif np.ma.isMaskedArray(graph):
        values = [record(graph.data), record(np.ma.getmaskarray(graph))]
    else:
        values = [record(graph)]
    if isinstance(kwargs.get('indices'), np.ndarray):
        values.append(record(kwargs['indices']))
    return values


def provenance(site):
    import numpy
    import scipy
    import scipy.sparse.csgraph._shortest_path as extension
    if not Path(scipy.__file__).resolve().is_relative_to(site):
        raise RuntimeError(f'Incorrect complete SciPy import: {scipy.__file__}')
    return {'python': sys.version, 'numpy': numpy.__version__,
            'scipy': scipy.__version__, 'scipy_path': scipy.__file__,
            'extension': extension.__file__, 'extension_sha256': sha256(extension.__file__),
            'affinity': sorted(os.sched_getaffinity(0))}


def worker_main(site):
    from scipy.sparse.csgraph import dijkstra
    send(sys.stdout.buffer, provenance(site))
    while (request := receive(sys.stdin.buffer)) is not None:
        graph, layout, kwargs = request
        graph = restore_graph(graph, layout)
        try:
            before = input_snapshot(graph, kwargs)
            output = dijkstra(graph, **kwargs)
            if before != input_snapshot(graph, kwargs):
                raise AssertionError('Candidate changed caller-owned input buffers')
            result = {'result': output}
        except Exception:
            result = {'failure': traceback.format_exc()}
        send(sys.stdout.buffer, result)


class RemoteDijkstra:
    def __init__(self, process):
        self.process = process

    def dijkstra(self, graph, **kwargs):
        send(self.process.stdin, (graph, graph_layout(graph), kwargs))
        answer = receive(self.process.stdout)
        if answer is None:
            raise RuntimeError('Candidate full-install worker exited')
        if 'failure' in answer:
            raise RuntimeError(answer['failure'])
        return answer['result']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--baseline-site', type=Path)
    parser.add_argument('--candidate-site', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--seed', type=int, default=20261130)
    parser.add_argument('--iterations', type=int, default=500)
    parser.add_argument('--zero-iterations', type=int, default=300)
    parser.add_argument('--forest-iterations', type=int, default=200)
    args = parser.parse_args()
    if args.worker:
        return worker_main(args.candidate_site.resolve())
    if not __debug__:
        parser.error('Assertions must be enabled')
    if not args.output or not args.baseline_site:
        parser.error('--output and --baseline-site are required')
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    from scipy.sparse import csgraph as baseline
    baseline_info = provenance(args.baseline_site.resolve())
    spec = importlib.util.spec_from_file_location('existing_fuzz', HERE.parent / 'fuzz.py')
    fuzz = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fuzz)
    environment = os.environ.copy()
    environment['PYTHONPATH'] = str(args.candidate_site.resolve())
    command = [sys.executable, str(Path(__file__).resolve()), '--worker',
               '--candidate-site', str(args.candidate_site.resolve())]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
              'seed': args.seed, 'iterations': args.iterations,
              'zero_iterations': args.zero_iterations,
              'forest_iterations': args.forest_iterations,
              'cases_passed': 0, 'zero_cases_passed': 0, 'forest_cases_passed': 0,
              'runner_sha256': sha256(__file__),
              'family_source_sha256': sha256(HERE.parent / 'fuzz.py'),
              'baseline': baseline_info}
    start = time.monotonic()
    log_path = args.output.with_suffix('.stderr.txt')
    with log_path.open('w') as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=log,
                                   cwd='/tmp', env=environment)
        try:
            report['candidate'] = receive(process.stdout)
            if report['candidate'] is None:
                raise RuntimeError(f'Worker failed; inspect {log_path}')
            candidate = RemoteDijkstra(process)
            fuzz.run_cases(baseline, candidate, args.seed, args.iterations, report)
            fuzz.run_zero_component_cases(baseline, candidate, args.seed,
                                          args.zero_iterations, report)
            fuzz.run_forest_cases(baseline, candidate, args.seed,
                                 args.forest_iterations, report)
            report['status'] = 'passed'
        except Exception:
            report['status'] = 'failed'
            report['failure'] = traceback.format_exc()
        finally:
            process.stdin.close()
            process.wait(timeout=10)
    report['elapsed_seconds'] = time.monotonic() - start
    report['finished_utc'] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
