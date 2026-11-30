"""Build pinned, unmodified csgraph support modules without rebuilding SciPy.

The six support extensions and two Python modules come from --source-ref.
Installed SciPy still provides sparse containers, linear algebra, and other
dependencies. This is a focused csgraph integration build, not a full build.
"""

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import sysconfig

from build import BASELINE, digest


EXTENSIONS = {
    '_tools': 'c',
    '_traversal': 'c++',
    '_matching': 'c',
    '_flow': 'c',
    '_min_spanning_tree': 'c',
    '_reordering': 'c',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--source-ref', default=BASELINE)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    out = args.build_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / 'support_source'
    work.mkdir(exist_ok=True)
    os.environ.setdefault('CC', 'gcc')
    os.environ.setdefault('CXX', 'g++')
    os.chdir(out)

    import Cython
    from Cython.Build import cythonize
    import numpy as np
    import scipy
    from setuptools import Extension, setup

    source_ref = subprocess.check_output(
        ['git', '-C', str(repo), 'rev-parse', f'{args.source_ref}^{{commit}}'],
        text=True,
    ).strip()
    input_hashes = {}

    def copy_input(source, destination):
        data = subprocess.check_output(
            ['git', '-C', str(repo), 'show', f'{source_ref}:{source}'])
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        input_hashes[source] = digest(data)

    copy_input('scipy/sparse/csgraph/parameters.pxi', work / 'parameters.pxi')
    extensions = []
    compile_args = {
        'c': ['-O3', '-DNDEBUG', '-std=c17'],
        'c++': ['-O3', '-DNDEBUG', '-std=c++17'],
    }
    for name, language in EXTENSIONS.items():
        source = work / (name + '.pyx')
        copy_input(f'scipy/sparse/csgraph/{name}.pyx', source)
        extensions.append(Extension(
            'scipy.sparse.csgraph.' + name, [str(source)], language=language,
            include_dirs=[np.get_include(), str(work)],
            extra_compile_args=compile_args[language],
        ))
    directives = {'language_level': 3, 'freethreading_compatible': True}
    setup(
        name='csgraph_support', packages=[],
        ext_modules=cythonize(extensions, quiet=True, force=True,
                              compiler_directives=directives),
        script_args=['build_ext', '--force', '--build-lib', str(out),
                     '--build-temp', str(out / 'support_temp')],
    )
    copied_outputs = []
    for name in ('_validation.py', '_laplacian.py'):
        relative = 'scipy/sparse/csgraph/' + name
        copy_input(relative, out / relative)
        copied_outputs.append(relative)
    # Main installs this vendored dependency as namespace packages. Copy the
    # original source and license so optional pydata/sparse tests can collect.
    for name in ('version.py', '_structures.py', 'LICENSE.BSD'):
        source = 'scipy/_external/packaging_version/src/' + name
        relative = 'scipy/_external/packaging_version/' + name
        copy_input(source, out / relative)
        copied_outputs.append(relative)
    suffix = sysconfig.get_config_var('EXT_SUFFIX')
    binaries = ['scipy/sparse/csgraph/' + name + suffix for name in EXTENSIONS]
    metadata = {
        'format_version': 1,
        'scope': 'pinned csgraph modules with installed SciPy sparse containers',
        'source_commit': source_ref,
        'python': sys.version,
        'numpy': np.__version__,
        'support_scipy': scipy.__version__,
        'cython': Cython.__version__,
        'compilers': {
            name: subprocess.check_output(
                [*shlex.split(os.environ[name]), '--version'], text=True,
            ).splitlines()[0] for name in ('CC', 'CXX')
        },
        'extra_compile_args': compile_args,
        'compiler_directives': directives,
        'environment': {key: os.environ.get(key) for key in
                        ('CC', 'CXX', 'CFLAGS', 'CPPFLAGS', 'CXXFLAGS',
                         'LDFLAGS', 'LDSHARED')},
        'python_build_flags': {key: sysconfig.get_config_var(key) for key in
                               ('CC', 'CXX', 'CFLAGS', 'CCSHARED', 'LDSHARED')},
        'input_sha256': input_hashes,
        'output_sha256': {name: digest((out / name).read_bytes())
                          for name in binaries + copied_outputs},
    }
    temporary = out / 'support.json.tmp'
    temporary.write_text(json.dumps(metadata, indent=2) + '\n')
    temporary.replace(out / 'support.json')


if __name__ == '__main__':
    main()
