"""Build two isolated shortest-path extensions with identical compiler options.

This focused build uses the installed NumPy/SciPy for unchanged supporting
modules. It is not a substitute for a complete SciPy platform build.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import sysconfig


BASELINE = "9b093b82af8ffbc0ef8256af5ef57482c46e8926"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--baseline-ref", default=BASELINE)
    parser.add_argument("--only", choices=("baseline", "candidate", "both"),
                        default="both")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    out = args.build_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("CC", "gcc")
    os.environ.setdefault("CXX", "g++")
    os.chdir(out)  # Do not import scipy from an unbuilt source checkout.

    import Cython
    from Cython.Build import cythonize
    import numpy as np
    import scipy
    from setuptools import Extension, setup

    metadata_path = out / "build.json"
    metadata = json.loads(metadata_path.read_text()) if metadata_path.exists() else {}
    resolved_baseline = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", f"{args.baseline_ref}^{{commit}}"],
        text=True,
    ).strip()
    configuration = {
        "python": sys.version,
        "numpy": np.__version__,
        "support_scipy": scipy.__version__,
        "cython": Cython.__version__,
        "compiler": subprocess.check_output(
            [*shlex.split(os.environ["CXX"]), "--version"],
            text=True).splitlines()[0],
        "extra_compile_args": ["-O3", "-DNDEBUG", "-std=c++17"],
        "compiler_directives": {"language_level": 3,
                                "freethreading_compatible": True},
        "environment": {key: os.environ.get(key) for key in
                        ("CC", "CXX", "CFLAGS", "CPPFLAGS", "CXXFLAGS",
                         "LDFLAGS", "LDSHARED")},
        "python_build_flags": {key: sysconfig.get_config_var(key) for key in
                               ("CC", "CXX", "CFLAGS", "CCSHARED", "LDSHARED")},
    }
    # Configuration belongs to each binary. A candidate-only rebuild must not
    # rewrite the provenance of an existing baseline binary.
    for key in configuration:
        metadata.pop(key, None)
    metadata.update({
        "format_version": 2,
        "scope": "isolated Cython extension with installed SciPy support modules",
    })
    variants = ("baseline", "candidate") if args.only == "both" else (args.only,)
    source_dir = repo / "scipy/sparse/csgraph"
    for variant in variants:
        module = "dijkstra_" + variant
        work = out / (variant + "_source")
        work.mkdir(exist_ok=True)
        filenames = ["_shortest_path.pyx", "parameters.pxi"]
        if variant == "candidate":
            filenames.extend(path.name for pattern in ("*.h", "*.hpp")
                             for path in sorted(source_dir.glob(pattern)))
        else:
            tracked = subprocess.check_output(
                ["git", "-C", str(repo), "ls-tree", "--name-only",
                 f"{resolved_baseline}:scipy/sparse/csgraph"], text=True,
            ).splitlines()
            filenames.extend(name for name in tracked
                             if name.endswith((".h", ".hpp")))
        input_hashes = {}
        for filename in filenames:
            if variant == "baseline":
                data = subprocess.check_output(
                    ["git", "-C", str(repo), "show",
                     f"{resolved_baseline}:scipy/sparse/csgraph/{filename}"])
            else:
                data = (source_dir / filename).read_bytes()
            name = module + ".pyx" if filename.endswith(".pyx") else filename
            (work / name).write_bytes(data)
            input_hashes[filename] = digest(data)
        source = work / (module + ".pyx")
        extension = Extension(
            module, [str(source)], language="c++",
            include_dirs=[np.get_include(), str(work)],
            extra_compile_args=configuration["extra_compile_args"],
        )
        setup(
            name=module, packages=[],
            ext_modules=cythonize(
                [extension], quiet=True, force=True,
                compiler_directives=configuration["compiler_directives"],
            ),
            script_args=["build_ext", "--force", "--build-lib", str(out),
                         "--build-temp", str(out / (variant + "_temp"))],
        )
        metadata[variant] = {
            "source_sha256": digest(source.read_bytes()),
            "input_sha256": input_hashes,
            "binary_sha256": digest(
                (out / (module + sysconfig.get_config_var("EXT_SUFFIX"))).read_bytes()),
            "configuration": configuration.copy(),
            "git_head": subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip(),
        }
        if variant == "baseline":
            metadata[variant]["baseline_commit"] = resolved_baseline
            metadata["baseline_ref"] = resolved_baseline
        temporary = metadata_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(metadata, indent=2) + "\n")
        temporary.replace(metadata_path)


if __name__ == "__main__":
    main()
