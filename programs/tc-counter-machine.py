#!/usr/bin/env python3
"""
tc-counter-machine.py — reversible two-counter machines compiled to fb2d.

Authored or modified by Claude
Version: 1.0 (2026-12-09)

This is the executable half of the Turing-completeness proof in
docs/turing-completeness.md.  It contains

  * RCM       a reversible two-counter machine in Morita's quadruple form,
              with the determinism and reversibility checks and a
              reference interpreter (forward and backward);
  * compile_rcm()   the translation of any such machine into an fb2d grid
              that uses only eight instructions and never writes a cell:
                  /  \\      mirrors (wires)
                  &  (      "is counter 1 / counter 2 zero?"
                  >  <      counter 1 up / down   (CL moves east / west)
                  ]  [      counter 2 up / down   (EX moves east / west)
  * tests     the compiled grid is run in the real simulator and compared,
              configuration by configuration, with the reference
              interpreter: four hand-written machines and a few hundred
              random ones.  Every run is also stepped back to its start.

A counter is the distance of a head from a wall cell (~) at column 0 of an
otherwise empty row: counter 1 is CL's column, counter 2 is EX's column.
"The counter is zero" is "the head is on the wall", which the conditional
mirrors & and ( can see, because the wall is the only nonzero cell there.

Run:
    python3 programs/tc-counter-machine.py            # all tests (~10 s)
    python3 programs/tc-counter-machine.py --quick    # fewer random machines
    python3 programs/tc-counter-machine.py --show halve
    python3 programs/tc-counter-machine.py --save     # write the demo .fb2d files
"""

import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from fb2d import (FB2DSimulator, OPCODES, OPCODE_TO_CHAR, encode_opcode,
                  DIR_E, DIR_S, DATA_MASK)
import fb2d as _fb2d

WALL = 0xFFFF          # the boundary cell '~': nonzero payload, decodes to NOP
TESTS = ('Z', 'P')     # counter is Zero / Positive
SHIFTS = ('-', '0', '+')


# ═══════════════════════════════════════════════════════════════════════
#  Reversible two-counter machines
# ═══════════════════════════════════════════════════════════════════════

class RCMError(ValueError):
    pass


class RCM:
    """A two-counter machine given as a list of quadruples (q, i, x, q2).

    q, q2   states (any hashable, usually short strings)
    i       which counter: 1 or 2
    x       'Z'  if counter i is zero,     go from q to q2
            'P'  if counter i is positive, go from q to q2
            '+'  add one to counter i,      go from q to q2
            '-'  subtract one from counter i (only possible if it is
                 positive), go from q to q2
            '0'  do nothing,                go from q to q2

    The machine halts when no quadruple applies.

    Deterministic: two different quadruples that LEAVE the same state must
    be a Z test and a P test of the same counter.
    Reversible:    two different quadruples that ENTER the same state must
    be a Z test and a P test of the same counter.
    """

    def __init__(self, quads, name=''):
        self.name = name
        self.quads = [tuple(q) for q in quads]
        self.states = []
        for (q, i, x, q2) in self.quads:
            if i not in (1, 2):
                raise RCMError(f'counter must be 1 or 2: {(q, i, x, q2)}')
            if x not in TESTS + SHIFTS:
                raise RCMError(f'bad operation {x!r}: {(q, i, x, q2)}')
            for s in (q, q2):
                if s not in self.states:
                    self.states.append(s)
        if len(set(self.quads)) != len(self.quads):
            raise RCMError('duplicate quadruple')
        self.out = {s: [] for s in self.states}
        self.inc = {s: [] for s in self.states}
        for quad in self.quads:
            self.out[quad[0]].append(quad)
            self.inc[quad[3]].append(quad)
        self._check(self.out, 'deterministic', 'leave')
        self._check(self.inc, 'reversible', 'enter')

    @staticmethod
    def _check(table, word, verb):
        for s, qs in table.items():
            if len(qs) <= 1:
                continue
            ok = (len(qs) == 2
                  and qs[0][1] == qs[1][1]
                  and {qs[0][2], qs[1][2]} == {'Z', 'P'})
            if not ok:
                raise RCMError(
                    f'not {word}: quadruples that {verb} state {s!r} must be '
                    f'a Z/P test pair on one counter, got {qs}')

    # ── reference interpreter ────────────────────────────────────────

    def step(self, config):
        """One step forward.  config = (state, c1, c2).  None if halted."""
        q, c1, c2 = config
        c = [None, c1, c2]
        for (_, i, x, q2) in self.out.get(q, ()):
            if x == 'Z' and c[i] == 0:
                return (q2, c1, c2)
            if x == 'P' and c[i] > 0:
                return (q2, c1, c2)
            if x in SHIFTS:
                if x == '-' and c[i] == 0:
                    return None
                c[i] += {'-': -1, '0': 0, '+': 1}[x]
                return (q2, c[1], c[2])
        return None

    def step_back(self, config):
        """One step backward.  None if the configuration has no predecessor."""
        q2, c1, c2 = config
        c = [None, c1, c2]
        for (q, i, x, _) in self.inc.get(q2, ()):
            if x == 'Z' and c[i] == 0:
                return (q, c1, c2)
            if x == 'P' and c[i] > 0:
                return (q, c1, c2)
            if x in SHIFTS:
                if x == '+' and c[i] == 0:
                    return None
                c[i] -= {'-': -1, '0': 0, '+': 1}[x]
                return (q, c[1], c[2])
        return None

    def run(self, config, max_steps=10**6):
        """Return the list of configurations visited, start included."""
        trace = [config]
        for _ in range(max_steps):
            config = self.step(config)
            if config is None:
                break
            trace.append(config)
        return trace


