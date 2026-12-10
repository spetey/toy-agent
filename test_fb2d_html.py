#!/usr/bin/env python3
"""
test_fb2d_html.py -- cross-check the JavaScript engine in fb2d.html
against the Python simulator.

Authored by Claude -- v1.1, 2026-12-10.

fb2d.html carries its own simulator (the <script id="fb2d-engine">
block), a port of fb2d.py, pools.py and the round logic of
fb2d_server.py.  This test runs that block in node and the Python
originals side by side, through the same sequence of calls, and
compares every cell, every head and the counters at each checkpoint:

  * every example grid, forward and back to the start;
  * the agents under noise (several seeds, rates and bit types), with
    free food, with waste cleanup, forward, all the way back, and
    forward again;
  * random grids (every 16-bit value is a valid cell) with several IPs
    and random heads, forward and back, which exercises every opcode
    and every NOP guard;
  * editing calls (set cells, select, copy, cut, paste, resize, IPs);
  * Python's random.Random against the JavaScript Mersenne Twister.

Two further checks have no Python counterpart:

  * the watcher (the part of the engine that counts checks, sweeps,
    repairs and meals for the page's agent view): its counts must come
    back to zero when a run is stepped back to the start and be the
    same when the run is repeated, and on the demo seeds the agents
    must repair and eat without a wrong write for 300,000 rounds;
  * the examples block embedded in fb2d.html must be what
    embed_fb2d_examples.py would write now (run it if it is not).

Needs node (any recent version) and Flask (the Python reference is
the real server, driven through Flask's test client).

    python3 test_fb2d_html.py            # ~1.5 min
    python3 test_fb2d_html.py --quick    # ~20 s
    python3 test_fb2d_html.py --engine path/to/engine.js
"""

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

HARNESS = r"""
'use strict';
const fs = require('fs');
const FB2D = require(process.argv[2]);
const scen = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const progDir = process.argv[4];
const out = [];
if (scen.kind === 'rng') {
  for (const seed of scen.seeds) {
    const r = new FB2D.PyRandom(seed), row = [];
    for (let i = 0; i < 40; i++) row.push(r.below(scen.ns[i % scen.ns.length]));
    for (let i = 0; i < 10; i++) row.push(r.random());
    out.push(row);
  }
} else if (scen.kind === 'watch') {
  // forward, back to the start, forward again: counts and events each time
  const w = new FB2D.World();
  w.files[scen.file] = fs.readFileSync(progDir + '/' + scen.file, 'utf8');
  const wt = new FB2D.Watch(w);
  wt.setAnatomy(scen.anatomy);
  w.load(scen.file);
  w.setNoise({ enabled: true, rate: scen.rate, type: 'any', seed: scen.seed });
  const snap = () => ({
    round: w.round, laps: wt.laps.slice(), sweeps: wt.sweeps.slice(),
    lapsDone: wt.laps.map((_, i) => wt.lapsDone(i)), sweepsDone: wt.laps.map((_, i) => wt.sweepsDone(i)),
    repairs: wt.repairs.slice(), badwrites: wt.badwrites.slice(), meals: wt.meals.slice(),
    flips: wt.flips, refills: wt.refills, escaped: wt.escaped.slice(), stops: wt.stops,
    events: wt.events.length, injected: w.noise.totalInjected,
    damage: scen.anatomy.copies.map(c => wt.damage(c.top + 1, c.bottom - 1)),
    log: JSON.stringify(wt.events),
  });
  w.run(scen.rounds); out.push(snap());
  w.runBack(scen.rounds); out.push(snap());
  w.run(scen.rounds); out.push(snap());
  // a repair restores the cell to its value at load: undo the last one and look
  let k = -1, cell = -1;
  for (const e of wt.events) if (e.t === 'repair') { k = e.k; cell = e.cell; }
  if (k >= 0) {
    w.runBack(w.round - k - 1);
    const after = w.sim.grid[cell] === wt.pristine[cell];
    w.runBack(1);
    out.push({ repair: true, after, before: w.sim.grid[cell] !== wt.pristine[cell] });
  } else out.push({ repair: false });
} else {
  const w = new FB2D.World();
  for (const f of fs.readdirSync(progDir))
    if (f.endsWith('.fb2d')) w.files[f] = fs.readFileSync(progDir + '/' + f, 'utf8');
  for (const op of scen.ops) {
    let st;
    try { st = w.api(op[0], op[1] === null ? undefined : op[1]); }
    catch (e) { out.push({ error: String(e.message) }); continue; }
    if (op[2]) {
      st = w.api('state');
      out.push({
        rows: st.rows, cols: st.cols, grid: Array.from(st.grid),
        ips: st.ips.map(ip => Object.assign({}, ip)),
        step_count: st.step_count, step_all_count: st.step_all_count,
        noise_total_injected: st.noise_total_injected,
        waste_pool_pointer: st.waste_pool_pointer,
        waste_cleanup_enabled: st.waste_cleanup_enabled,
        free_food_enabled: st.free_food_enabled,
        free_food_bite_size: st.free_food_bite_size,
      });
    }
  }
}
process.stdout.write(JSON.stringify(out));
"""

