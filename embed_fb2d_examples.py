#!/usr/bin/env python3
"""
embed_fb2d_examples.py -- put the example grids into fb2d.html.

Authored by Claude -- v1.0, 2026-12-10.

fb2d.html is one self-contained file: it carries its examples in a
<script id="fb2d-examples" type="application/json"> block.  This script
rewrites that block from the files in programs/:

  * the menu (which examples, in which groups, with what description);
  * the text of each .fb2d file in the menu;
  * for the agents, the "anatomy": which rows are which organ of which
    copy, taken from the layout functions of the builders, so that the
    page's agent view can name what it shows.

Run it after rebuilding any example (for instance after
`python3 programs/agent-v1-narrow.py`):

    python3 embed_fb2d_examples.py           # rewrite the block in fb2d.html
    python3 embed_fb2d_examples.py --check   # exit 1 if the block is out of date

test_fb2d_html.py also checks that the block matches programs/.
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAMS = os.path.join(HERE, 'programs')
HTML = os.path.join(HERE, 'fb2d.html')
sys.path.insert(0, HERE)
sys.path.insert(0, PROGRAMS)

# ── The menu ──────────────────────────────────────────────────────
# (file, label, description, demo).  `demo` is what the "Run the demo"
# button sets: noise rate (flips per million rounds) and seed.  The seeds
# are ones on which the example is still running after six million
# rounds at that rate (test_fb2d_html.py checks the first 300,000).

MENU = [
    ('The agent', [
        ('agent-v1-narrow-w46.fb2d', 'Wikivore, narrow (38 × 46) ★',
         'Two copies of one program, A above B. Each copy scans the other, '
         'cell by cell, and repairs flipped bits. Repairs cost zeros, and '
         'each copy earns zeros by eating: it turns runs of identical cells '
         'on its bottom row into zeros. Turn on Noise and press Play. '
         'With noise seed 8 it is still running after six million rounds; '
         'with seed 42 it breaks near round 204,000.',
         {'rate': 300, 'seed': 8}),
        ('agent-v1-w89.fb2d', 'Wikivore, wide (26 × 89)',
         'The same agent laid out in wide rows. It eats less often (every '
         '300 clean cells, not 100) and lasts somewhat longer under noise.',
         {'rate': 300, 'seed': 7}),
    ]),
    ('Parts of the agent', [
        ('immunity-gadgets-v8-correction-mask-w88.fb2d', 'Repair only (no eating)',
         'The two repair programs without metabolism. They cannot earn '
         'zeros, so the Waste cheat is on: the simulator takes their '
         'garbage away and hands them fresh zeros.',
         {'rate': 300, 'seed': 2}),
        ('metabolism-v1-demo.fb2d', 'Eating only',
         'The compression loop on its own. EX walks east along the bottom '
         'row; cells equal to the reference cell become zeros.', None),
    ]),
    ('Tutorial (docs/tutorial-fb2d.md)', [
        ('tutorial-1-walk.fb2d', '1 · A walk',
         'One instruction pointer walking around the torus. Step forward, '
         'then step back.', None),
        ('tutorial-2-racetrack.fb2d', '2 · Mirrors',
         'Four mirrors make a loop. In step 7 of the tutorial you damage '
         'this one and see that nothing crashes.', None),
        ('tutorial-3-heads.fb2d', '3 · Heads and data',
         'The heads H0 and H1 point at cells; instructions change the '
         'cells under them.', None),
        ('tutorial-4-decision.fb2d', '4 · A decision',
         'A conditional mirror: the path depends on the cell under CL.', None),
        ('tutorial-5-loop.fb2d', '5 · A loop that ends',
         'Adds x into y by counting x down, leaving a breadcrumb so the '
         'loop can be undone.', None),
        ('tutorial-6-forget.fb2d', '6 · Forgetting has a price',
         'To clear a cell you must swap it with a zero you already own.', None),
    ]),
    ('Turing completeness (docs/turing-completeness.md)', [
        ('tc-rcm-double.fb2d', 'Counter machine: double',
         'A reversible two-counter machine compiled to mirrors and head '
         'moves. The counters are the distances of two heads from a wall.', None),
        ('tc-rcm-halve.fb2d', 'Counter machine: halve',
         'The inverse machine: halves a counter, with a remainder branch.', None),
    ]),
    ('Small programs', [
        ('fibonacci.fb2d', 'Fibonacci',
         'Compiled from programs/fibonacci.ifb. There is no halt on a torus: '
         'after the answer the pointer keeps going.', None),
        ('factorial.fb2d', 'Factorial',
         'Compiled from programs/factorial.ifb (5! = 120 appears in row 0).', None),
    ]),
]

DEFAULT = 'agent-v1-narrow-w46.fb2d'


# ── Anatomy of the agents, from the builders' layout functions ────

def _load(name):
    spec = importlib.util.spec_from_file_location(
        name.replace('-', '_'), os.path.join(PROGRAMS, name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(mod)
    return mod


def _copy(L, p, name, ip, eats):
    """One copy of the agent: its rows by organ and by role (kind, text)."""
    g = lambda k: L[p + k]
    top, bot = g('blank_top'), g('blank_bot')
    c0, c1 = g('code')
    rows = {}
    if p + 'copyover_exit' in L:                       # narrow layout
        rows[g('copyover_exit')] = ('copyover', 'two-bit repair (way out)')
        rows[g('copyover_top')] = ('copyover', 'two-bit repair (copy from its own cell)')
        rows[g('copyover_bottom')] = ('copyover', 'two-bit repair (copy from its own cell)')
        bypass = g('bypass')
    else:
        rows[g('copyover')] = ('copyover', 'two-bit repair (copy from its own cell)')
        bypass = g('clean_bypass')
    rows[bypass] = ('bypass', 'shortcut for clean cells' + (' and hunger clock' if eats else ''))
    rows[g('return')] = ('return', 'rewind of the scan' + (' and hunger detour' if eats else ''))
    rows[g('handler')] = ('handler', 'end-of-row and end-of-sweep handlers')
    for r in range(c0, c1 + 1):
        rows[r] = ('code', 'repair program (probe, syndrome, correction)')
    organs = [{'id': 'immune', 'label': 'immune system', 'r1': top + 1, 'r2': c1}]
    copy = {'name': name, 'ip': ip, 'top': top, 'bottom': bot}
    if eats:
        rows[g('metab_return')] = ('metab', 'metabolism (loop returns)')
        rows[g('metab_main')] = ('metab', 'metabolism (compare, eat, advance)')
        rows[g('metab_corridor')] = ('metab', 'metabolism (reset the hunger clock, go back)')
        organs.append({'id': 'metab', 'label': 'metabolism',
                       'r1': g('metab_return'), 'r2': g('metab_corridor')})
        copy['meal'] = [g('metab_main'), 4]            # passed once per meal
        copy['hunger'] = [g('stomach'), 5]             # countdown cell (DSL_S2)
        copy['period'] = [g('stomach'), 4]             # period cell (DSL_S1)
    organs.append({'id': 'stomach', 'label': 'stomach', 'r1': g('stomach'), 'r2': g('stomach')})
    organs.append({'id': 'fuel', 'label': 'food · zeros · waste',
                   'r1': g('waste'), 'r2': g('waste')})
    copy['organs'] = organs
    copy['rows'] = {str(r): list(t) for r, t in sorted(rows.items())}   # row -> [kind, text]
    copy['stomach_row'] = g('stomach')
    copy['fuel_row'] = g('waste')
    return copy


def build_anatomy():
    narrow = _load('agent-v1-narrow')
    a1, v8 = narrow.a1, narrow.v8
    out = {}
    L = narrow.compute_narrow_layout(46)
    out['agent-v1-narrow-w46.fb2d'] = {'copies': [
        _copy(L, 'ga_', 'A', 0, True), _copy(L, 'gb_', 'B', 1, True)]}
    L = a1.compute_agent_layout(89)
    out['agent-v1-w89.fb2d'] = {'copies': [
        _copy(L, 'ga_', 'A', 0, True), _copy(L, 'gb_', 'B', 1, True)]}
    L = v8.compute_probe_layout(88)
    out['immunity-gadgets-v8-correction-mask-w88.fb2d'] = {'copies': [
        _copy(L, 'ga_', 'A', 0, False), _copy(L, 'gb_', 'B', 1, False)]}
    return out


def check_anatomy(anatomy):
    """The layouts must describe the files as they are on disk."""
    from fb2d import FB2DSimulator
    for name, a in anatomy.items():
        sim = FB2DSimulator()
        sim.load_state(os.path.join(PROGRAMS, name))
        W = sim.cols
        for c in a['copies']:
            ip = sim.ips[c['ip']]
            for r in (c['top'], c['bottom']):
                assert all(sim.grid[r * W + x] == 0xFFFF for x in range(W)), \
                    f'{name}: row {r} is not a boundary row'
            assert ip['h0'] // W == c['stomach_row'], f'{name}: H0 is not on the stomach row'
            assert ip['ex'] // W == c['fuel_row'], f'{name}: EX is not on the food row'
            assert c['top'] < ip['ip_row'] < c['bottom'], f'{name}: IP is outside its copy'


# ── The block ─────────────────────────────────────────────────────

def build_block():
    anatomy = build_anatomy()
    check_anatomy(anatomy)
    files, menu = {}, []
    for group, entries in MENU:
        items = []
        for fname, label, desc, demo in entries:
            with open(os.path.join(PROGRAMS, fname)) as f:
                files[fname] = f.read()
            item = {'file': fname, 'label': label, 'desc': desc}
            if demo:
                item['demo'] = demo
            items.append(item)
        menu.append({'group': group, 'items': items})
    annotations = {}
    for fname in files:
        p = os.path.join(PROGRAMS, fname + '.annotations.json')
        if os.path.isfile(p):
            with open(p) as f:
                annotations[fname] = json.load(f)
    data = {'default': DEFAULT, 'menu': menu, 'files': files,
            'anatomy': anatomy, 'annotations': annotations}
    text = json.dumps(data, ensure_ascii=True, separators=(',', ':'))
    return text.replace('<', '\\u003c')        # never close the script tag early


PATTERN = re.compile(
    r'(<script id="fb2d-examples" type="application/json">\n)(.*?)(\n</script>)', re.S)


def main():
    check = '--check' in sys.argv
    with open(HTML) as f:
        html = f.read()
    m = PATTERN.search(html)
    if not m:
        sys.exit('fb2d.html has no <script id="fb2d-examples"> block')
    block = build_block()
    if m.group(2) == block:
        print('fb2d.html: examples are up to date')
        return
    if check:
        print('fb2d.html: examples are OUT OF DATE (run python3 embed_fb2d_examples.py)')
        sys.exit(1)
    html = html[:m.start(2)] + block + html[m.end(2):]
    with open(HTML, 'w') as f:
        f.write(html)
    n = sum(len(v) for v in json.loads(block)['files'].values())
    print(f'fb2d.html: embedded {len(json.loads(block)["files"])} examples ({n // 1024} KB of grids)')


if __name__ == '__main__':
    main()
