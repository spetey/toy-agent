#!/usr/bin/env python3
"""
tutorial-fb2d.py — builds and checks the grids used in docs/tutorial-fb2d.md.

Authored or modified by Claude
Version: 1.0 (2026-12-09)

Each lesson of the tutorial has a small grid, saved as
programs/tutorial-N-name.fb2d so that it shows up in the GUI's file list.
This script builds the six files and then runs every claim the tutorial
makes about them (values after so many steps, where the IP goes, exact
reversal), so the tutorial cannot drift away from the simulator.

Run:
    python3 programs/tutorial-fb2d.py           # build the files and check them
    python3 programs/tutorial-fb2d.py --check   # check only, write nothing
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))

from fb2d import (FB2DSimulator, OPCODES, encode_opcode, hamming_encode,
                  cell_to_payload_raw, DIR_E)
import fb2d as _fb2d


def new(rows, cols):
    return FB2DSimulator(rows=rows, cols=cols)


def code(sim, r, c, text):
    """Write instructions along row r starting at column c.
    A space leaves the cell alone."""
    for k, ch in enumerate(text):
        if ch != ' ':
            sim.grid[r * sim.cols + c + k] = encode_opcode(OPCODES[ch])


def data(sim, r, c, value):
    sim.grid[r * sim.cols + c] = hamming_encode(value)


def at(sim, r, c):
    return r * sim.cols + c


def val(sim, r, c):
    return cell_to_payload_raw(sim.grid[r * sim.cols + c])


def start(sim, r, c, **heads):
    """IP at (r, c) facing East; heads given as h0=(r, c) etc."""
    sim.ip_row, sim.ip_col, sim.ip_dir = r, c, DIR_E
    for name, (hr, hc) in heads.items():
        setattr(sim, name, at(sim, hr, hc))
    sim.ips = [sim._capture_ip_state()]


def run(sim, n):
    for _ in range(n):
        sim.step()


def snapshot(sim):
    return (tuple(sim.grid), sim.ip_row, sim.ip_col, sim.ip_dir,
            sim.h0, sim.h1, sim.cl, sim.ex, sim.ix)


def reverses(sim, n):
    """Run n steps forward and n back; True if nothing at all changed."""
    before = snapshot(sim)
    run(sim, n)
    for _ in range(n):
        sim.step_back()
    return snapshot(sim) == before


# ═══════════════════════════════════════════════════════════════════════
#  The six lessons
# ═══════════════════════════════════════════════════════════════════════

def lesson1():
    """A walk: three + on a row.  H0 on the cell at row 3, column 1."""
    sim = new(4, 10)
    code(sim, 1, 3, '+++')
    start(sim, 1, 0, h0=(3, 1), h1=(3, 1), cl=(3, 1), ex=(3, 1), ix=(3, 1))
    return sim


def check1():
    sim = lesson1()
    assert reverses(sim, 50)
    run(sim, 3)
    assert val(sim, 3, 1) == 0 and sim.ip_col == 3
    run(sim, 1)
    assert val(sim, 3, 1) == 1
    run(sim, 6)                              # 10 steps: one lap
    assert val(sim, 3, 1) == 3 and (sim.ip_row, sim.ip_col) == (1, 0)
    run(sim, 10)
    assert val(sim, 3, 1) == 6
    for _ in range(20):
        sim.step_back()
    assert val(sim, 3, 1) == 0
    for _ in range(5):                       # back past the start
        sim.step_back()
    assert val(sim, 3, 1) == 2047


def lesson2():
    """A racetrack of four mirrors with one + on it."""
    sim = new(6, 10)
    code(sim, 1, 1, '/  +  \\')
    code(sim, 4, 1, '\\     /')
    start(sim, 1, 2, h0=(5, 9), h1=(5, 9), cl=(5, 9), ex=(5, 9), ix=(5, 9))
    return sim


def check2():
    sim = lesson2()
    assert reverses(sim, 100)
    seen = set()
    for lap in range(1, 4):
        for _ in range(18):
            seen.add((sim.ip_row, sim.ip_col))
            sim.step()
        assert (sim.ip_row, sim.ip_col, sim.ip_dir) == (1, 2, DIR_E)
        assert val(sim, 5, 9) == lap
    assert len(seen) == 18
    # lesson 7: damage to the mirror at row 1, column 1
    good = sim.grid[at(sim, 1, 1)]
    assert good == encode_opcode(OPCODES['/'])
    op = lambda v: _fb2d._PAYLOAD_TO_OPCODE[_fb2d._CELL_TO_PAYLOAD_RAW[v]]
    assert op(good ^ 1) == OPCODES['/']          # a parity bit: still /
    assert op(good ^ 8) == OPCODES['/']          # one data bit: still /
    assert op(good ^ 8 ^ 32) == 0                # two data bits: no-op
    sim2 = lesson2()
    sim2.grid[at(sim2, 1, 1)] = good ^ 8 ^ 32
    run(sim2, 18)                                # the IP misses the corner
    assert (sim2.ip_row, sim2.ip_col) != (1, 2)
    assert reverses(sim2, 200)                   # and it is still reversible
    return good, good ^ 8, good ^ 8 ^ 32


def lesson3():
    """Heads: H0 walks between two cells, H1 stays on the first."""
    sim = new(5, 12)
    code(sim, 1, 2, '+++E++.W')
    start(sim, 1, 0, h0=(3, 2), h1=(3, 2), cl=(4, 11), ex=(4, 11), ix=(4, 11))
    return sim


def check3():
    sim = lesson3()
    assert reverses(sim, 60)
    run(sim, 5)                                  # past +++
    assert (val(sim, 3, 2), val(sim, 3, 3)) == (3, 0)
    run(sim, 1)                                  # E
    assert sim.h0 == at(sim, 3, 3)
    run(sim, 2)                                  # ++
    assert (val(sim, 3, 2), val(sim, 3, 3)) == (3, 2)
    run(sim, 1)                                  # .
    assert (val(sim, 3, 2), val(sim, 3, 3)) == (3, 5)
    run(sim, 1)                                  # W
    assert sim.h0 == at(sim, 3, 2)
    run(sim, 2 + 12)                             # one more lap
    assert (val(sim, 3, 2), val(sim, 3, 3)) == (6, 13)


def lesson4(flag=1):
    """A decision: two paths that split on [CL] and join again."""
    sim = new(5, 12)
    code(sim, 1, 3, '/++\\')
    code(sim, 2, 3, '%- &')
    data(sim, 4, 1, flag)
    data(sim, 4, 3, 10)
    start(sim, 2, 0, cl=(4, 1), h0=(4, 3), h1=(4, 11), ex=(4, 11), ix=(4, 11))
    return sim


def check4():
    sim = lesson4(1)
    assert reverses(sim, 80)
    run(sim, 5)
    assert (sim.ip_row, sim.ip_col) == (1, 4)    # went up
    run(sim, 9)                                  # 14 steps: one lap
    assert (sim.ip_row, sim.ip_col) == (2, 0) and val(sim, 4, 3) == 12
    sim = lesson4(0)
    assert reverses(sim, 80)
    run(sim, 5)
    assert (sim.ip_row, sim.ip_col) == (2, 5)    # went straight on
    run(sim, 7)                                  # 12 steps: one lap
    assert (sim.ip_row, sim.ip_col) == (2, 0) and val(sim, 4, 3) == 9


def lesson5():
    """A loop: add x into y, with a breadcrumb under EX."""
    sim = new(6, 12)
    code(sim, 1, 3, '/    \\')
    code(sim, 2, 3, '(P+; %')
    data(sim, 4, 2, 3)        # x, under CL
    data(sim, 4, 5, 4)        # y, under H0
    start(sim, 2, 0, cl=(4, 2), h0=(4, 5), ex=(4, 8), h1=(5, 11), ix=(5, 11))
    return sim


def check5():
    sim = lesson5()
    assert reverses(sim, 60)
    steps = 0
    while (sim.ip_row, sim.ip_col) != (2, 9):
        sim.step()
        steps += 1
        assert steps < 200
    # x, y, breadcrumb
    assert (val(sim, 4, 2), val(sim, 4, 5), val(sim, 4, 8)) == (0, 7, 3)
    for _ in range(steps):
        sim.step_back()
    assert (val(sim, 4, 2), val(sim, 4, 5), val(sim, 4, 8)) == (3, 4, 0)
    # without the breadcrumb the join would send a returning IP the wrong way
    sim = lesson5()
    sim.grid[at(sim, 2, 4)] = 0                  # remove P
    run(sim, 9)                                  # ( . + ; . % -> up
    assert (sim.ip_row, sim.ip_col) == (1, 8)
    while (sim.ip_row, sim.ip_col) != (2, 3):
        sim.step()
    sim.step()                                   # arrives South, [EX] = 0
    assert sim.ip_row == 3                       # passes straight through
    return steps


def lesson6():
    """Forgetting: Z swaps the value into a fresh cell under EX."""
    sim = new(4, 10)
    code(sim, 1, 3, 'Z]')
    data(sim, 3, 2, 7)
    start(sim, 1, 0, h0=(3, 2), ex=(3, 5), h1=(3, 9), cl=(3, 9), ix=(3, 9))
    return sim


def check6():
    sim = lesson6()
    assert reverses(sim, 40)
    run(sim, 5)
    assert (val(sim, 3, 2), val(sim, 3, 5)) == (0, 7)
    assert sim.ex == at(sim, 3, 6)


LESSONS = [
    ('tutorial-1-walk', lesson1, check1),
    ('tutorial-2-racetrack', lesson2, check2),
    ('tutorial-3-heads', lesson3, check3),
    ('tutorial-4-decision', lesson4, check4),
    ('tutorial-5-loop', lesson5, check5),
    ('tutorial-6-forget', lesson6, check6),
]


def main():
    write = '--check' not in sys.argv[1:]
    for name, build, check in LESSONS:
        extra = check()
        note = ''
        if name.endswith('racetrack'):
            note = (f'   (mirror cell {extra[0]}; one data bit flipped '
                    f'{extra[1]}; two flipped {extra[2]})')
        if name.endswith('loop'):
            note = f'   (loop finishes after {extra} steps)'
        if write:
            sim = build()
            sim.save_state(os.path.join(HERE, name + '.fb2d'))
        print(f'  {name:22s} checked{", written" if write else ""}{note}')
    print('ALL TUTORIAL GRIDS CHECKED')


if __name__ == '__main__':
    main()