# ═══════════════════════════════════════════════════════════════════════
#  The compiler
# ═══════════════════════════════════════════════════════════════════════
#
#  n states, m quadruples ("wires").  Every state gets a row and three
#  columns of its own; every wire gets a column on the west, a column on
#  the east, a row on the north and a row on the south, all its own.
#
#        col 0     1 .. m        m+1 .. m+3n         m+3n+1 .. 2m+3n
#               west columns    state columns         east columns
#   rows 0 .. m-1        north rows  (one per wire)
#   rows m .. m+n-1      state rows  (one per state, on a diagonal)
#   rows m+n .. 2m+n-1   south rows  (one per wire)
#   row  2m+n            empty
#   row  2m+n+1          counter 1:  ~ at column 0, then zeros   (CL here)
#   row  2m+n+2          counter 2:  ~ at column 0, then zeros   (EX here)
#
#  State j sits at row m+j, columns x, x+1, x+2 with x = m+1+3j:
#
#      [merge] [op] [op2]
#
#  The IP reaches [merge] travelling East (west port) or South (north
#  port) and always leaves it travelling East.  "The machine is in state
#  j" means: the IP is on [op], travelling East.

class Layout:
    """Where everything is in a compiled grid."""
    pass


def compile_rcm(machine, start, c1=0, c2=0, capacity=None):
    """Compile `machine` to an fb2d simulator, ready to run from
    configuration (start, c1, c2).  `capacity` is the largest counter value
    the torus must hold (default: enough for the box, at least c1, c2)."""
    n = len(machine.states)
    m = len(machine.quads)
    idx = {s: j for j, s in enumerate(machine.states)}

    L = Layout()
    L.machine = machine
    L.n, L.m = n, m
    L.box_rows = 2 * m + n            # rows 0 .. box_rows-1 hold the machine
    L.box_cols = 2 * m + 3 * n + 1    # cols 0 .. box_cols-1
    L.row_c1 = L.box_rows + 1
    L.row_c2 = L.box_rows + 2
    rows = L.box_rows + 4
    need = max(c1, c2, capacity or 0) + 2
    cols = max(L.box_cols + 1, need)
    L.rows, L.cols = rows, cols

    L.state_row = {s: m + idx[s] for s in machine.states}
    L.state_col = {s: m + 1 + 3 * idx[s] for s in machine.states}
    L.canon = {(L.state_row[s], L.state_col[s] + 1): s for s in machine.states}

    sim = FB2DSimulator(rows=rows, cols=cols)

    def put(r, c, ch):
        assert 0 <= r < L.box_rows and 0 <= c < L.box_cols, (r, c, ch)
        flat = r * cols + c
        assert sim.grid[flat] == 0, f'cell ({r},{c}) used twice'
        sim.grid[flat] = encode_opcode(OPCODES[ch])

    test_op = {1: '&', 2: '('}        # reflect \ if the counter is zero
    up_op = {1: '>', 2: ']'}
    down_op = {1: '<', 2: '['}

    # ── the states ──
    for s in machine.states:
        r, x = L.state_row[s], L.state_col[s]
        ins, outs = machine.inc[s], machine.out[s]
        if len(ins) == 2:                       # merge of a Z/P pair
            put(r, x, test_op[ins[0][1]])
        if outs:
            _, i, op, _ = outs[0]
            if op in TESTS:
                put(r, x + 1, test_op[i])
            elif op == '+':
                put(r, x + 1, up_op[i])
            elif op == '-':
                put(r, x + 1, test_op[i])       # guard: halt if already zero
                put(r, x + 2, down_op[i])

    # ── the wires ──
    for w, (q, i, op, q2) in enumerate(machine.quads):
        west, east = 1 + w, m + 3 * n + 1 + w
        north, south = w, m + n + w
        ra, xa = L.state_row[q], L.state_col[q]
        rb, xb = L.state_row[q2], L.state_col[q2]
        if op == 'Z':
            # leaves [op] going South, turn East on the south row
            put(south, xa + 1, '\\')
            put(south, east, '/')               # East -> North
        else:
            # leaves the state going East
            put(ra, east, '/')                  # East -> North
        put(north, east, '\\')                  # North -> West
        if len(machine.inc[q2]) == 2 and op == 'Z':
            put(north, xb, '/')                 # West -> South, north port
        else:
            put(north, west, '/')               # West -> South
            put(rb, west, '\\')                 # South -> East, west port

    # ── the counters ──
    sim.grid[L.row_c1 * cols + 0] = WALL
    sim.grid[L.row_c2 * cols + 0] = WALL
    sim.cl = L.row_c1 * cols + c1
    sim.ex = L.row_c2 * cols + c2
    # park the unused heads on the empty row, out of the way
    sim.h0 = sim.h1 = sim.ix = L.box_rows * cols

    sim.ip_row = L.state_row[start]
    sim.ip_col = L.state_col[start] + 1
    sim.ip_dir = DIR_E
    sim.ips = [sim._capture_ip_state()]
    return sim, L


