"""Plot all 24 original Dijkstra benchmark cases from a paired JSON report.

Example:
    python benchmarks/dijkstra_optimization/plot_results.py \
        --input benchmarks/dijkstra_optimization/results/final-all.json \
        --output benchmarks/dijkstra_optimization/results/primary-speedups.png \
        --svg benchmarks/dijkstra_optimization/results/primary-speedups.svg
"""

import argparse
import itertools
import json
import math
from pathlib import Path

COLORS = {'target': '#287A4D', 'improved': '#187D99', 'regressed': '#B7453E'}


def read_primary(path):
    report = json.loads(path.read_text())
    if 'run_complete' in report and report['run_complete'] is not True:
        raise ValueError('The measurement report is incomplete')
    primary = [row for row in report['results'] if row['suite'] == 'primary']
    if len(primary) != 24:
        raise ValueError(f'Expected all 24 primary cases, found {len(primary)}')

    groups = {'Dijkstra': {}, 'DijkstraDensity': {}}
    for row in primary:
        name = row['case'].partition('.')[0]
        if name not in groups:
            raise ValueError(f'Unexpected primary benchmark: {name}')
        parameters = row['parameters']
        if name == 'Dijkstra':
            key = (parameters['n'], parameters['min_only'], parameters['format'])
        else:
            key = (parameters['n'], parameters['density'])
        if key in groups[name]:
            raise ValueError(f'Duplicate primary benchmark parameters: {key}')
        times = row['median_seconds_per_call']
        if not all(math.isfinite(times[name]) and times[name] > 0
                   for name in ('baseline', 'candidate')):
            raise ValueError('Timings must be finite and positive')
        speedup = times['baseline'] / times['candidate']
        if not math.isclose(speedup, row['speedup'], rel_tol=1e-12):
            raise ValueError(f'Stored speedup disagrees with timings: {row["case"]}')
        groups[name][key] = row

    expected = {
        'Dijkstra': list(itertools.product((30, 300, 900), (True, False),
                                          ('random', 'star'))),
        'DijkstraDensity': list(itertools.product((10, 100, 1000),
                                                 (0.1, 0.3, 0.5, 0.9))),
    }
    for name, keys in expected.items():
        if set(groups[name]) != set(keys):
            raise ValueError(f'{name} does not match the original parameter set')
    ordered = {name: [groups[name][key] for key in keys]
               for name, keys in expected.items()}
    return report, ordered


def case_label(row):
    parameters = row['parameters']
    if row['case'].startswith('Dijkstra.'):
        return (f'n={parameters["n"]:,}, min_only={parameters["min_only"]}, '
                f'{parameters["format"]}')
    return f'n={parameters["n"]:,}, density={parameters["density"]:g}'


def color(speedup):
    if speedup >= 10:
        return COLORS['target']
    if speedup >= 1:
        return COLORS['improved']
    return COLORS['regressed']


