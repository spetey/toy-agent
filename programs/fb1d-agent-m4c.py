#!/usr/bin/env python3
"""
fb1d agent, M4c: the M4 agent on the opposite-facing pair, on a tape that
grows with seeded food at both ends.
Authored or modified by Claude
Version: 2026-10-16 v0.1

The two gadgets run the M4 program cell for cell (programs/fb1d-agent-m4.py:
immunity, metabolism, hunger), but face away from each other, so each one
has an open end of the tape to eat into and the free-food conveyor cheat
is not needed (docs/fb1d-port-plan.md, decision of 2026-10-16).

Tape layout:

    food <- zeros garbage L0 | sA gA rA | ~A~ ~B~ | sB gB rB | L0 garbage zeros -> food
    ^ A's fuel, leftward     ^aA        ^ixB ^ixA           ^aB        ^bB, B's fuel rightward

The stomachs keep the same cell order `s g r` in both gadgets (head a is
relative to the stomach, not to the code, so A's stomach may sit left of
A's code), both `ix` scan the partner rightward from its leading wall
exactly as in M3 (A's block is left of B's), and only `b` walks the other
way: IP A is built with b_dir = -1 (fb1d.py v0.7), so `}` moves A's b
left and `{` right.  Nothing in the code is mirrored, which is what
M5's copy-over (repairing a cell from the gadget's own copy) needs.

Growing tape.  Each side's fuel is the same sequence as in M4, a function
of the distance d from L0: `zeros` zeros, then food in runs of K cells
with payloads cycling 189, 250, 380, 639.  At each IP's pass start the
harness / workbench calls grow(): when fewer than 3K cells lie between
that gadget's b and the end of its side, 4K fresh cells (one rotation)
are added to that end.  Since heads wrap, "left of address 0" is the top
end of the tape, so both ends grow at one place, the seam: a permanent
`~` wall with B's side ending just below it and A's far cells above it
in reverse order (so the whole tape is a ring: A's far end meets B's far
end at the wall).  Growth is logged by round, so ungrow() before a step
back shrinks the tape to exactly what it was: the whole run is
reversible, unlike M4's conveyor.  The conveyor remains available for
comparison on the M4 layout (`fb1d-mttf.py --agent m4`).

Why 3K and not 2K: at a pass start b may have up to d+K-1 = 29 zeros
ahead; the pass can consume 14 of them before the hunger test and then
eat the first run beyond, so the eaten run can start up to 29 cells
past b's pass-start position and the compress loop needs the run after
it to exist (it stops on the first cell that differs).  With fewer than
44 cells ahead the last run of the side could be eaten and the loop
would run into the wall; 3K = 45 keeps one run in hand.  (Found by
test: with 2K, B ate across the seam into A's far run, which carried
the same value.)

Run:  python3 programs/fb1d-agent-m4c.py          (tests)
      python3 programs/fb1d-agent-m4c.py --quick  (4 bits per cell)
REPL: python3 fb1d.py, then `load m4c`.  Browser: fb1d.html, "outward".
MTTF: python3 programs/fb1d-mttf.py --help   (m4c is the default agent)
"""

import os
import sys
import random
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))

from fb1d import Machine, IP, assemble, BOUNDARY, hamming_encode  # noqa: E402