def read_config(sim, L):
    """If the IP is on a state's [op] cell travelling East, return the
    machine configuration it encodes, else None."""
    s = L.canon.get((sim.ip_row, sim.ip_col))
    if s is None or sim.ip_dir != DIR_E:
        return None
    cl_r, cl_c = divmod(sim.cl, L.cols)
    ex_r, ex_c = divmod(sim.ex, L.cols)
    assert cl_r == L.row_c1 and ex_r == L.row_c2
    return (s, cl_c, ex_c)


def halted(sim, L):
    """The IP has left the machine's box."""
    return sim.ip_row >= L.box_rows or sim.ip_col >= L.box_cols


def run_fb2d(sim, L, max_configs=10**6):
    """Run the compiled grid.  Returns (trace, fb2d_steps): the machine
    configurations it passes through, until it halts or max_configs."""
    trace = [read_config(sim, L)]
    assert trace[0] is not None
    steps = 0
    budget = 4 * (L.rows + L.cols) + 16   # no wire is longer than this
    while len(trace) < max_configs:
        for _ in range(budget):
            sim.step()
            steps += 1
            if halted(sim, L):
                return trace, steps
            cfg = read_config(sim, L)
            if cfg is not None:
                trace.append(cfg)
                break
        else:
            raise AssertionError('IP lost inside the box')
    return trace, steps


