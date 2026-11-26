#!/usr/bin/env python3
"""
fb1d agent, M4b: food runs of any length (k >= 4) on the M4c pair.
Authored or modified by Claude
Version: 2026-11-25 v0.1

The M4c agent (programs/fb1d-agent-m4c.py: two gadgets correcting each
other, facing away from each other on a tape that grows with seeded food
at both ends) with M4's metabolism replaced by the per-consumption check
of docs/fb1d-m4-metabolism-design.md, "Next: runs of any length".  The
fixed K=15 runs, the d=15 lookahead, M4's pass-end eat, its unflag and
its dump moult are gone.  Instead, every move of b onto a fresh cell is
preceded by a check block that eats the next run iff that fresh cell is
food:

    CHK  (a on g = 0, b on L != 0, r = 0; 27 ops)
      }  %+&  {         g = 1 iff tape[L+1] != 0 (the next fresh cell is food)
      ? > %}& , %}.& . %{& , } < !
                        eat iff g: a to r; walk b to F, the first food cell;
                        r = v; compress F+1..M-1 to zeros (stops on M, the
                        next run's first cell, w ^ v != 0); restore M; walk
                        back to F; r = 0; b to F+1 (a zero); a to g
      (-)  P            g -= 1 iff b is on a zero (true iff we ate), then
                        tape[b] += 1: F+1 becomes 1, the new L (else L += 1)

    CHK2: the same with `}} %+& {{` (29 ops), for a consumption of two cells.

M2's dirty block `[ <IVj+ }.,} > ]` becomes `[ <IVj+ > CHK2 < }.,} > ]`
(three copies: rest, scan, rewind) and the pass end is `> CHK < }P`.
An eat leaves F = v and F+1 = 1 in the trail and k - 2 zeros ahead of b,
so a run must have k >= 4 for the two cells a correction consumes
(k >= 3 would do for the moult alone); 1-cell runs are fatal.  There is
no limit on corrections per pass other than the food on the tape.  See
the design note for the stranding theorem behind this.

Food: runs of identical cells of random length in [KMIN, KMAX] = [4, 12],
values from FOOD (189, 250, 380, 639) with neighbouring runs different,
no separators; a deterministic function of the distance from L0 (a tiny
LCG, the same in fb1d.html), so growth is reversible as in M4c.  The
same sequence on both sides.

Layout, b direction flag, growing tape: as M4c (imported from it):

    food <- zeros garbage L0 | sA gA rA | ~A~ ~B~ | sB gB rB | L0 garbage zeros -> food

Harness invariants: L = 1 at every pass start, r = 0, stomach zero; an
eat is counted when the IP passes the eat block's first op (the `>`
after `?`), a correction when it passes the dirty block's first op (the
`<` after `[`); see mark_ops().

Run:  python3 programs/fb1d-agent-m4b.py          (tests, ~4 min)
      python3 programs/fb1d-agent-m4b.py --quick  (4 bits per cell)
REPL: python3 fb1d.py, then `load m4b`.  Browser: fb1d.html, "anylength".
MTTF: python3 programs/fb1d-mttf.py --agent m4b
"""

import os
import sys
import random
import importlib.util
from bisect import bisect_right

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))

from fb1d import Machine, IP, assemble, BOUNDARY, hamming_encode  # noqa: E402


