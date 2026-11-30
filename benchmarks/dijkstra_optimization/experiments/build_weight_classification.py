#!/usr/bin/env python3
"""Build isolated weight-classification kernels with comparable settings."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--cpu', type=int)
    args = parser.parse_args()
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    source = Path(__file__).resolve().parent
    work = args.build_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    inputs = {}
    for name in ('weight_classification.pyx', 'weight_classification.h'):
        shutil.copy(source / name, work / name)
        inputs[name] = digest(work / name)
    os.chdir(work)
    import Cython
    from Cython.Build import cythonize
    import numpy as np
    from setuptools import Extension, setup

    flags = ['-O3', '-DNDEBUG', '-std=c++17']
    directives = {'language_level': 3, 'freethreading_compatible': True}
    extension = Extension(
        'weight_classification', [str(work / 'weight_classification.pyx')],
        language='c++', include_dirs=[np.get_include(), str(work)],
        extra_compile_args=flags,
    )
    setup(name='weight_classification', packages=[],
          ext_modules=cythonize([extension], quiet=True, force=True,
                                compiler_directives=directives),
          script_args=['build_ext', '--force', '--build-lib', str(work),
                       '--build-temp', str(work / 'temp')])
    binary = work / ('weight_classification' + sysconfig.get_config_var('EXT_SUFFIX'))
    metadata = {
        'python': sys.version, 'numpy': np.__version__,
        'cython': Cython.__version__,
        'compiler': subprocess.check_output([os.environ['CXX'], '--version'],
                                            text=True).splitlines()[0],
        'compile_args': flags, 'cython_directives': directives,
        'input_sha256': inputs, 'binary_sha256': digest(binary),
        'driver_sha256': digest(__file__),
        'python_build_flags': {key: sysconfig.get_config_var(key) for key in
                               ('CC', 'CXX', 'CFLAGS', 'CCSHARED', 'LDSHARED')},
        'environment': {key: os.environ.get(key) for key in
                        ('CC', 'CXX', 'CFLAGS', 'CPPFLAGS', 'CXXFLAGS',
                         'LDFLAGS', 'LDSHARED')},
    }
    (work / 'build.json').write_text(json.dumps(metadata, indent=2) + '\n')


if __name__ == '__main__':
    main()