def render(sim, L, box_only=False):
    """ASCII picture of the grid (blank = zero cell)."""
    lines = []
    last = L.box_rows if box_only else sim.rows
    for r in range(last):
        row = []
        for c in range(sim.cols):
            v = sim.grid[r * sim.cols + c]
            if v == 0:
                ch = ' '
            elif v == WALL:
                ch = '~'
            else:
                ch = OPCODE_TO_CHAR[_fb2d._PAYLOAD_TO_OPCODE[_fb2d._CELL_TO_PAYLOAD_RAW[v]]]
            flat = r * sim.cols + c
            if not box_only:
                if flat == sim.cl and flat == sim.ex:
                    ch = '*'
                elif flat == sim.cl:
                    ch = 'C'
                elif flat == sim.ex:
                    ch = 'X'
            row.append(ch)
        lines.append(''.join(row).rstrip())
    return '\n'.join(lines)


# ═══════════════════════════════════════════════════════════════════════
#  Example machines
# ═══════════════════════════════════════════════════════════════════════

def machine_move():
    """(n, 0)  ->  (0, n):  move counter 1 into counter 2."""
    return RCM([
        ('start', 2, 'Z', 'loop'),     # counter 2 must be empty on entry
        ('loop',  1, 'Z', 'done'),
        ('loop',  1, 'P', 'take'),
        ('take',  1, '-', 'give'),
        ('give',  2, '+', 'again'),
        ('again', 2, 'P', 'loop'),     # on the way back counter 2 is > 0
    ], name='move')


def machine_double():
    """(n, 0)  ->  (0, 2n)."""
    return RCM([
        ('start', 2, 'Z', 'loop'),
        ('loop',  1, 'Z', 'done'),
        ('loop',  1, 'P', 'take'),
        ('take',  1, '-', 'give1'),
        ('give1', 2, '+', 'give2'),
        ('give2', 2, '+', 'again'),
        ('again', 2, 'P', 'loop'),
    ], name='double')


def machine_halve():
    """(n, 0)  ->  (0, n // 2), ending in state 'even' or 'odd'.
    The remainder is not thrown away: it is kept in the final state."""
    return RCM([
        ('start', 2, 'Z', 'loop'),
        ('loop',  1, 'Z', 'even'),
        ('loop',  1, 'P', 'take1'),
        ('take1', 1, '-', 'mid'),
        ('mid',   1, 'Z', 'odd'),
        ('mid',   1, 'P', 'take2'),
        ('take2', 1, '-', 'give'),
        ('give',  2, '+', 'again'),
        ('again', 2, 'P', 'loop'),
    ], name='halve')


def machine_times4():
    """(n, 0)  ->  (4n, 0): double into counter 2, then double back."""
    return RCM([
        ('start', 2, 'Z', 'A'),
        ('A',     1, 'Z', 'mid'),
        ('A',     1, 'P', 'A1'),
        ('A1',    1, '-', 'A2'),
        ('A2',    2, '+', 'A3'),
        ('A3',    2, '+', 'A4'),
        ('A4',    2, 'P', 'A'),
        ('mid',   1, 'Z', 'B'),        # counter 1 is empty here
        ('B',     2, 'Z', 'done'),
        ('B',     2, 'P', 'B1'),
        ('B1',    2, '-', 'B2'),
        ('B2',    1, '+', 'B3'),
        ('B3',    1, '+', 'B4'),
        ('B4',    1, 'P', 'B'),
    ], name='times4')


EXAMPLES = {
    'move': (machine_move, 'start'),
    'double': (machine_double, 'start'),
    'halve': (machine_halve, 'start'),
    'times4': (machine_times4, 'start'),
}