CHECK_KEYS = ('rows', 'cols', 'grid', 'ips', 'step_count', 'step_all_count',
              'noise_total_injected', 'waste_pool_pointer',
              'waste_cleanup_enabled', 'free_food_enabled',
              'free_food_bite_size')


def extract_engine(html_path):
    with open(html_path) as f:
        html = f.read()
    m = re.search(r'<script id="fb2d-engine">\n(.*?)\n</script>', html, re.S)
    if not m:
        sys.exit(f'no <script id="fb2d-engine"> block in {html_path}')
    return m.group(1)


class Runner:
    def __init__(self, engine_js, tmp):
        self.tmp = tmp
        self.engine = os.path.join(tmp, 'engine.js')
        with open(self.engine, 'w') as f:
            f.write(engine_js)
        self.harness = os.path.join(tmp, 'harness.js')
        with open(self.harness, 'w') as f:
            f.write(HARNESS)
        import fb2d_server
        self.srv = fb2d_server
        self.client = fb2d_server.app.test_client()
        self.failures = 0

    def js(self, scen):
        path = os.path.join(self.tmp, 'scen.json')
        with open(path, 'w') as f:
            json.dump(scen, f)
        r = subprocess.run(['node', self.harness, self.engine, path,
                            os.path.join(HERE, 'programs')],
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit('node failed:\n' + r.stderr[-3000:])
        return json.loads(r.stdout)

    def py(self, ops):
        """Run the same calls against the real server."""
        srv, out = self.srv, []
        # fresh server state for each scenario
        srv.noise_enabled = False
        srv.waste_cleanup_enabled = False
        srv.free_food_enabled = False
        srv.free_food_bite_size = 15
        srv.noise_pool.__init__(seed=42, flips_per_1M=0.0)
        srv.waste_pool.reset()
        srv._waste_cleanup_log.clear()
        srv._free_food_log.clear()
        srv._cached_noise_rows[:] = []
        for path, body, check in ops:
            name = path.split('?')[0]
            if body is None and name in ('state', 'files', 'snapshot'):
                resp = self.client.get('/api/' + path)
            else:
                resp = self.client.post('/api/' + path, json=(body or {}))
            if resp.status_code != 200:
                out.append({'error': resp.status_code})
                continue
            if check:
                st = self.client.get('/api/state').get_json()
                out.append({k: st[k] for k in CHECK_KEYS})
        return out

    def compare(self, name, ops):
        t0 = time.time()
        with open(os.devnull, 'w') as devnull:      # the server prints its config
            old = sys.stdout
            sys.stdout = devnull
            try:
                ref = self.py(ops)
            finally:
                sys.stdout = old
        got = self.js({'kind': 'ops', 'ops': ops})
        ok = True
        if len(ref) != len(got):
            ok = False
            msg = f'{len(ref)} checkpoints in Python, {len(got)} in JavaScript'
        else:
            for i, (a, b) in enumerate(zip(ref, got)):
                if 'error' in a or 'error' in b:
                    if ('error' in a) != ('error' in b):
                        ok, msg = False, f'checkpoint {i}: error on one side only: {a if "error" in a else b}'
                        break
                    continue
                bad = [k for k in CHECK_KEYS if a[k] != b[k]]
                if bad:
                    ok = False
                    msg = f'checkpoint {i} (round {a["step_all_count"]}): differs in {bad}'
                    if 'grid' in bad:
                        d = [j for j, (x, y) in enumerate(zip(a['grid'], b['grid'])) if x != y]
                        msg += f'; {len(d)} cells, first at {divmod(d[0], a["cols"])}: py={a["grid"][d[0]]} js={b["grid"][d[0]]}'
                    if 'ips' in bad:
                        msg += f'; py ips={a["ips"]} js ips={b["ips"]}'
                    break
        dt = time.time() - t0
        n = sum(1 for o in ops if o[2])
        if ok:
            print(f'  ok   {name}  ({n} checkpoints, {dt:.1f} s)')
        else:
            self.failures += 1
            print(f'  FAIL {name}: {msg}')
        return ok


def steps(total, every, back=False):
    """Step `total` rounds, checking every `every`."""
    path = 'back' if back else 'step'
    ops, done = [], 0
    while done < total:
        n = min(every, total - done)
        left = n
        while left > 0:                      # the API caps one call at 10000
            m = min(left, 10000)
            left -= m
            ops.append([f'{path}?n={m}', {}, left == 0])
        done += n
    return ops


def random_grid_ops(rng, rounds):
    from fb2d import OPCODE_PAYLOADS, hamming_encode
    rows, cols = rng.randint(1, 9), rng.randint(1, 14)
    ops = [['new', {'rows': rows, 'cols': cols}, False]]
    opcells = [hamming_encode(p) for p in OPCODE_PAYLOADS.values()]
    cells = []
    for r in range(rows):
        for c in range(cols):
            x = rng.random()
            if x < 0.45:
                v = rng.choice(opcells)                     # a clean instruction
                if rng.random() < 0.2:
                    v ^= 1 << rng.randrange(16)             # ... with one bit flipped
            elif x < 0.6:
                v = rng.choice([0, 0, 1, 0xFFFF, hamming_encode(rng.randrange(1, 20)),
                                rng.randrange(rows * cols)])
            else:
                v = rng.randrange(65536)                    # anything at all
            cells.append({'r': r, 'c': c, 'value': v})
    ops.append(['setcells', {'cells': cells}, False])
    n_ips = rng.choice([1, 1, 2, 3])
    for i in range(n_ips):
        if i > 0:
            ops.append(['addip', {}, False])
        # heads often share a cell, to reach the aliasing guards
        spots = [(rng.randrange(rows), rng.randrange(cols)) for _ in range(3)]
        for head in ('ip', 'h0', 'h1', 'cl', 'ix', 'ex'):
            r, c = rng.choice(spots)
            body = {'ip': i, 'head': head, 'row': r, 'col': c}
            if head == 'ip':
                body['ip_dir'] = rng.randrange(4)
            if head == 'ix':
                body['ix_dir'] = rng.randrange(4)
                body['ix_vdir'] = rng.randrange(4)
            ops.append(['sethead', body, False])
    ops.append(['state', None, True])
    ops += steps(rounds, max(1, rounds // 4))
    ops += steps(rounds, max(1, rounds // 4), back=True)
    return ops


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--quick', action='store_true')
    ap.add_argument('--engine', help='test this engine .js file instead of the block in fb2d.html')
    args = ap.parse_args()

    if not shutil.which('node'):
        sys.exit('node not found: this test needs node to run the JavaScript engine')
    try:
        import flask  # noqa: F401
    except ImportError:
        sys.exit('Flask not found: the Python reference is fb2d_server.py (pip install flask)')

    html = os.path.join(HERE, 'fb2d.html')
    engine_js = open(args.engine).read() if args.engine else extract_engine(html)
    q = args.quick
    tmp = tempfile.mkdtemp(prefix='fb2d-html-test-')
    try:
        R = Runner(engine_js, tmp)

        print('Mersenne Twister against random.Random')
        seeds = [0, 1, 8, 42, 12345, 2**31 - 1, 2**32 - 1, 2**32, 2**40 + 17, 9007199254740991]
        ns = [1, 2, 5, 11, 16, 43, 86, 100, 65536, 2**31]   # the engine never asks for more than 32 bits
        got = R.js({'kind': 'rng', 'seeds': seeds, 'ns': ns})
        bad = 0
        for seed, row in zip(seeds, got):
            r = random.Random(seed)
            ref = [r._randbelow(ns[i % len(ns)]) for i in range(40)] + [r.random() for _ in range(10)]
            if ref != row:
                bad += 1
                print(f'  FAIL seed {seed}')
        R.failures += bad
        if not bad:
            print(f'  ok   {len(seeds)} seeds, 50 draws each')

        print('Every example grid, forward and back')
        files = sorted(f for f in os.listdir(os.path.join(HERE, 'programs')) if f.endswith('.fb2d'))
        n = 3000 if q else 20000
        for f in files:
            ops = [['load', {'filename': f}, True]]
            # as loaded (free food / waste cleanup hints apply)
            ops += steps(n, n // 4) + steps(n, n // 2, back=True)
            R.compare(f, ops)

        print('Agents under noise')
        cases = [
            # file, rate, type, seed, rounds, extra settings
            ('agent-v1-narrow-w46.fb2d', 300, 'any', 8, 300000, []),
            ('agent-v1-narrow-w46.fb2d', 1000, 'data', 3, 120000, []),
            ('agent-v1-narrow-w46.fb2d', 2000, 'parity', 2**33 + 5, 120000, []),
            ('agent-v1-narrow-w46.fb2d', 200, 'any', 42, 150000, [['free_food', {'enabled': False}, False]]),
            ('agent-v1-narrow-w46.fb2d', 300, 'any', 11, 100000, [['free_food', {'bite_size': 7}, False]]),
            ('agent-v1-w89.fb2d', 500, 'any', 5, 200000, []),
            ('immunity-gadgets-v8-correction-mask-w88.fb2d', 300, 'any', 7, 200000, []),
            ('immunity-gadgets-v5-low-waste-w100.fb2d', 400, 'any', 1, 100000, []),
            ('immunity-gadgets-v4-loop-w99.fb2d', 30000, 'any', 2, 20000, []),     # rate above the engine's first cap
        ]
        if q:
            cases = [(f, r, t, s, min(n_, 40000), x) for f, r, t, s, n_, x in cases[:4]]
        for f, rate, typ, seed, rounds, extra in cases:
            ops = [['load', {'filename': f}, False]] + extra
            ops.append(['noise', {'enabled': True, 'rate': rate, 'type': typ, 'seed': seed}, True])
            ops += steps(rounds, rounds // 10)
            ops += steps(rounds, rounds // 5, back=True)
            ops += steps(rounds // 2, rounds // 4)          # and forward again
            R.compare(f'{f} rate={rate} type={typ} seed={seed}', ops)

        print('Settings changed during a run (forward only)')
        f = 'agent-v1-narrow-w46.fb2d'
        ops = [['load', {'filename': f}, False],
               ['noise', {'enabled': True, 'rate': 500, 'type': 'any', 'seed': 9}, False]]
        ops += steps(30000, 10000)
        ops.append(['noise', {'type': 'data'}, False])
        ops += steps(30000, 10000)
        ops.append(['noise', {'rate': 50000}, False])         # above the cap: the stream is replayed
        ops += steps(3000, 1000)
        ops.append(['noise', {'rate': 100, 'type': 'parity'}, False])
        ops += steps(30000, 10000)
        ops.append(['waste_cleanup', {'enabled': True}, False])
        ops += steps(20000, 5000)
        R.compare('type, rate and waste changed mid-run', ops)

        print('Random grids, several IPs, forward and back')
        rng = random.Random(20261210)
        for i in range(8 if q else 40):
            ops = random_grid_ops(rng, 400 if q else 2000)
            if not R.compare(f'random grid {i}', ops):
                break

        print('Editing')
        ops = [['load', {'filename': 'tutorial-5-loop.fb2d'}, True],
               ['select', {'r1': 1, 'c1': 2, 'r2': 3, 'c2': 6}, False],
               ['copy', {}, True], ['paste', {'r': 4, 'c': 9}, True],
               ['cut', {}, True], ['paste', {'r': 0, 'c': 0}, True],
               ['select', {'r1': 5, 'c1': 11, 'r2': 0, 'c2': 0}, False],
               ['delete_selection', {}, True],
               ['setcell', {'r': 2, 'c': 2, 'value': 65535}, True],
               ['resize', {'rows': 9, 'cols': 7}, True],
               ['addip', {'ip_row': 3, 'ip_col': 3, 'ip_dir': 2, 'h0': 5, 'ex': 9}, True],
               ['sethead', {'ip': 1, 'head': 'cl', 'row': 2, 'col': 2}, True],
               ['rmip', {'index': 0}, True],
               ['new', {'rows': 3, 'cols': 5}, True]]
        ops += steps(10, 5)
        R.compare('select / copy / cut / paste / resize / IPs', ops)

        print('The watcher: counts and events, forward, back and forward again')
        import embed_fb2d_examples as embed
        anatomy = embed.build_anatomy()
        demos = {f: demo for _, entries in embed.MENU for f, _, _, demo in entries if demo}
        for f in sorted(anatomy):
            rounds = 60000 if q else 300000
            scen = {'kind': 'watch', 'file': f, 'anatomy': anatomy[f], 'rounds': rounds,
                    'rate': demos[f]['rate'], 'seed': demos[f]['seed']}
            fwd, back, again, rep = R.js(scen)
            eats = any('meal' in c for c in anatomy[f]['copies'])
            problems = []
            differs = [k for k in fwd if k != 'stops' and fwd[k] != again[k]]   # `stops` only ever counts up
            if differs:
                problems.append('the repeated run differs: ' + ', '.join(differs))
            zero = {k: v for k, v in back.items() if k not in ('stops', 'escaped', 'log', 'damage')}
            if any(x for v in zero.values() for x in (v if isinstance(v, list) else [v])) \
                    or back['log'] != '[]' or any(e != -1 for e in back['escaped']) \
                    or any(d != [0, 0] for d in back['damage']):
                problems.append(f'not back to zero at round 0: {zero}')
            if fwd['flips'] != fwd['injected'] or fwd['flips'] == 0:
                problems.append(f"flips {fwd['flips']} but the noise pool injected {fwd['injected']}")
            if min(fwd['repairs']) == 0 or sum(fwd['badwrites']) or any(e != -1 for e in fwd['escaped']):
                problems.append(f"repairs {fwd['repairs']}, wrong writes {fwd['badwrites']}, escaped {fwd['escaped']}")
            if eats and min(fwd['meals']) == 0:
                problems.append(f"no meals: {fwd['meals']}")
            if not rep.get('repair') or not rep['after'] or not rep['before']:
                problems.append(f'the last repair did not restore its cell: {rep}')
            if not all(x - 1 <= d <= x for d, x in zip(fwd['lapsDone'], fwd['laps'])):
                problems.append(f"laps {fwd['laps']} vs completed {fwd['lapsDone']}")
            if problems:
                R.failures += 1
                print(f'  FAIL {f} seed {scen["seed"]}: ' + '; '.join(problems))
            else:
                print(f"  ok   {f} seed {scen['seed']}: {fwd['flips']} flips, "
                      f"{sum(fwd['repairs'])} repairs, {sum(fwd['meals'])} meals, "
                      f"{fwd['sweepsDone']} sweeps in {rounds} rounds")

        if not args.engine:
            print('Examples embedded in fb2d.html')
            src = open(html).read()
            m = re.search(r'<script id="fb2d-examples" type="application/json">\n(.*?)\n</script>', src, re.S)
            if not m:
                R.failures += 1
                print('  FAIL no <script id="fb2d-examples"> block')
            elif m.group(1) != embed.build_block():
                R.failures += 1
                print('  FAIL the block is out of date -- run python3 embed_fb2d_examples.py')
            else:
                ex = json.loads(m.group(1))
                print(f'  ok   menu, {len(ex["files"])} grids and {len(ex["anatomy"])} anatomies match programs/')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if R.failures:
        print(f'\n{R.failures} FAILED')
        sys.exit(1)
    print('\nALL FB2D.HTML ENGINE CHECKS PASSED')


if __name__ == '__main__':
    main()
