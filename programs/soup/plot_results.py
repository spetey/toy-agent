#!/usr/bin/env python3
"""Plots and summary table for the fb1d8 soup experiments
(docs/fb1d-soup-results.md).  Reads programs/soup/results/{bff,fb1d8}/*.csv,
writes PNGs and summary.md next to them.

  agent-venv/bin/python programs/soup/plot_results.py
"""
import csv, glob, os, re, sys
from collections import defaultdict
os.environ.setdefault('MPLCONFIGDIR', os.environ.get('TMPDIR', '/tmp'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'results')
COLORS = {0: '#4477aa', 0.1: '#66ccee', 0.25: '#228833', 0.5: '#ccbb44', 0.75: '#ee6677', 'bff': '#aa3377'}
STYLE = {'cubff': '-', 'reversible': '--'}


def read(path):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    out = defaultdict(list)
    for r in rows:
        for k, v in r.items():
            try:
                out[k].append(float(v))
            except (TypeError, ValueError):
                out[k].append(v)
    return out


def runs(pattern):
    """name -> (protocol, mode, z, seed, data)"""
    found = {}
    for path in sorted(glob.glob(os.path.join(RES, 'fb1d8', pattern))):
        m = re.match(r'(cubff|reversible)_(\w+?)_z([\d.]+)_s(\d+)\.csv', os.path.basename(path))
        if not m:
            continue
        found[os.path.basename(path)] = (m.group(1), m.group(2), float(m.group(3)), int(m.group(4)), read(path))
    return found


def bff_runs():
    out = {}
    for path in sorted(glob.glob(os.path.join(RES, 'bff', 'bff_noheads_*.csv'))):
        m = re.search(r'_s(\d+)\.csv', path)
        out[int(m.group(1))] = read(path)
    return out


def fig_baseline(bff, fb):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for seed, d in sorted(bff.items()):
        ax.plot(d['epoch'], d['higher_entropy'], color=COLORS['bff'], alpha=0.7, lw=1,
                label='BFF (cubff bff_noheads)' if seed == min(bff) else None)
    for name, (proto, mode, z, seed, d) in sorted(fb.items()):
        if mode != 'uniform':
            continue
        ax.plot(d['epoch'], d['higher_entropy'], STYLE[proto], color=COLORS[0], lw=1.2,
                label=f'fb1d8, {proto} protocol' if seed == 0 else None)
    ax.axhline(0, color='#888', lw=0.5)
    ax.set_xlabel('epoch'); ax.set_ylabel('high-order entropy (bits/byte)')
    ax.set_title('Uniform random soup, 2^16 programs: BFF vs fb1d8')
    ax.legend(loc='upper left', fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(RES, 'baseline_uniform.png'), dpi=130); plt.close(fig)


def fig_reservoir(fb, mode, fname, title, xmax=None):
    cols = [('higher_entropy', 'high-order entropy'), ('zero_bytes_frac', 'zero bytes (fraction)'),
            ('zero_progs_frac', 'all-zero programs (fraction)'), ('rep_frac', 'replicators (fraction of nonzero programs)')]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    for ax, (col, lab) in zip(axes.flat, cols):
        seen = set()
        for name, (proto, m, z, seed, d) in sorted(fb.items()):
            if m != mode or col not in d:
                continue
            key = (proto, z)
            ax.plot(d['epoch'], d[col], STYLE[proto], color=COLORS.get(z, 'k'), lw=1,
                    alpha=0.9 if seed == 0 else 0.5,
                    label=f'z={z} {proto}' if key not in seen else None)
            seen.add(key)
        ax.set_ylabel(lab); ax.set_xlabel('epoch')
        if xmax:
            ax.set_xlim(0, xmax)
        if col == 'rep_frac' and mode.endswith('seeded'):
            for z in (0.1, 0.25, 0.5, 0.75):
                ax.axhline(z, color=COLORS[z], lw=0.5, ls=':')
    axes[0, 0].legend(fontsize=7, ncol=2)
    fig.suptitle(title)
    fig.tight_layout(); fig.savefig(os.path.join(RES, fname), dpi=130); plt.close(fig)


def fig_fb1d16():
    paths = sorted(glob.glob(os.path.join(RES, 'fb1d16', '*.csv')))
    if not paths:
        return
    cols = [('higher_entropy', 'high-order entropy (bits/byte)'), ('zero_cells_frac', 'zero cells (fraction)'),
            ('zero_progs_frac', 'all-zero programs (fraction)'), ('rep_frac', 'replicators (fraction of nonzero programs)')]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, (col, lab) in zip(axes.flat, cols):
        for path in paths:
            d = read(path); name = os.path.basename(path)[:-4]
            z = 0.5 if 'z0.5' in name else 0
            ax.plot(d['epoch'], d[col], '-' if 'seeded' not in name else '--', color=COLORS[z], lw=1, label=name)
        ax.set_ylabel(lab); ax.set_xlabel('epoch')
    axes[0, 0].legend(fontsize=7)
    fig.suptitle('16-bit fb1d pilot (fb1d.py, 2^12 programs, cubff protocol)')
    fig.tight_layout(); fig.savefig(os.path.join(RES, 'fb1d16_pilot.png'), dpi=130); plt.close(fig)


def fig_rep_vs_z(fb, bffseed):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    ax = axes[0]
    for name, (proto, mode, z, seed, d) in sorted(fb.items()):
        if mode != 'seeded':
            continue
        ax.plot(d['epoch'], d['rep_frac'], STYLE[proto], color=COLORS[z], lw=1, alpha=0.9 if seed == 0 else 0.4,
                label=f'z={z} {proto}' if seed == 0 else None)
    for seed, d in sorted(bffseed.items()):
        both = [a + b for a, b in zip(d['rep_frac'], d['rep_rev_frac'])]
        ax.plot(d['epoch'], both, '-', color=COLORS['bff'], lw=1.2, alpha=0.8,
                label='BFF, seeded palindrome (exact + mirror copies)' if seed == min(bffseed) else None)
    ax.set_xscale('log'); ax.set_xlabel('epoch'); ax.set_ylabel('replicator fraction')
    ax.set_title('1% seeded replicators: fb1d8 (by zero fraction z) vs BFF')
    ax.legend(fontsize=7, ncol=2)
    ax = axes[1]
    peak = defaultdict(list); final = defaultdict(list); integ = defaultdict(list)
    for name, (proto, mode, z, seed, d) in fb.items():
        if mode != 'seeded':
            continue
        peak[(proto, z)].append(max(d['rep_frac']))
        final[(proto, z)].append(d['rep_frac'][-1])
    for proto in ('cubff', 'reversible'):
        zs = sorted(z for (p, z) in peak if p == proto)
        ax.plot(zs, [sum(peak[(proto, z)]) / len(peak[(proto, z)]) for z in zs], 'o' + STYLE[proto],
                color='#4477aa', label=f'peak, {proto}')
        ax.plot(zs, [sum(final[(proto, z)]) / len(final[(proto, z)]) for z in zs], 's' + STYLE[proto],
                color='#ee6677', label=f'final (epoch 1024), {proto}')
    ax.plot([0, 0.8], [0, 0.8], ':', color='#888', label='bound: fraction = z')
    ax.set_xlabel('initial zero-program fraction z'); ax.set_ylabel('replicator fraction (mean over seeds)')
    ax.set_title('Replicator fraction against the zero supply')
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(RES, 'replicators_vs_z.png'), dpi=130); plt.close(fig)
    return peak, final