def random_rcm(rng, n_states):
    """A random deterministic, reversible two-counter machine."""
    states = [f's{j}' for j in range(n_states)]
    stubs = []                                   # (q, i, x) still without target
    for q in states:
        kind = rng.choice(['halt', 'shift', 'shift', 'test', 'test', 'test'])
        i = rng.choice([1, 2])
        if kind == 'shift':
            stubs.append((q, i, rng.choice(SHIFTS)))
        elif kind == 'test':
            which = rng.choice(['Z', 'P', 'ZP', 'ZP', 'ZP'])
            for x in which:
                stubs.append((q, i, x))
    rng.shuffle(stubs)
    quads = []
    free = states[:]
    rng.shuffle(free)
    for q2 in free:
        if not stubs:
            break
        if rng.random() < 0.45:
            # try to give q2 a Z/P pair on one counter
            i = rng.choice([1, 2])
            zs = [s for s in stubs if s[1] == i and s[2] == 'Z']
            ps = [s for s in stubs if s[1] == i and s[2] == 'P']
            if zs and ps:
                for s in (zs[0], ps[0]):
                    stubs.remove(s)
                    quads.append(s + (q2,))
                continue
        if rng.random() < 0.9:
            s = stubs.pop()
            quads.append(s + (q2,))
    return RCM(quads, name='random')


# ═══════════════════════════════════════════════════════════════════════
#  Tests
# ═══════════════════════════════════════════════════════════════════════

def snapshot(sim):
    return (tuple(sim.grid), sim.ip_row, sim.ip_col, sim.ip_dir,
            sim.h0, sim.h1, sim.ix, sim.cl, sim.ex)


def check_against_reference(machine, start, c1, c2, max_configs=400):
    """Compile, run, compare with the reference interpreter, then run
    everything backward.  Returns (number of configurations, fb2d steps)."""
    ref = machine.run((start, c1, c2), max_steps=max_configs - 1)
    cap = max(max(c[1], c[2]) for c in ref) + 2
    sim, L = compile_rcm(machine, start, c1, c2, capacity=cap)
    before = snapshot(sim)
    trace, steps = run_fb2d(sim, L, max_configs=max_configs)
    assert trace == ref[:len(trace)], (
        f'{machine.name}: traces differ\n fb2d {trace[:8]}\n ref  {ref[:8]}')
    if len(trace) < max_configs:
        # fb2d left the box: the machine must have halted at the same place
        assert len(ref) == len(trace), f'{machine.name}: fb2d halted early'
        assert machine.step(ref[-1]) is None
    else:
        assert len(ref) == max_configs
    assert tuple(sim.grid) == before[0], 'the grid was written to'
    # the machine itself is reversible: check the reference backward too
    for a, b in zip(ref, ref[1:]):
        assert machine.step_back(b) == a
    # and fb2d steps back to exactly where it started
    for _ in range(steps):
        sim.step_back()
    assert snapshot(sim) == before, f'{machine.name}: reversal failed'
    return len(trace), steps


