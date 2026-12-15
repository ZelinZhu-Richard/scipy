#!/usr/bin/env python3
"""Run a local build with a process-group RSS/time ceiling and durable evidence."""

import argparse
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time
from datetime import datetime, timezone


def group_rss(group):
    total = 0
    for path in Path('/proc').glob('[0-9]*/stat'):
        try:
            fields = path.read_text().rsplit(')', 1)[1].split()
            if int(fields[2]) == group:
                total += int(fields[21]) * os.sysconf('SC_PAGE_SIZE')
        except (OSError, ValueError, IndexError):
            pass
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--record', type=Path, required=True)
    parser.add_argument('--max-rss-gib', type=float, default=4)
    parser.add_argument('--timeout-seconds', type=float, default=3600)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command and command[0] == '--':
        command = command[1:]
    if not command:
        parser.error('a command is required')
    args.log.parent.mkdir(parents=True, exist_ok=True)
    args.record.parent.mkdir(parents=True, exist_ok=True)
    if args.log.exists() or args.record.exists():
        parser.error('refusing to overwrite existing evidence')
    started = datetime.now(timezone.utc).isoformat()
    before = time.monotonic()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    peak = 0
    reason = None
    with args.log.open('w') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        try:
            while process.poll() is None:
                rss = group_rss(process.pid)
                peak = max(peak, rss)
                if rss > args.max_rss_gib * 1024**3:
                    reason = 'aggregate process-group RSS exceeded ceiling'
                elif time.monotonic() - before > args.timeout_seconds:
                    reason = 'wall-time ceiling exceeded'
                if reason is not None:
                    break
                time.sleep(0.2)
        except KeyboardInterrupt:
            reason = 'explicit interruption'
        if reason is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
        code = process.wait()
    child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {
        'command': command, 'cwd': os.getcwd(), 'started_utc': started,
        'finished_utc': datetime.now(timezone.utc).isoformat(),
        'wall_seconds': time.monotonic() - before, 'exit_code': code,
        'peak_sampled_aggregate_rss_bytes': peak,
        'rss_sample_period_seconds': 0.2,
        'rss_limit_bytes': int(args.max_rss_gib * 1024**3),
        'timeout_seconds': args.timeout_seconds, 'termination_reason': reason,
        'child_user_cpu_seconds': child_after.ru_utime - child_before.ru_utime,
        'child_system_cpu_seconds': child_after.ru_stime - child_before.ru_stime,
        'affinity': sorted(os.sched_getaffinity(0)),
        'log': str(args.log.resolve()),
    }
    args.record.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2), flush=True)
    raise SystemExit(code if code >= 0 else 128 - code)


if __name__ == '__main__':
    main()
