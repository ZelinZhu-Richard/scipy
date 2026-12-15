#!/usr/bin/env python3
"""Run a local build with a sampled descendant-tree RSS/time ceiling."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time
from datetime import datetime, timezone


def owned_processes(root):
    """Include Ninja's separate command groups and any nested subprocesses."""
    processes = {}
    for path in Path('/proc').glob('[0-9]*/stat'):
        try:
            fields = path.read_text().rsplit(')', 1)[1].split()
            processes[int(path.parent.name)] = (
                int(fields[1]), int(fields[2]), int(fields[3]),
                int(fields[21]) * os.sysconf('SC_PAGE_SIZE'))
        except (OSError, ValueError, IndexError):
            pass
    owned = {root}
    while True:
        following = owned | {pid for pid, (parent, _, session, _) in processes.items()
                             if parent in owned or session == root}
        if following == owned:
            break
        owned = following
    return {pid: processes[pid] for pid in owned if pid in processes}


def signal_tree(root, signum):
    groups = {value[1] for value in owned_processes(root).values()}
    # The child is created in a new session. Never signal the monitor's group.
    for group in groups - {os.getpgrp()}:
        try:
            os.killpg(group, signum)
        except ProcessLookupError:
            pass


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
    peak_processes = []
    reason = None
    with args.log.open('w') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        try:
            while process.poll() is None:
                members = owned_processes(process.pid)
                rss = sum(value[3] for value in members.values())
                if rss > peak:
                    peak = rss
                    peak_processes = [
                        {'pid': pid, 'parent': values[0], 'process_group': values[1],
                         'session': values[2], 'rss_bytes': values[3]}
                        for pid, values in sorted(members.items())]
                if rss > args.max_rss_gib * 1024**3:
                    reason = 'sampled descendant-tree RSS exceeded ceiling'
                elif time.monotonic() - before > args.timeout_seconds:
                    reason = 'wall-time ceiling exceeded'
                if reason is not None:
                    break
                time.sleep(0.2)
        except KeyboardInterrupt:
            reason = 'explicit interruption'
        if reason is not None and process.poll() is None:
            signal_tree(process.pid, signal.SIGTERM)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                process.poll()  # Reap the root if it has exited.
                if not owned_processes(process.pid):
                    break
                time.sleep(0.05)
            signal_tree(process.pid, signal.SIGKILL)
        code = process.wait()
    child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {
        'command': command, 'cwd': os.getcwd(), 'started_utc': started,
        'finished_utc': datetime.now(timezone.utc).isoformat(),
        'wall_seconds': time.monotonic() - before, 'exit_code': code,
        'peak_sampled_aggregate_rss_bytes': peak,
        'peak_sample_processes': peak_processes,
        'root_child_pid': process.pid,
        'rss_scope': 'live descendant tree plus child session, including separate process groups',
        'rss_sample_period_seconds': 0.2,
        'rss_limit_bytes': int(args.max_rss_gib * 1024**3),
        'timeout_seconds': args.timeout_seconds, 'termination_reason': reason,
        'child_user_cpu_seconds': child_after.ru_utime - child_before.ru_utime,
        'child_system_cpu_seconds': child_after.ru_stime - child_before.ru_stime,
        'affinity': sorted(os.sched_getaffinity(0)),
        'log': str(args.log.resolve()),
        'monitor_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    args.record.write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2), flush=True)
    raise SystemExit(code if code >= 0 else 128 - code)


if __name__ == '__main__':
    main()
