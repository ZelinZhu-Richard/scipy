#!/usr/bin/env python3
"""Verify that memory monitoring includes a child's separate process group."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('refusing to overwrite evidence')
    monitor = Path(__file__).with_name('run_limited.py')
    record_path = args.output.with_suffix('.monitor.json')
    log_path = args.output.with_suffix('.monitor.log')
    with tempfile.TemporaryDirectory(prefix='m1-monitor-tree-') as directory:
        marker = Path(directory) / 'child-survived.txt'
        child = (
            'import os,time; from pathlib import Path; '
            'data=bytearray(96*1024*1024); '
            'data[::4096]=b"x"*len(data[::4096]); '
            'print(os.getpid(),os.getpgrp(),len(data),flush=True); '
            f'time.sleep(3); Path({str(marker)!r}).write_text("survived")'
        )
        parent = (
            'import subprocess,sys; '
            f'subprocess.run([sys.executable,"-c",{child!r}],process_group=0)'
        )
        command = [sys.executable, str(monitor), '--log', str(log_path),
                   '--record', str(record_path), '--max-rss-gib', '0.05',
                   '--timeout-seconds', '15', '--', sys.executable, '-c', parent]
        result = subprocess.run(command, capture_output=True, text=True)
        measured = json.loads(record_path.read_text())
        assert measured['termination_reason'] == 'sampled descendant-tree RSS exceeded ceiling'
        assert measured['peak_sampled_aggregate_rss_bytes'] > measured['rss_limit_bytes']
        assert any(member['process_group'] != measured['root_child_pid']
                   for member in measured['peak_sample_processes'])
        assert result.returncode != 0
        assert not marker.exists()
        evidence = {
            'status': 'passed', 'command': command, 'monitor_exit_code': result.returncode,
            'monitor_sha256': hashlib.sha256(monitor.read_bytes()).hexdigest(),
            'checker_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'child_created_separate_process_group': True,
            'requested_child_allocation_bytes': 96 * 1024**2,
            'allocation_may_be_interrupted_before_completion': True,
            'sampled_tree_peak_bytes': measured['peak_sampled_aggregate_rss_bytes'],
            'child_survival_marker_absent': True,
            'monitor_record': str(record_path),
            'scope': 'sampled descendant inclusion and termination; not a hard transient-memory cap',
        }
    args.output.write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