def _load(filename, modname):
    spec = importlib.util.spec_from_file_location(
        modname, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m4c = _load('fb1d-agent-m4c.py', 'fb1d_agent_m4c')
Gadget, Layout, fuel_index, b_pos = m4c.Gadget, m4c.Layout, m4c.fuel_index, m4c.b_pos
FOOD = m4c.FOOD

KMIN, KMAX = 4, 12       # run lengths; the gadget needs k >= 4
ZEROS = 30               # zeros ahead of L0 to start (M4c: 2K)
FUEL = ZEROS + 60        # cells per side to start (M4c: zeros + 4K)
GROW_MARGIN = 45         # grow a side when fewer than this many cells lie ahead of b (M4c: 3K)
GROW_BY = 60             # cells added per growth (M4c: 4K)
CLEAN_PASS = 8738        # rounds per pass without an eat or a correction (code 228 cells)
REST_L = {1}             # L at every pass start: the eat's new L is a P'd zero too


# ─── Program ─────────────────────────────────────────────────────────

def chk_segments(n, label):
    """The check block before a consumption of n fresh cells (n = 1: CHK,
    27 ops; n = 2: CHK2, 29 ops).  a on g (= 0), b on L; same at the end."""
    return [
        (f'{label}: b to L+{n}', '}' * n),
        (f'{label}: g = 1 iff food', '%+&'),
        (f'{label}: b to L', '{' * n),
        (f'{label} eat ?', '?'),
        (f'{label} eat: a to r', '>'),
        (f'{label} eat: walk b to F', '%}&'),
        (f'{label} eat: r = v', ','),
        (f'{label} eat: compress run', '%}.&'),
        (f'{label} eat: restore M', '.'),
        (f'{label} eat: back to F', '%{&'),
        (f'{label} eat: r = 0', ','),
        (f'{label} eat: b to F+1', '}'),
        (f'{label} eat: a to g', '<'),
        (f'{label} eat !', '!'),
        (f'{label}: unflag iff b on a zero', '(-)'),
        (f'{label}: P: new L = 1 / L += 1', 'P'),
    ]


WORK = ([('  P: L += 1', 'P'),
         ('  probe s ^= I', 'I'),
         ('  g = 1 iff clean', '[>+<]'),
         ('  a to g', '>'),
         ('  dirty [', '['),
         ('    unprobe, mask, repair, bump', '<IVj+'),
         ('    a to g', '>')]
        + [('    ' + l, t) for l, t in chk_segments(2, 'chk2')]
        + [('    a to s', '<'),
           ('    dump mask, b to fresh', '}.,}'),
           ('    a to g', '>'),
           ('  dirty ]', ']'),
           ('  merge (+)', '(+)'),
           ('  clear flag', '-'),
           ('  a to s', '<'),
           ('  P: L += 1 / new L = 1', 'P')])


def sweep(direction, label):
    return ([(f'{label}: test ~', 'm+'), (f'{label} [', '['),
             (f'{label}: untest, step ix', '-m' + direction)]
            + [(label + l, t) for l, t in WORK]
            + [(f'{label}: test ~', 'm+'), (f'{label} ]', ']'),
               (f'{label}: untest', '-m')])


def pass_end_segments():
    return ([('pass end: a to g', '>')]
            + chk_segments(1, 'chk')
            + [('pass end: a to s', '<'),
               ('moult: b on, L = 1', '}P')])


def gadget_segments():
    return ([('outer [', '['), ('outer -', '-')]
            + [('rest' + l, t) for l, t in WORK]
            + sweep('A', 'scan') + sweep('B', 'rewind')
            + pass_end_segments()
            + [('outer +', '+'), ('outer ]', ']')])


def gadget_text():
    return ''.join(t for _, t in gadget_segments())


# ─── Food ────────────────────────────────────────────────────────────

class Food:
    """The food sequence beyond the zeros, as a function of the cell offset:
    runs of identical cells whose lengths come from a 32-bit LCG seeded
    with `seed` (uniform in [kmin, kmax]) and whose values step through
    FOOD by 1, 2 or 3 (so neighbouring runs always differ).  `lengths`
    overrides the lengths (cycled) for the tests.  Extended lazily, so the
    cell at any offset is fixed once and for all and growth is reversible."""

    def __init__(self, seed=1, kmin=KMIN, kmax=KMAX, lengths=None):
        self.seed, self.kmin, self.kmax, self.lengths = seed, kmin, kmax, lengths
        self.x = seed & 0xffffffff
        self.starts = [0]        # offset of each run's first cell, plus the next run's
        self.values = []         # index into FOOD per run

    def _extend(self):
        self.x = (self.x * 1103515245 + 12345) & 0xffffffff
        n = len(self.values)
        if self.lengths is not None:
            k = self.lengths[n % len(self.lengths)]
        else:
            k = self.kmin + (self.x >> 16) % (self.kmax - self.kmin + 1)
        step = 1 + (self.x >> 8) % 3
        self.values.append((self.values[-1] + step) % len(FOOD) if self.values else 0)
        self.starts.append(self.starts[-1] + k)

    def run_at(self, off):
        """Index of the run holding food offset off >= 0."""
        while self.starts[-1] <= off:
            self._extend()
        return bisect_right(self.starts, off) - 1

    def run_length(self, idx):
        while len(self.values) <= idx:
            self._extend()
        return self.starts[idx + 1] - self.starts[idx]

    def run_value(self, idx):
        while len(self.values) <= idx:
            self._extend()
        return FOOD[self.values[idx]]

    def cell(self, d, zeros):
        """The fuel cell at distance d >= 1 from L0: zero up to `zeros`, then food."""
        if d <= zeros:
            return 0
        return hamming_encode(self.run_value(self.run_at(d - zeros - 1)))

    def whole_runs(self, cells, zeros):
        """Number of whole runs in the first `cells` fuel cells of a side."""
        n = 0
        while zeros + self.starts[n + 1] <= cells:
            n += 1
            self.run_length(n)                       # make sure starts[n + 1] exists
        return n


# ─── Layout and build ────────────────────────────────────────────────

def build(fuel=None, zeros=None, barriers=True, food=True, seed=1, lengths=None,
          kmin=KMIN, kmax=KMAX):
    """Return (Machine, Layout): the M4c layout with the M4b program.  Each
    side holds `zeros` zeros (default 30) and then food up to `fuel` cells
    (default zeros + 60; growth adds more).  `lengths` fixes the run
    lengths (cycled); food=False leaves zeros."""
    code = assemble(gadget_text())
    if zeros is None:
        zeros = ZEROS
    if fuel is None:
        fuel = zeros + (FUEL - ZEROS)
    lay = Layout(len(code), fuel, None, None, zeros)
    lay.food = Food(seed, kmin, kmax, lengths)
    m = Machine(lay.size, barriers=barriers)
    for g in lay.gadgets:
        m.tape[g.lead] = BOUNDARY
        m.tape[g.code:g.code + len(code)] = code
        m.tape[g.trail] = BOUNDARY
    m.tape[lay.seam] = BOUNDARY
    for i in range(2):
        for dd in range(1, fuel + 1):
            m.tape[fuel_index(m, lay, i, dd)] = lay.food.cell(dd, zeros) if food else 0
    m.invalidate()
    for g in lay.gadgets:
        m.poke(g.L0, 1)
    A, B = lay.gadgets
    m.segments = ([('A food, zeros, L0 (leftward from L0)', '0' * (fuel + 1)),
                   ('A stomach s g r', '000'), ('~', '~')]
                  + [(f'A {l}', t) for l, t in gadget_segments()]
                  + [('~', '~'), ('~', '~')]
                  + [(f'B {l}', t) for l, t in gadget_segments()]
                  + [('~', '~'), ('B stomach s g r', '000'),
                     ('B L0, zeros, food', '0' * (fuel + 1)), ('~ (the seam)', '~')])
    m.code_end = B.trail + 1
    m.ips = [IP(a=A.s, b=A.L0, ix=B.lead, p=A.p_start, b_dir=-1),
             IP(a=B.s, b=B.L0, ix=A.lead, p=B.p_start, b_dir=1)]
    m.loop_stop = A.p_start
    return m, lay


def set_noise(m, lay, rate, seed=42):
    """Noise over both code blocks (boundaries included)."""
    m.set_noise(rate, seed=seed, blocks=lay.blocks())


def mark_ops(lay):
    """Per gadget, {address: 'eat' | 'correction'}: the first op of each eat
    block (the `>` after a `?`) and of each dirty block (the `<` after the
    dirty `[`).  The IP passes such an address exactly once per eat /
    correction, so counting fetches there counts them."""
    text = gadget_text()
    marks = []
    for g in lay.gadgets:
        d = {}
        for i, ch in enumerate(text):
            if ch == '?':
                d[g.code + i + 1] = 'eat'
            elif ch == '[' and text[i + 1:i + 6] == '<IVj+':
                d[g.code + i + 1] = 'correction'
        marks.append(d)
    return marks


# ─── Growing tape (as M4c, with the M4b food sequence) ───────────────

def grow(m, lay, i, margin=GROW_MARGIN, by=GROW_BY):
    """If fewer than `margin` cells lie between gadget i's b and the end of
    its side, add `by` fresh cells there (continuing the food sequence) and
    log it.  Call between rounds, at the IP's pass start.  Returns the
    number of cells added."""
    d = b_pos(m, lay, i)
    if d is None or lay.extent[i] - d >= margin:
        return 0
    g = lay.gadgets[i]
    cells = [lay.food.cell(dd, lay.zeros)
             for dd in range(lay.extent[i] + 1, lay.extent[i] + by + 1)]
    if g.dir > 0:
        m.insert(lay.seam, cells)        # below the wall, which moves up
        lay.seam += by
    else:
        cells.reverse()                  # A's nearest new cell goes highest
        m.insert(lay.seam + 1, cells)    # above the wall, before A's older far cells
    lay.extent[i] += by
    lay.growth.append((m.rounds, i, by))
    return by


def ungrow(m, lay):
    """Undo every growth logged at the current round (call before
    step_back_all).  Returns how many were undone."""
    n = 0
    while lay.growth and lay.growth[-1][0] == m.rounds:
        _, i, by = lay.growth.pop()
        if lay.gadgets[i].dir > 0:
            lay.seam -= by
            m.remove(lay.seam, by)
        else:
            m.remove(lay.seam + 1, by)
        lay.extent[i] -= by
        n += 1
    return n


def step_back(m, lay):
    """One round back, shrinking the tape first if it grew at this round."""
    ungrow(m, lay)
    m.step_back_all()


# ─── Observation ─────────────────────────────────────────────────────

def stomach_state(m, lay, i):
    """(b, payload at b, s, g, ix, r) for gadget i if a is on s, else None."""
    ip, g = m.ips[i], lay.gadgets[i]
    if ip.a != g.s:
        return None
    return ip.b, m.peek(ip.b), m.peek(g.s), m.peek(g.g), ip.ix, m.peek(g.r)


def at_rest(fs, lay, i):
    """Healthy state at a pass start: L = 1 under b, stomach zero, ix on the
    partner's leading boundary."""
    return (fs is not None and fs[1] in REST_L and fs[2] == 0 and fs[3] == 0
            and fs[5] == 0 and fs[4] == lay.partner(i).lead)


def fuel_cells(m, lay, i, lo, hi):
    """Raw cells of gadget i's side at distances lo..hi (inclusive)."""
    return [m.tape[fuel_index(m, lay, i, dd)] for dd in range(lo, hi + 1)]


def zeros_ahead(m, lay, i):
    d = b_pos(m, lay, i)
    n = 0
    while d + n + 1 <= lay.extent[i] and m.tape[fuel_index(m, lay, i, d + n + 1)] == 0:
        n += 1
    return n


def block_ref(m, lay, i):
    lo, hi = lay.gadgets[i].block()
    return m.tape[lo:hi + 1]


def blocks_ok(m, lay, refs):
    return all(block_ref(m, lay, i) == refs[i] for i in range(2))


def run_passes(m, lay, n=1, limit=10**7, grow_tape=True):
    """Run until each IP has started a new pass n times.  Returns
    (rounds, states, counts) with states[i] the stomach state of gadget i
    at each of its pass starts and counts[i] = {'eat': e, 'correction': c}
    the eats and corrections gadget i performed meanwhile (counted at the
    blocks' first ops).  grow_tape=True extends the tape at each pass
    start when needed (before recording the state)."""
    starts = [g.p_start for g in lay.gadgets]
    marks = mark_ops(lay)
    counts, states, r = [0, 0], [[], []], 0
    done = [{'eat': 0, 'correction': 0} for _ in range(2)]
    while r < limit and min(counts) < n:
        m.step_all()
        r += 1
        for i, ip in enumerate(m.ips):
            k = marks[i].get(ip.p)
            if k:
                done[i][k] += 1
            if ip.p == starts[i] and counts[i] < n:
                counts[i] += 1
                if grow_tape:
                    grow(m, lay, i)
                states[i].append(stomach_state(m, lay, i))
    assert min(counts) >= n, "a pass did not complete"
    return r, states, done


def rewind(m, lay, rounds):
    for _ in range(rounds):
        step_back(m, lay)


# ─── Tests ───────────────────────────────────────────────────────────

def _check(ok, msg):
    print(f"  [{'ok' if ok else 'FAIL'}] {msg}")
    return ok


def test_layout():
    """Same code and fuel sequence on both sides, mirror images; the food
    is runs of 4..12 identical cells, neighbours different, no separators;
    the marked ops are where they should be."""
    m, lay = build()
    A, B = lay.gadgets
    ok = m.ips[0].b_dir == -1 and m.ips[1].b_dir == 1
    ok &= m.tape[A.code:A.trail] == m.tape[B.code:B.trail]
    ok &= fuel_cells(m, lay, 0, 0, lay.fuel) == fuel_cells(m, lay, 1, 0, lay.fuel)
    ok &= m.tape[0:A.L0 + 1] == m.tape[B.L0:lay.seam][::-1] and m.tape[lay.seam] == BOUNDARY
    side = fuel_cells(m, lay, 1, 1, lay.fuel)
    ok &= all(x == 0 for x in side[:lay.zeros]) and all(x != 0 for x in side[lay.zeros:])
    runs = []
    for x in side[lay.zeros:]:
        if runs and runs[-1][0] == x:
            runs[-1][1] += 1
        else:
            runs.append([x, 1])
    lens = [k for _, k in runs[:-1]]          # the last run may be cut by the region end
    ok &= all(KMIN <= k <= KMAX for k in lens) and len(set(lens)) > 1
    ok &= all(runs[j][0] != runs[j + 1][0] for j in range(len(runs) - 1))
    ok &= [lay.food.run_length(j) for j in range(len(lens))] == lens
    marks = mark_ops(lay)
    ok &= all(sorted(d.values()) == ['correction'] * 3 + ['eat'] * 4 for d in marks)
    ok &= m.segment_at(A.p_start)[0].startswith('A rest') and m.segment_at(B.p_start)[0].startswith('B rest')
    return _check(ok, f"layout: {lay.size} cells, {lay.code_len} code cells per gadget, A's "
                      f"side leftward from L0 = {A.L0}, B's rightward from {B.L0}, mirror "
                      f"images; {lay.zeros} zeros then runs of {min(lens)}..{max(lens)} cells "
                      f"({lens}), neighbours differ; 3 correction and 4 eat blocks per gadget")


def test_clean(passes=60):
    """Clean lockstep passes: one cell per pass, an eat whenever the moult's
    cell would be food (b then advances 3: F, F+1, moult), L = 1 always.
    Each check is named so a failure says which one."""
    m, lay = build()
    refs = [block_ref(m, lay, i) for i in range(2)]
    s0 = m.state()
    fails = set()

    def need(name, cond):
        if not cond:
            fails.add(name)

    rounds, eats, min_z = [], [0, 0], 10**9
    last = [0, 0]
    for k in range(passes):
        r, states, done = run_passes(m, lay, grow_tape=False)   # 60 cells fit the 90-cell sides
        rounds.append(r)
        need('blocks untouched', blocks_ok(m, lay, refs))
        for i in range(2):
            fs = states[i][0]
            need('at rest', at_rest(fs, lay, i))
            d = b_pos(m, lay, i)
            e = done[i]['eat']
            need('no correction', done[i]['correction'] == 0)
            need('at most one eat per pass', e <= 1)
            need('b advances 1, or 3 on an eat', d - last[i] == (3 if e else 1))
            if e:
                # the trail ends [v, 1, 1]: F = the run's value, F+1 and the moult cell
                v = lay.food.run_value(eats[i])
                need('trail ends [v, 1, 1]',
                     fuel_cells(m, lay, i, d - 2, d) == [hamming_encode(v)] + [hamming_encode(1)] * 2)
            eats[i] += e
            last[i] = d
            min_z = min(min_z, zeros_ahead(m, lay, i))
    total = sum(rounds)
    need('same eats on both sides, at least one', eats[0] == eats[1] > 0)
    need('clean pass length', min(rounds) == CLEAN_PASS)
    need('one long pass per eat', rounds.count(CLEAN_PASS) == passes - eats[0]
         and all(r > CLEAN_PASS for r in rounds if r != CLEAN_PASS))
    rewind(m, lay, total)
    need('exact reversal', m.state() == s0)
    return _check(not fails, f"clean: {passes} passes, {CLEAN_PASS} rounds without an eat, up to "
                             f"{max(rounds)} with; {eats[0]} eats per gadget (the first after the "
                             f"{lay.zeros} zeros), b 1 further out per pass and 3 on an eat, never "
                             f"fewer than {min_z} zeros ahead, L = 1 always, stomachs zero, blocks "
                             f"untouched, {total}-round reversal exact"
                             + (f"; FAILED: {sorted(fails)}" if fails else ''))


def test_eat():
    """Start with no zeros: the first pass end eats the first run on both
    sides, leaving F = v, F+1 = 1, the moult cell = 1 under b, and k-3 zeros."""
    m, lay = build(zeros=0)
    k1, v = lay.food.run_length(0), lay.food.run_value(0)
    before = [fuel_cells(m, lay, i, 1, k1 + 3) for i in range(2)]
    s0 = m.state()
    r, states, done = run_passes(m, lay)
    ok = True
    for i in range(2):
        fs = states[i][0]
        after = fuel_cells(m, lay, i, 1, k1 + 3)
        ok &= (fs is not None and at_rest(fs, lay, i) and b_pos(m, lay, i) == 3
               and done[i] == {'eat': 1, 'correction': 0}
               and after[0] == hamming_encode(v) and after[1] == after[2] == hamming_encode(1)
               and all(x == 0 for x in after[3:k1]) and after[k1:] == before[i][k1:])
        ok &= zeros_ahead(m, lay, i) == k1 - 3
    rewind(m, lay, r)
    ok &= m.state() == s0
    return _check(ok, f"eat: with 0 zeros ahead the first pass eats the first run ({k1} cells "
                      f"of {v}) on both sides: trail [{v}, 1, 1], {k1 - 3} zeros ahead, the next "
                      f"run intact, {r} rounds, reversed exactly")


def test_run_lengths():
    """With all runs exactly 4 long the agent eats on every other consumption
    and survives corrections; with runs of 3 or 2 a correction's eat leaves
    too few zeros and the gadget breaks, as the design predicts."""
    ok, msgs = True, []
    for k in (4, 3, 2):
        m, lay = build(zeros=0, lengths=[k])
        ref = block_ref(m, lay, 1)
        m.flip(lay.gadgets[1].code + 10, 5)        # A corrects B's cell: CHK2 eats a run
        r, states, done = run_passes(m, lay, n=3)
        good = (block_ref(m, lay, 1) == ref and all(at_rest(s, lay, 0) for s in states[0])
                and done[0]['correction'] == 1 and done[0]['eat'] >= 2)
        msgs.append(f"k={k}: {'survived' if good else 'broke'} ({done[0]['eat']} eats, "
                    f"{'at rest' if at_rest(states[0][-1], lay, 0) else 'A broken'})")
        ok &= good == (k >= 4)
    # k = 4 for many clean passes too: an eat every other pass
    m, lay = build(zeros=0, lengths=[4])
    r, states, done = run_passes(m, lay, n=40)
    ok &= all(at_rest(s, lay, i) for i in range(2) for s in states[i])
    ok &= done[0]['eat'] == done[1]['eat'] == 20
    return _check(ok, "run lengths: " + '; '.join(msgs) + f"; 40 clean passes on 4-runs: "
                      f"{done[0]['eat']} eats per gadget (one per two passes), all at rest")


def test_growth(passes=110):
    """Clean passes until both sides have grown: the new cells continue the
    food sequence, A's sit at the top of the tape, the layout bookkeeping
    agrees with the tape, and the whole run reverses exactly, growth
    included."""
    m, lay = build()
    s0 = m.state()
    N0, seam0 = m.N, lay.seam
    total, ok = 0, True
    for k in range(passes):
        r, states, _ = run_passes(m, lay)
        total += r
        for i in range(2):
            ok &= at_rest(states[i][0], lay, i)
    grown = [sum(by for _, i, by in lay.growth if i == s) for s in range(2)]
    ok &= all(g > 0 for g in grown) and m.N == N0 + sum(grown)
    ok &= lay.seam == seam0 + grown[1] and lay.extent == [lay.fuel + grown[0], lay.fuel + grown[1]]
    ok &= m.ips[0].b > lay.seam                     # A's b is now in the wrapped part
    for i in range(2):
        d = b_pos(m, lay, i)
        ok &= d is not None and lay.extent[i] - d >= GROW_MARGIN
        ahead = fuel_cells(m, lay, i, d + 1, lay.extent[i])
        want = [lay.food.cell(dd, lay.zeros) for dd in range(d + 1, lay.extent[i] + 1)]
        ok &= all(x == 0 or x == w for x, w in zip(ahead, want))   # eaten or as seeded
        ok &= ahead[-1] == want[-1] != 0 and len(ahead) == len(want)
        trail = fuel_cells(m, lay, i, 0, d)
        ok &= all(x != 0 for x in trail[:1] + trail[-1:])          # L0 and L; abandoned zeros may sit between
    ok &= m.tape[lay.seam] == BOUNDARY and m.tape[lay.seam + 1] == lay.food.cell(lay.extent[0], lay.zeros)
    ok &= m.tape[lay.seam - 1] == lay.food.cell(lay.extent[1], lay.zeros)
    rewind(m, lay, total)
    ok &= m.state() == s0 and m.N == N0 and lay.seam == seam0 and not lay.growth
    ok &= lay.extent == [lay.fuel, lay.fuel]
    return _check(ok, f"growth: {passes} clean passes; the tape grew by {grown[0]} cells on A's "
                      f"side and {grown[1]} on B's, new cells continue the food sequence, A's b "
                      f"wrapped past address 0 to the top of the tape; {total}-round reversal "
                      f"exact (growth undone), tape back to {N0} cells")


def test_single_flips(quick=False):
    """Every cell of both blocks x every bit, one error at a time at a
    pass start; the partner repairs it within one pass at 2 fuel cells."""
    m0, lay = build()
    refs = [block_ref(m0, lay, i) for i in range(2)]
    bits = range(16) if not quick else (0, 3, 8, 15)
    n = bad = rev_checked = 0
    cost = set()
    for i, g in enumerate(lay.gadgets):
        lo, hi = g.block()
        for addr in range(lo, hi + 1):
            for bit in bits:
                m, lay = build()
                m.flip(addr, bit)
                s0 = m.state()
                r, states, done = run_passes(m, lay)
                good = blocks_ok(m, lay, refs)
                good &= done[1 - i]['correction'] == 1 and done[i]['correction'] == 0
                good &= done[0]['eat'] == done[1]['eat'] == 0
                fuel = []
                for k in range(2):
                    fs = states[k][0]
                    good &= at_rest(fs, lay, k)
                    if fs:
                        d = b_pos(m, lay, k)
                        fuel.append(d)
                        good &= d is not None and all(v != 0 for v in fuel_cells(m, lay, k, 0, d))
                if good:
                    cost.add((fuel[1 - i], fuel[i]))   # (corrector, victim)
                if good and rev_checked < 30 and (addr * 16 + bit) % 97 == 0:
                    rewind(m, lay, r)
                    good &= m.state() == s0
                    rev_checked += 1
                n += 1
                bad += not good
    ok = bad == 0 and cost == {(3, 1)}
    return _check(ok, f"single-bit errors: {n} (block, cell, bit) cases, {bad} "
                      f"failures; fuel per pass (corrector, victim): {sorted(cost)}; "
                      f"{rev_checked} reversed exactly")


def test_many_corrections():
    """c single-bit errors in B's block at once with no zeros ahead of A's b:
    every correction's CHK2 eats as needed, all are repaired in one pass,
    and A is at rest afterwards.  The only limit is the food on the tape."""
    rng = random.Random(3)
    ok, msgs = True, []
    for c in (20, 60):
        m, lay = build(zeros=0, fuel=800)
        ref = block_ref(m, lay, 1)
        lo, hi = lay.gadgets[1].block()
        for addr in rng.sample(range(lo + 1, hi), c):
            m.flip(addr, rng.randrange(16))
        r, states, done = run_passes(m, lay, n=2)
        d = b_pos(m, lay, 0)
        good = (block_ref(m, lay, 1) == ref and all(at_rest(s, lay, 0) for s in states[0])
                and done[0]['correction'] == c and done[0]['eat'] >= 2 * c // KMAX)
        ok &= good
        msgs.append(f"{c} errors: {done[0]['correction']} corrections, {done[0]['eat']} eats, "
                    f"b {d} cells out, {'at rest' if good else 'FAILED'}")
    return _check(ok, "many corrections in one pass with 0 zeros ahead: " + '; '.join(msgs))


def test_live_partner_cell():
    """An error on the cell the partner IP is executing, and on each wall,
    is repaired while it keeps running; both directions."""
    m0, lay = build()
    refs = [block_ref(m0, lay, i) for i in range(2)]
    ok, n = True, 0
    for victim in (0, 1):
        gv = lay.gadgets[victim]
        targets = [gv.p_start, gv.code, gv.code + gv.code_len - 1, gv.lead, gv.trail]
        for addr in targets:
            for bit in (0, 5, 15):
                m, lay = build()
                m.run(1500)
                m.flip(addr, bit)
                r, states, _ = run_passes(m, lay, n=2)
                good = blocks_ok(m, lay, refs)
                good &= all(at_rest(states[i][-1], lay, i) for i in range(2))
                ok &= good
                n += 1
    return _check(ok, f"live partner: {n} errors injected mid-pass on each IP's executing "
                      f"cell, first/last op, both walls: repaired by the other, cycles kept")


def test_noise(rate=300, passes=200, seed=11):
    """NoisePool over both blocks, growing tape: every single-bit error
    present at a pass start is repaired by the next, the stomachs stay
    clean, and both sides grow as they are eaten."""
    m, lay = build()
    refs = [block_ref(m, lay, i) for i in range(2)]
    set_noise(m, lay, rate, seed=seed)
    total = corrected = missed = double = eats = corrections = 0
    for _ in range(passes):
        before = [block_ref(m, lay, i) for i in range(2)]
        singles = [(i, k, x ^ y) for i in range(2)
                   for k, (x, y) in enumerate(zip(before[i], refs[i]))
                   if x != y and bin(x ^ y).count('1') == 1]
        double += sum(1 for i in range(2) for x, y in zip(before[i], refs[i])
                      if x != y and bin(x ^ y).count('1') > 1)
        r, states, done = run_passes(m, lay)
        total += r
        eats += sum(d['eat'] for d in done)
        corrections += sum(d['correction'] for d in done)
        after = [block_ref(m, lay, i) for i in range(2)]
        for i, k, bit in singles:
            if (after[i][k] ^ refs[i][k]) & bit:
                missed += 1
            else:
                corrected += 1
    flips = m.noise.total_injected
    good = all(at_rest(states[i][0], lay, i) for i in range(2))
    grown = [sum(by for _, i, by in lay.growth if i == s) for s in range(2)]
    ok = missed == 0 and good and corrected > 0 and eats > 0 and all(g > 0 for g in grown)
    return _check(ok, f"noise {rate}/1M, growing tape, {passes} passes ({total} rounds, "
                      f"{flips} flips): {corrected} single-bit errors corrected, "
                      f"{missed} missed, {double} multi-bit seen (M5); {corrections} corrections, "
                      f"{eats} eats, the tape grew by {grown[0]} (A) and {grown[1]} (B) cells to "
                      f"{m.N}; b at {[b_pos(m, lay, i) for i in range(2)]} from L0; both stomachs healthy")


def test_noise_reversal(rate=300, passes=40, seed=5):
    """A noisy run with eats and growth on both sides is exactly reversible."""
    m, lay = build()
    set_noise(m, lay, rate, seed=seed)
    s0 = m.state()
    N0 = m.N
    total = eats = 0
    for _ in range(passes):
        r, states, done = run_passes(m, lay)
        total += r
        eats += sum(d['eat'] for d in done)
    good = all(at_rest(states[i][0], lay, i) for i in range(2))
    grown = [sum(by for _, i, by in lay.growth if i == s) for s in range(2)]
    rewind(m, lay, total)
    ok = good and m.state() == s0 and m.N == N0 and eats > 0 and all(g > 0 for g in grown)
    return _check(ok, f"noise {rate}/1M, {passes} passes, {eats} eats, tape grown by "
                      f"{grown[0]} + {grown[1]} cells: {total}-round reversal exact, tape "
                      f"back to {N0} cells")


def test_starve():
    """Without growth the agent eats every run on its side and then dies:
    the walk to the food finds the wall."""
    m, lay = build(zeros=ZEROS, fuel=90)
    healthy_until = None
    for k in range(200):
        r, states, _ = run_passes(m, lay, grow_tape=False)
        if not all(at_rest(states[i][0], lay, i) for i in range(2)):
            healthy_until = k
            break
    # whole runs on the side; each eaten run costs its F and F+1 cells,
    # the rest of the region goes one cell per pass
    n_runs = lay.food.whole_runs(lay.fuel, lay.zeros)
    expected = lay.fuel - 2 * n_runs
    ok = healthy_until is not None and abs(healthy_until - expected) <= 3
    return _check(ok, f"starvation without growth: healthy for {healthy_until} passes "
                      f"({lay.zeros} zeros + {n_runs} whole runs in {lay.fuel} cells, "
                      f"{expected} expected), then the stomach breaks")


def run_tests(quick=False):
    ok = True
    m, lay = build()
    print(f"== fb1d agent M4b: 2 x {lay.code_len} code cells (M2's 106 + 3 x (29 + 2) + 27 + 2 - 2), "
          f"facing outward, runs of {KMIN}..{KMAX}, {lay.size} cells to start, +{GROW_BY} per growth ==")
    ok &= test_layout()
    ok &= test_clean()
    ok &= test_eat()
    ok &= test_run_lengths()
    ok &= test_growth()
    ok &= test_single_flips(quick)
    ok &= test_many_corrections()
    ok &= test_live_partner_cell()
    ok &= test_noise(300)
    ok &= test_noise(200, seed=12)
    ok &= test_noise_reversal()
    ok &= test_starve()
    print("ALL OK" if ok else "FAILURES")
    return ok


if __name__ == '__main__':
    sys.exit(0 if run_tests(quick='--quick' in sys.argv) else 1)