def test_examples():
    print('── hand-written machines ──')
    expect = {
        'move':   lambda n: ('done', 0, n),
        'double': lambda n: ('done', 0, 2 * n),
        'halve':  lambda n: ('even' if n % 2 == 0 else 'odd', 0, n // 2),
        'times4': lambda n: ('done', 4 * n, 0),
    }
    for name, (make, start) in EXAMPLES.items():
        machine = make()
        total = 0
        for n in range(0, 13):
            ref = machine.run((start, n, 0))
            assert ref[-1] == expect[name](n), (name, n, ref[-1])
            configs, steps = check_against_reference(
                machine, start, n, 0, max_configs=10**5)
            assert configs == len(ref)
            total += steps
        print(f'  {name:7s} {len(machine.states):2d} states '
              f'{len(machine.quads):2d} quadruples: inputs 0..12 agree with '
              f'the reference, reversed exactly ({total} fb2d steps)')


def test_rejects_irreversible():
    print('── the checks reject bad machines ──')
    bad = [
        # two ways into 'b' that are not a Z/P pair: information is lost
        [('a', 1, '+', 'b'), ('c', 1, '+', 'b')],
        # a Z/P pair into 'b', but on different counters
        [('a', 1, 'Z', 'b'), ('c', 2, 'P', 'b')],
        # two ways out of 'a' that are not a test: not deterministic
        [('a', 1, '+', 'b'), ('a', 1, '-', 'c')],
    ]
    for quads in bad:
        try:
            RCM(quads)
        except RCMError:
            continue
        raise AssertionError(f'accepted {quads}')
    print('  3 ill-formed machines rejected')


def test_random(n_machines, seed=2026):
    print(f'── {n_machines} random machines ──')
    rng = random.Random(seed)
    runs = configs = steps = halts = longest = 0
    for k in range(n_machines):
        machine = random_rcm(rng, rng.randint(2, 9))
        if not machine.quads:
            continue
        for _ in range(6):
            start = rng.choice(machine.states)
            c1, c2 = rng.choice([0, 0, 1, 2, 5]), rng.choice([0, 0, 1, 3, 7])
            nc, ns = check_against_reference(machine, start, c1, c2,
                                             max_configs=120)
            runs += 1
            configs += nc
            steps += ns
            halts += nc < 120
            longest = max(longest, nc)
    print(f'  {runs} runs, {configs} machine steps, {steps} fb2d steps, '
          f'{halts} runs halted, longest run {longest} configurations: '
          f'all agree with the reference and reverse exactly')


def test_only_eight_instructions():
    print('── instruction census ──')
    used = set()
    rng = random.Random(7)
    machines = [make() for make, _ in EXAMPLES.values()]
    machines += [random_rcm(rng, 8) for _ in range(50)]
    for machine in machines:
        if not machine.quads:
            continue
        sim, L = compile_rcm(machine, machine.states[0])
        for v in sim.grid:
            if v not in (0, WALL):
                used.add(OPCODE_TO_CHAR[
                    _fb2d._PAYLOAD_TO_OPCODE[_fb2d._CELL_TO_PAYLOAD_RAW[v]]])
    assert used <= set('/\\&(><][') and len(used) == 8, used
    print(f'  compiled grids use only: {" ".join(sorted(used))}')


def save_demos():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    for name, n in (('double', 5), ('halve', 9)):
        make, start = EXAMPLES[name]
        sim, L = compile_rcm(make(), start, n, 0, capacity=2 * n + 2)
        path = os.path.join(out_dir, f'tc-rcm-{name}.fb2d')
        sim.save_state(path)
        print(f'  wrote {os.path.relpath(path)}  '
              f'({sim.rows}x{sim.cols}, counter 1 = {n})')


def show(name, n=3):
    make, start = EXAMPLES[name]
    machine = make()
    sim, L = compile_rcm(machine, start, n, 0, capacity=2 * n + 2)
    print(f'{name}: {len(machine.states)} states, {len(machine.quads)} '
          f'quadruples, grid {sim.rows}x{sim.cols}')
    for q in machine.quads:
        print('   ', q)
    print(render(sim, L))
    print('states (row, column of [op]):')
    for s in machine.states:
        print(f'    {s:8s} ({L.state_row[s]}, {L.state_col[s] + 1})')
    trace, steps = run_fb2d(sim, L)
    print(f'run from ({start}, {n}, 0): {len(trace)} configurations, '
          f'{steps} fb2d steps, ends in {trace[-1]}')


def main():
    args = sys.argv[1:]
    if '--show' in args:
        k = args.index('--show')
        name = args[k + 1]
        n = int(args[k + 2]) if len(args) > k + 2 else 3
        show(name, n)
        return
    if '--save' in args:
        save_demos()
        return
    test_rejects_irreversible()
    test_only_eight_instructions()
    test_examples()
    test_random(60 if '--quick' in args else 400)
    print('ALL COUNTER-MACHINE TESTS PASSED')


if __name__ == '__main__':
    main()