def plot(report, groups, input_path, output, svg, dpi):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.ticker import FuncFormatter, LogLocator

    primary = [row for rows in groups.values() for row in rows]
    ratios = [row['speedup'] for row in primary]
    geometric_mean = math.exp(sum(math.log(value) for value in ratios) / 24)
    minimum = min(ratios)
    target_count = sum(value >= 10 for value in ratios)
    xmin = min(0.65, minimum * 0.65)
    xmax = max(16, max(ratios) * 2.8)

    plt.rcParams.update({
        'font.family': 'DejaVu Sans', 'font.size': 10.5,
        'axes.titlesize': 13, 'axes.labelsize': 11,
        'svg.fonttype': 'none', 'figure.facecolor': 'white',
        'savefig.facecolor': 'white',
    })
    figure, axes = plt.subplots(1, 2, figsize=(15, 9))
    figure.subplots_adjust(left=0.205, right=0.965, bottom=0.22,
                           top=0.79, wspace=0.72)
    for axis, (name, rows) in zip(axes, groups.items()):
        values = [row['speedup'] for row in rows]
        y = list(range(len(rows)))
        axis.set_xscale('log')
        axis.set_xlim(xmin, xmax)
        axis.set_ylim(len(rows) - 0.3, -0.7)
        axis.axvspan(xmin, 1, color=COLORS['regressed'], alpha=0.035, zorder=0)
        axis.barh(y, [value - 1 for value in values], left=1,
                  color=[color(value) for value in values], height=0.54,
                  zorder=3)
        axis.scatter(values, y, c=[color(value) for value in values], s=15,
                     zorder=4)
        axis.axvline(1, color='#333333', linestyle='--', linewidth=1.1, zorder=2)
        axis.axvline(10, color=COLORS['target'], linestyle='--', linewidth=1.1,
                     zorder=2)
        axis.set_yticks(y, [case_label(row) for row in rows])
        axis.tick_params(axis='y', length=0, pad=8, labelsize=10)
        axis.tick_params(axis='x', which='both', color='#999999')
        axis.xaxis.set_major_locator(LogLocator(base=10, subs=(1,)))
        axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f'{value:g}×'))
        axis.grid(axis='x', which='major', color='#DADADA', linewidth=0.7,
                  zorder=0)
        for boundary in (3.5, 7.5):
            axis.axhline(boundary, color='#E9E9E9', linewidth=0.8, zorder=0)
        for index, value in enumerate(values):
            label = f'{value:,.0f}×' if value >= 1000 else f'{value:.3g}×'
            axis.annotate(label, (value, index),
                          xytext=(6 if value >= 1 else -6, 0),
                          textcoords='offset points', va='center',
                          ha='left' if value >= 1 else 'right', fontsize=9.5,
                          color='#222222')
        for spine in ('top', 'right', 'left'):
            axis.spines[spine].set_visible(False)
        axis.spines['bottom'].set_color('#BBBBBB')
        axis.set_title(f'{name}: 12 original cases', loc='left', pad=18,
                       fontweight='bold')
        axis.set_xlabel('Speedup over baseline (log scale)', labelpad=10)

    figure.text(0.055, 0.945, 'SciPy Dijkstra: all 24 original benchmarks',
                fontsize=22, fontweight='bold', ha='left', color='#17252B')
    figure.text(0.055, 0.895,
                f'Geometric mean {geometric_mean:.3g}×   |   '
                f'Minimum {minimum:.3g}×   |   '
                f'{target_count}/24 cases reach the 10× target',
                fontsize=13.5, ha='left', color='#394B54')
    figure.legend(handles=[
        Patch(color=COLORS['target'], label='At least 10×'),
        Patch(color=COLORS['improved'], label='At least 1×, below 10×'),
        Patch(color=COLORS['regressed'], label='Below 1×: slower'),
    ], loc='lower center', bbox_to_anchor=(0.56, 0.105), ncol=3,
       frameon=False, fontsize=11)

    build = report.get('metadata', {}).get('build_metadata', {})
    baseline = build.get('baseline', {}).get('baseline_commit',
                                            build.get('baseline_ref', 'not recorded'))
    baseline = baseline[:12] if baseline != 'not recorded' else baseline
    sample_counts = [len(row['samples_seconds_per_call']['baseline'])
                     for row in primary]
    sample_label = (str(min(sample_counts)) if min(sample_counts) == max(sample_counts)
                    else f'{min(sample_counts)}–{max(sample_counts)}')
    figure.text(0.055, 0.06,
                f'Ratios of median end-to-end times; {sample_label} samples per case. '
                f'Graph construction excluded. Baseline: {baseline}.',
                fontsize=9.5, ha='left', color='#555555')
    figure.text(0.055, 0.035, f'Data: {input_path.name}. New workload cases are separate.',
                fontsize=9.5, ha='left', color='#555555')
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=dpi)
    if svg is not None:
        svg.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(svg)
    plt.close(figure)
    return {'primary_cases': len(primary), 'geometric_mean_speedup': geometric_mean,
            'minimum_speedup': minimum, 'cases_at_least_10x': target_count}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--svg', type=Path)
    parser.add_argument('--dpi', type=int, default=220)
    args = parser.parse_args()
    if args.output.suffix.lower() != '.png':
        parser.error('--output must be a PNG path')
    if args.svg is not None and args.svg.suffix.lower() != '.svg':
        parser.error('--svg must be an SVG path')
    if args.dpi <= 0:
        parser.error('--dpi must be positive')
    report, groups = read_primary(args.input)
    summary = plot(report, groups, args.input, args.output, args.svg, args.dpi)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