def _load(filename, modname):
    spec = importlib.util.spec_from_file_location(
        modname, os.path.join(HERE, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m4 = _load('fb1d-agent-m4.py', 'fb1d_agent_m4')
gadget_segments, gadget_text = m4.gadget_segments, m4.gadget_text
BITE, LOOKAHEAD, FOOD, FOOD_CELLS = m4.BITE, m4.LOOKAHEAD, m4.FOOD, m4.FOOD_CELLS
CLEAN_PASS, REST_L = m4.CLEAN_PASS, m4.REST_L

GROW_MARGIN = 3 * BITE   # grow a side when fewer than this many cells lie ahead of b
GROW_BY = 4 * BITE       # cells added per growth: one full A B C D rotation


def food_cell(d, zeros=2 * BITE, K=BITE):
    """The fuel cell at distance d >= 1 from L0, on either side: zeros, then
    runs of K food cells in rotation.  Fresh cells past the initial region
    continue the same sequence, so the tape content is a function of the
    address and growth can be undone."""
    if d <= zeros:
        return 0
    return hamming_encode(FOOD[((d - zeros - 1) // K) % len(FOOD)])


# ─── Layout ──────────────────────────────────────────────────────────

class Gadget:
    """Addresses of one gadget.  dir is the direction its b walks."""

    def __init__(self, name, dir):
        self.name, self.dir = name, dir

    def block(self):
        """Inclusive range the partner's ix scans: ~ code ~."""
        return self.lead, self.trail

    def stomach(self):
        return self.s, self.g, self.r


class Layout:
    def __init__(self, code_len, fuel, K, d, zeros):
        self.code_len, self.fuel, self.K, self.d, self.zeros = code_len, fuel, K, d, zeros
        A, B = Gadget('A', -1), Gadget('B', +1)
        A.L0 = fuel                      # A's fuel: distance d from L0 is at index L0 - d
        A.s = A.L0 + 1
        A.g, A.r = A.s + 1, A.s + 2
        A.lead = A.r + 1
        A.code = A.lead + 1
        A.trail = A.code + code_len
        B.lead = A.trail + 1
        B.code = B.lead + 1
        B.trail = B.code + code_len
        B.s = B.trail + 1
        B.g, B.r = B.s + 1, B.s + 2
        B.L0 = B.r + 1                   # B's fuel: distance d is at index L0 + d
        for g in (A, B):
            g.code_len = code_len
            g.p_start = g.code + 2       # first op of the rest-WORK
        self.gadgets = [A, B]
        self.seam = B.L0 + fuel + 1      # the `~` wall between B's far end and A's
        self.size = self.seam + 1        # A's far cells (if any) follow the wall
        self.extent = [fuel, fuel]       # fuel cells beyond L0 on each side
        self.growth = []                 # (round, side, cells) log, for ungrow

    def partner(self, i):
        return self.gadgets[1 - i]

    def blocks(self):
        return [g.block() for g in self.gadgets]


def fuel_index(m, lay, i, d):
    """Tape index of gadget i's fuel cell at distance d >= 0 from L0 (0 = L0)."""
    g = lay.gadgets[i]
    if g.dir > 0:
        return g.L0 + d
    return g.L0 - d if d <= g.L0 else m.N + g.L0 - d


def b_pos(m, lay, i, b=None):
    """Distance of gadget i's b (or of index b) from its L0 along its side,
    or None if that index is not on the side's trail or fuel."""
    g = lay.gadgets[i]
    if b is None:
        b = m.ips[i].b
    if g.dir > 0:
        d = b - g.L0
        return d if 0 <= d <= lay.extent[1] else None
    if b <= g.L0:
        return g.L0 - b
    if b > lay.seam:
        return m.N + g.L0 - b
    return None


def build(fuel=None, zeros=None, K=BITE, d=LOOKAHEAD, barriers=True, food=True):
    """Return (Machine, Layout): two gadgets facing outward, two IPs, heads
    at home.  Each side holds `zeros` zeros (default 2K) and then food up
    to `fuel` cells (default zeros + 4K; growth adds more); food=False
    leaves zeros."""
    code = assemble(gadget_text(K, d))
    if zeros is None:
        zeros = 2 * K
    if fuel is None:
        fuel = zeros + 4 * K
    lay = Layout(len(code), fuel, K, d, zeros)
    m = Machine(lay.size, barriers=barriers)
    for g in lay.gadgets:
        m.tape[g.lead] = BOUNDARY
        m.tape[g.code:g.code + len(code)] = code
        m.tape[g.trail] = BOUNDARY
    m.tape[lay.seam] = BOUNDARY
    for i in range(2):
        for dd in range(1, fuel + 1):
            m.tape[fuel_index(m, lay, i, dd)] = food_cell(dd, zeros, K) if food else 0
    m.invalidate()
    for g in lay.gadgets:
        m.poke(g.L0, 1)
    A, B = lay.gadgets
    m.segments = ([('A food, zeros, L0 (leftward from L0)', '0' * (fuel + 1)),
                   ('A stomach s g r', '000'), ('~', '~')]
                  + [(f'A {l}', t) for l, t in gadget_segments(K, d)]
                  + [('~', '~'), ('~', '~')]
                  + [(f'B {l}', t) for l, t in gadget_segments(K, d)]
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


# ─── Growing tape ────────────────────────────────────────────────────

def grow(m, lay, i, margin=GROW_MARGIN, by=GROW_BY):
    """If fewer than `margin` cells lie between gadget i's b and the end of
    its side, add `by` fresh cells there (continuing the food sequence) and
    log it.  Call between rounds, at the IP's pass start.  Returns the
    number of cells added."""
    d = b_pos(m, lay, i)
    if d is None or lay.extent[i] - d >= margin:
        return 0
    g = lay.gadgets[i]
    cells = [food_cell(dd, lay.zeros, lay.K)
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
    """Healthy state at a pass start: L is 1 or food+1 under b, stomach
    zero, ix on the partner's leading boundary."""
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
    (rounds, states) with states[i] the stomach state of gadget i at each
    of its pass starts.  grow_tape=True extends the tape at each pass
    start when needed (before recording the state)."""
    starts = [g.p_start for g in lay.gadgets]
    counts, states, r = [0, 0], [[], []], 0
    while r < limit and min(counts) < n:
        m.step_all()
        r += 1
        for i, ip in enumerate(m.ips):
            if ip.p == starts[i] and counts[i] < n:
                counts[i] += 1
                if grow_tape:
                    grow(m, lay, i)
                states[i].append(stomach_state(m, lay, i))
    assert min(counts) >= n, "a pass did not complete"
    return r, states


def rewind(m, lay, rounds):
    for _ in range(rounds):
        step_back(m, lay)


# ─── Tests ───────────────────────────────────────────────────────────

def _check(ok, msg):
    print(f"  [{'ok' if ok else 'FAIL'}] {msg}")
    return ok


def test_layout():
    """Both sides read the same fuel sequence outward from L0; A's is the
    mirror image of B's on the tape; the IPs face as intended."""
    m, lay = build()
    A, B = lay.gadgets
    ok = m.ips[0].b_dir == -1 and m.ips[1].b_dir == 1
    ok &= m.tape[A.code:A.trail] == m.tape[B.code:B.trail]
    ok &= fuel_cells(m, lay, 0, 0, lay.fuel) == fuel_cells(m, lay, 1, 0, lay.fuel)
    ok &= m.tape[0:A.L0 + 1] == m.tape[B.L0:lay.seam][::-1] and m.tape[lay.seam] == BOUNDARY
    ok &= [b_pos(m, lay, i, fuel_index(m, lay, i, dd)) for i in range(2) for dd in (0, 7, lay.fuel)] \
        == [0, 7, lay.fuel] * 2
    ok &= b_pos(m, lay, 0, A.s) is None and b_pos(m, lay, 1, B.r) is None
    ok &= m.segment_at(A.p_start)[0].startswith('A rest') and m.segment_at(B.p_start)[0].startswith('B rest')
    return _check(ok, f"layout: {lay.size} cells, A's side {A.L0 + 1} cells leftward from "
                      f"L0 = {A.L0}, B's rightward from {B.L0}; same code, same fuel sequence, "
                      f"mirror images; A's b_dir = -1")


def test_clean(passes=None):
    m, lay = build()
    K, d = lay.K, lay.d
    passes = passes or 2 * K + 3
    refs = [block_ref(m, lay, i) for i in range(2)]
    s0 = m.state()
    ok, rounds, eats, min_z = True, [], 0, 10**9
    for k in range(passes):
        r, states = run_passes(m, lay)
        rounds.append(r)
        ok &= blocks_ok(m, lay, refs)
        for i in range(2):
            fs = states[i][0]
            ok &= at_rest(fs, lay, i) and b_pos(m, lay, i) == k + 1
            z = zeros_ahead(m, lay, i)
            min_z = min(min_z, z)
            ok &= z >= min(d, K) - 1
            eats += fs[1] != 1
    total = sum(rounds)
    ok &= eats == 2 * (passes // K) and len(set(rounds)) == 2 and min(rounds) == CLEAN_PASS
    ok &= not lay.growth
    rewind(m, lay, total)
    ok &= m.state() == s0
    return _check(ok, f"clean: {passes} passes, {min(rounds)} rounds without an eat, "
                      f"{max(rounds)} with; {eats // 2} eats per gadget (every {K} passes), "
                      f"never fewer than {min_z} zeros ahead, b 1 further out per pass on "
                      f"both sides, stomachs zero, blocks untouched, {total}-round reversal exact")


def test_eat():
    """Start with no zeros: the first pass end eats the first run, on both sides."""
    m, lay = build(zeros=0)
    K = lay.K
    before = [fuel_cells(m, lay, i, 1, 2 * K + 1) for i in range(2)]
    s0 = m.state()
    r, states = run_passes(m, lay)
    v = FOOD[0]
    ok = True
    for i in range(2):
        fs = states[i][0]
        after = fuel_cells(m, lay, i, 1, 2 * K + 1)
        ok &= (fs is not None and at_rest(fs, lay, i) and b_pos(m, lay, i) == 1
               and fs[1] == v + 1 and after[0] == hamming_encode(v + 1)
               and all(x == 0 for x in after[1:K]) and after[K:] == before[i][K:])
        ok &= zeros_ahead(m, lay, i) == K - 1
    rewind(m, lay, r)
    ok &= m.state() == s0
    return _check(ok, f"eat: with 0 zeros ahead the first pass eats run A on both sides: the "
                      f"moult cell holds {v}+1 = L, the other {K - 1} cells are zero, run B "
                      f"intact, b 1 further out, {r} rounds, reversed exactly")


def test_growth(passes=110):
    """Clean passes until both sides have grown: the new cells continue the
    food sequence, A's sit at the top of the tape, the layout bookkeeping
    agrees with the tape, and the whole run reverses exactly, growth
    included."""
    m, lay = build()
    s0 = m.state()
    N0, seam0 = m.N, lay.seam
    total, ok = 0, True
    grown = [0, 0]
    for k in range(passes):
        r, states = run_passes(m, lay)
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
        want = [food_cell(dd, lay.zeros, lay.K) for dd in range(d + 1, lay.extent[i] + 1)]
        ok &= all(x == 0 or x == w for x, w in zip(ahead, want))   # eaten or as seeded
        ok &= ahead[-1] == want[-1] != 0 and len(ahead) == len(want)
        trail = fuel_cells(m, lay, i, 0, d)
        ok &= all(x != 0 for x in trail)
    # the far end of A's side is the top of the tape, farthest cell just above the wall
    ok &= m.tape[lay.seam] == BOUNDARY and m.tape[lay.seam + 1] == food_cell(lay.extent[0], lay.zeros, lay.K)
    ok &= m.tape[lay.seam - 1] == food_cell(lay.extent[1], lay.zeros, lay.K)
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
                r, states = run_passes(m, lay)
                good = blocks_ok(m, lay, refs)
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
    """c errors in B's block at once with exactly d zeros ahead of A's b:
    up to (d-1)/2 corrections fit in the pass; one more starves it."""
    d = LOOKAHEAD
    m0, lay = build(zeros=d)
    ref = block_ref(m0, lay, 1)
    cmax = (d - 1) // 2
    rng = random.Random(3)
    lo, hi = lay.gadgets[1].block()
    results = {}
    for c in (cmax, cmax + 1):
        m, lay = build(zeros=d)
        for addr in rng.sample(range(lo + 1, hi), c):
            m.flip(addr, rng.randrange(16))
        r, states = run_passes(m, lay, n=2)
        fs = states[0][-1]
        ate = states[0][0] is not None and states[0][0][1] != 1
        results[c] = (at_rest(fs, lay, 0) and block_ref(m, lay, 1) == ref and ate, fs)
    ok = results[cmax][0] and not results[cmax + 1][0]
    bad = results[cmax + 1][1]
    return _check(ok, f"{cmax} corrections in one pass with {d} zeros ahead: A survived "
                      f"and ate; {cmax + 1}: starved mid-pass as expected "
                      f"({f'stomach s,g = {bad[2:4]}' if bad else 'head a left the stomach'})")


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
                r, states = run_passes(m, lay, n=2)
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
    total = corrected = missed = double = eats = 0
    for _ in range(passes):
        before = [block_ref(m, lay, i) for i in range(2)]
        singles = [(i, k, x ^ y) for i in range(2)
                   for k, (x, y) in enumerate(zip(before[i], refs[i]))
                   if x != y and bin(x ^ y).count('1') == 1]
        double += sum(1 for i in range(2) for x, y in zip(before[i], refs[i])
                      if x != y and bin(x ^ y).count('1') > 1)
        r, states = run_passes(m, lay)
        total += r
        for i in range(2):
            fs = states[i][0]
            if fs and fs[1] != 1:
                eats += 1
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
                      f"{missed} missed, {double} multi-bit seen (M5); {eats} eats, the tape "
                      f"grew by {grown[0]} (A) and {grown[1]} (B) cells to {m.N}; b at "
                      f"{[b_pos(m, lay, i) for i in range(2)]} from L0; both stomachs healthy")


def test_noise_reversal(rate=300, passes=40, seed=5):
    """A noisy run with eats and growth on both sides is exactly reversible."""
    m, lay = build()
    set_noise(m, lay, rate, seed=seed)
    s0 = m.state()
    N0 = m.N
    total = eats = 0
    for _ in range(passes):
        r, states = run_passes(m, lay)
        total += r
        eats += sum(1 for i in range(2) if states[i][0] and states[i][0][1] != 1)
    good = all(at_rest(states[i][0], lay, i) for i in range(2))
    grown = [sum(by for _, i, by in lay.growth if i == s) for s in range(2)]
    rewind(m, lay, total)
    ok = good and m.state() == s0 and m.N == N0 and eats > 0 and all(g > 0 for g in grown)
    return _check(ok, f"noise {rate}/1M, {passes} passes, {eats} eats, tape grown by "
                      f"{grown[0]} + {grown[1]} cells: {total}-round reversal exact, tape "
                      f"back to {N0} cells")


def test_starve():
    """Without growth the agent eats every run on its side and then dies."""
    K = BITE
    m, lay = build(zeros=2 * K, fuel=6 * K)
    healthy_until = None
    for k in range(200):
        r, states = run_passes(m, lay, grow_tape=False)
        if not all(at_rest(states[i][0], lay, i) for i in range(2)):
            healthy_until = k
            break
    expected = lay.fuel - K + 1     # every cell of the region but the last run's
    ok = healthy_until is not None and abs(healthy_until - expected) <= 2
    return _check(ok, f"starvation without growth: healthy for {healthy_until} passes "
                      f"({lay.zeros} zeros + 4 runs of {K}, {expected} expected), then "
                      f"the stomach breaks")


def run_tests(quick=False):
    ok = True
    m, lay = build()
    print(f"== fb1d agent M4c: 2 x {lay.code_len} code cells (M4's program), facing outward, "
          f"K={lay.K}, d={lay.d}, {lay.size} cells to start, +{GROW_BY} per growth ==")
    ok &= test_layout()
    ok &= test_clean()
    ok &= test_eat()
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
