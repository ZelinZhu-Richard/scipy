# Additional radix-heap experiments

These experiments supplement the ASV and full public-API timing runs. They do
not establish the requested 10x or 100x speedups.

## Process memory

Run from the repository root after building comparable isolated extensions:

```bash
python benchmarks/dijkstra_optimization/memory.py \
  --build-dir /absolute/path/to/builds-radix \
  --output benchmarks/dijkstra_optimization/experiments/radix-memory.json \
  --cpu 6
```

Choose an available CPU for `--cpu`, or omit it. The recorded run used CPU 6
while the separate timing experiment used CPU 2. This memory experiment makes
no timing claims.

The driver runs each implementation in a fresh subprocess, with three samples
per implementation and case. All graphs contain 100,000 vertices and 800,000
stored directed edges. Input construction occurs before measurement. The four
cases use continuous weights in [0, 1), integer weights in [0, 99], powers of
two spanning binary64 exponents -1074 through 1023, and 16 successive calls on
the continuous-weight graph. Each successive call releases the preceding
output, selects a new source, and retains its final output during measurement.
The last case is 16 separate public API calls, not a single 16-source call.

Every baseline/candidate pair must have identical graph and final-result
hashes. The driver verifies both binaries and the source snapshots in
`build.json`, and requires identical build configurations. The snapshot may be
older than the current checkout; the report identifies the precise inputs.

The recorded candidate is the radix integration before later zero-component
work. Its `_shortest_path.pyx` SHA-256 is
`826209445fcfa0598ab317c1ba414474a7bbf6a4f81ad7375fcfcf32fcfa52a1`.

| Case | Baseline total peak MiB | Radix total peak MiB | Baseline increase MiB | Radix increase MiB |
| --- | ---: | ---: | ---: | ---: |
| Continuous weights | 62.77 | 64.27 | 3.29 | 4.50 |
| Integer weights | 63.58 | 64.02 | 4.10 | 5.29 |
| Broad exponents | 65.96 | 64.36 | 6.61 | 4.99 |
| 16 successive calls | 63.65 | 64.62 | 3.98 | 5.00 |

These are medians across three independent process samples. The data show
about 1.0-1.2 MiB greater incremental resident memory for radix on the continuous,
integer, and repeated-query cases, and about 1.6 MiB less on this broad-exponent
case. This is a workload observation, not a general bound on radix memory.

### Interpretation and limits

Total resident memory includes Python, shared libraries, the input graph,
outputs, and allocator arenas. The reported observed peak is the larger of
`ru_maxrss` and the resident snapshots immediately after calls. Incremental
memory is the increase above the larger of the corresponding counters after
input setup. It is not an exact sum of queue allocations.

On Linux, the driver attempts to reset its own peak RSS after setup by writing
`5` to `/proc/self/clear_refs`. This succeeds for all 24 recorded samples. The
kernel interface is documented in [proc_pid_clear_refs(5)](https://man7.org/linux/man-pages/man5/proc_pid_clear_refs.5.html).
The driver uses `smaps_rollup` for current resident memory when available;
[proc_pid_statm(5)](https://man7.org/linux/man-pages/man5/proc_pid_statm.5.html)
explains why the faster `statm` counters are less accurate. Raw counters are
preserved because high-water and resident estimates can disagree by hundreds
of KiB. If reset fails or is disabled, input-construction peaks may hide some
call allocations.

Fresh-process variation, page residency, allocator retention, and the final
live result affect these measurements. They cannot prove the absence of leaks
or a worst-case memory bound. The repeated-call experiment does not measure
accumulation of bucket capacity across multiple source rows within one call.

## Sanitizers and portable bucket indexing

```bash
python benchmarks/dijkstra_optimization/experiments/run_radix_sanitizers.py \
  --build-dir /absolute/path/to/radix-sanitizer-build \
  --output benchmarks/dijkstra_optimization/experiments/radix-sanitizers.json \
  --cpu 6
```

The runner compiles `radix_heap_stress.cpp` with AddressSanitizer and
UndefinedBehaviorSanitizer. It tests the production header twice: once using
the native highest-set-bit operation and once using an isolated header copy
with the compiler-specific branch disabled. It records source/header/binary
hashes, compiler commands, diagnostics, and the exact transformation. It never
modifies the production header.

Both recorded runs completed **240,162 extractions and 44 reused-queue runs**,
with no AddressSanitizer or UndefinedBehaviorSanitizer diagnostics. Cases cover
broad finite binary64 encodings, subnormals, maximum finite weights, dense
mantissa ranges, repeated integer distances, signed zero, queue reuse, and
interleaved monotone insertion/extraction. An independent standard binary heap
checks every minimum; vertex associations, duplicate extraction, queue size,
and missing entries are also checked.

LeakSanitizer could not run in this traced environment. The first attempt
completed the queue assertions, then reported its ptrace limitation; the
observed error is retained in `leak-sanitizer-unavailable.txt`. The successful
recorded run therefore explicitly added `--no-leak-detection` to the command
above. Leak detection remains enabled by default in the reusable runner.

This verifies the portable indexing algorithm on the host GNU compiler. It
does not verify MSVC compilation, a 32-bit target, or sanitizer instrumentation
of the entire Cython extension.

## Restored-runtime robustness and dense crossover

[robust.md](robust.md) records the earlier binary-fallback correction, its
fresh 14-case controls, 1,615-test/6,000-case gate, and new native/portable
sanitizer results. Historical release results remain unchanged; residual
wide-key and cycle regressions are reported explicitly.

[dense-crossover.md](dense-crossover.md) records all 47 isolated dense-scan
controls and the active-vertex correctness argument. Broad dense dispatch is
rejected by larger positive, disconnected, and finite-limit controls. A
narrower [active-component policy](component-policy.md) subsequently passed
54 paired controls against the robust queue, 1,618 csgraph tests, and 6,000
differential cases. A complete combined run is still pending. These
experiments do not replace the fixed 24-case primary benchmark.
