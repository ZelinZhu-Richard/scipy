#!/usr/bin/env python3
"""Use the same process-isolated timing kernel for separate causal controls."""

import hashlib
import importlib.util
from pathlib import Path

import full_bench


HERE = Path(__file__).resolve().parent
CASE_SOURCE = HERE / 'forest_leaf_cases.py'
CASE_HASH = hashlib.sha256(CASE_SOURCE.read_bytes()).hexdigest()
REFERENCE = 'local-forest-leaf-controls:' + CASE_HASH


def benchmark_module(reference):
    if reference != REFERENCE:
        raise ValueError('Causal case source changed after the driver was launched')
    spec = importlib.util.spec_from_file_location('polaris_causal_cases', CASE_SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, CASE_HASH


def enumerate_cases(module):
    cls = module.DijkstraForestLeafControls
    return [(cls, 'time_public_dijkstra', (scenario,),
             f'{cls.__name__}.time_public_dijkstra(scenario={scenario!r})')
            for scenario in module.SCENARIOS]


if __name__ == '__main__':
    # Override only benchmark definitions and the worker entry point. SciPy
    # imports, input/result checks, public-call timing and accounting are shared.
    full_bench.ENTRY_POINT = Path(__file__).resolve()
    full_bench.HISTORICAL = REFERENCE
    full_bench.benchmark_module = benchmark_module
    full_bench.enumerate_cases = enumerate_cases
    full_bench.main()