def summary(bff, fb, bffseed, peak, final):
    lines = ['# Soup results summary (generated by plot_results.py)', '']
    lines += ['## BFF baseline (cubff bff_noheads, 2^16 programs)', '',
              '| seed | epochs run | final high-order entropy | max | first epoch > 1.0 |', '|---|---|---|---|---|']
    for seed, d in sorted(bff.items()):
        he = d['higher_entropy']; ep = d['epoch']
        first = next((int(e) for e, h in zip(ep, he) if h > 1.0), None)
        lines.append(f'| {seed} | {int(ep[-1])} | {he[-1]:.3f} | {max(he):.3f} | {first if first else "none"} |')
    lines += ['', '## fb1d8 runs (engine, 2^16 programs)', '',
              '| run | epochs | final higher entropy | max | zero bytes first/last | zero programs first/last | rep frac max | rep frac final | top count max |',
              '|---|---|---|---|---|---|---|---|---|']
    for name, (proto, mode, z, seed, d) in sorted(fb.items()):
        he = d['higher_entropy']
        lines.append(f'| {name[:-4]} | {int(d["epoch"][-1])} | {he[-1]:.4f} | {max(he):.4f} | '
                     f'{d["zero_bytes_frac"][0]:.3f}/{d["zero_bytes_frac"][-1]:.3f} | '
                     f'{d["zero_progs_frac"][0]:.3f}/{d["zero_progs_frac"][-1]:.3f} | '
                     f'{max(d["rep_frac"]):.4f} | {d["rep_frac"][-1]:.4f} | {int(max(d["top_count"]))} |')
    if bffseed:
        lines += ['', '## BFF with 1% seeded palindromic replicators (engine, bff language)', '',
                  '| seed | epochs | exact copiers final | mirror copiers final | exact + mirror max | first epoch > 0.5 | higher entropy final |', '|---|---|---|---|---|---|---|']
        for seed, d in sorted(bffseed.items()):
            both = [a + b for a, b in zip(d['rep_frac'], d['rep_rev_frac'])]
            first = next((int(e) for e, h in zip(d['epoch'], both) if h > 0.5), None)
            lines.append(f'| {seed} | {int(d["epoch"][-1])} | {d["rep_frac"][-1]:.4f} | {d["rep_rev_frac"][-1]:.4f} | {max(both):.4f} | {first} | {d["higher_entropy"][-1]:.3f} |')
    lines += ['', '## Seeded fb1d8: replicator fraction against z (mean over seeds)', '',
              '| protocol | z | peak | final |', '|---|---|---|---|']
    for (proto, z) in sorted(peak):
        lines.append(f'| {proto} | {z} | {sum(peak[(proto, z)])/len(peak[(proto, z)]):.4f} | {sum(final[(proto, z)])/len(final[(proto, z)]):.4f} |')
    with open(os.path.join(RES, 'summary.md'), 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


def main():
    bff = bff_runs()
    fb = runs('*.csv')
    bffseed = {}
    for path in sorted(glob.glob(os.path.join(RES, 'bff', 'bff_seeded_*.csv'))):
        m = re.search(r'_s(\d+)\.csv', path)
        bffseed[int(m.group(1))] = read(path)
    if bff or fb:
        fig_baseline(bff, fb)
    fig_reservoir(fb, 'plain', 'reservoir_plain.png', 'Zero reservoir (fraction z of all-zero programs), no seeding')
    fig_reservoir(fb, 'plain', 'reservoir_plain_early.png', 'Zero reservoir, no seeding: the first 256 epochs', xmax=256)
    fig_reservoir(fb, 'seeded', 'reservoir_seeded.png', 'Zero reservoir plus 1% hand-built replicators 0[}}>][.<{]<<A...')
    fig_reservoir(fb, 'tailplain', 'reservoir_tail_plain.png', 'Zero tail (32 of 64 bytes) in every program, no seeding')
    fig_reservoir(fb, 'tailseeded', 'reservoir_tail_seeded.png', 'Zero tail in every program plus 1% replicators')
    fig_fb1d16()
    peak, final = fig_rep_vs_z(fb, bffseed)
    summary(bff, fb, bffseed, peak, final)


if __name__ == '__main__':
    main()
