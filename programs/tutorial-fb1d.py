#!/usr/bin/env python3
"""
tutorial-fb1d.py — checks every example in docs/tutorial-fb1d.md.

Authored or modified by Claude
Version: 1.0 (2026-12-09)

The tutorial's examples are typed into the "blank" tape of fb1d.html
(code at address 0, a data field such as `21=7,7,7`, a heads field such
as `a=20 b=40`).  This script builds the same tapes in fb1d.py, which the
workbench's own interpreter is verified against, runs each program to the
end of its code, and checks what the tutorial says happens, including
that every run steps back to exactly where it started.

Run:
    python3 programs/tutorial-fb1d.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import fb1d


def blank(code, data='', heads='', size=64):
    """The workbench's blank tape: same field syntax (without ^ bit flips)."""
    cells = fb1d.assemble(code)
    m = fb1d.Machine(size=size)
    m.tape[:len(cells)] = cells
    m.invalidate()
    for tok in data.split():
        addr, values = tok.split('=')
        for k, v in enumerate(values.split(',')):
            m.poke(int(addr) + k, int(v))
    ip = m.ips[0]
    for tok in heads.split():
        name, v = tok.split('=')
        setattr(ip, name, int(v))
    m.code_end = len(cells)
    return m


def finish(m, limit=10**5):
    """Run to the end of the code.  Returns the number of steps."""
    ip = m.ips[0]
    n = 0
    while ip.p != m.code_end:
        m.step_all()
        n += 1
        assert n < limit
    return n


def cells(m, lo, n):
    return [m.peek(lo + k) for k in range(n)]


def run(code, data='', heads='', size=64):
    """Build, run to the end, check exact reversal, return (machine, steps)."""
    m = blank(code, data, heads, size)
    start = m.state()
    n = finish(m)
    back = blank(code, data, heads, size)
    finish(back)
    for _ in range(n):
        back.step_back_all()
    assert back.state() == start, f'{code!r} does not reverse'
    return m, n


def main():
    # 1. heads and arithmetic
    m, n = run('+++>++', heads='a=20')
    assert cells(m, 20, 2) == [3, 2] and m.ips[0].a == 21 and n == 6
    m, n = run('-', heads='a=20')
    assert cells(m, 20, 1) == [2047]
    print('  1  +++>++            cells 20,21 = 3,2; a ends on 21; 0 - 1 = 2047')

    # 2. XOR
    m, _ = run('.', '20=5', 'a=20 b=30')
    assert m.peek(30) == 5
    m, _ = run('..', '20=5', 'a=20 b=30')
    assert m.peek(30) == 0
    m, _ = run('.', '20=5 30=3', 'a=20 b=30')
    assert m.peek(30) == 6
    m, _ = run('.', '20=5', 'a=20 b=20')
    assert m.peek(20) == 5                      # guard: a == b does nothing
    print('  2  .                 copy into zero = 5; twice = 0; into 3 = 6; '
          'a == b does nothing')

    # 3. the bracket pair
    m, n = run('[>]', '21=7,7,7', 'a=20')
    assert m.ips[0].a == 24 and n == 9
    m, n = run('[>]', '21=7,7,7', 'a=21')
    assert m.ips[0].a == 21 and n == 1          # skipped: started on nonzero
    m, n = run('[>]', '21=7,7,7', 'a=24')
    assert m.ips[0].a == 25 and n == 3          # ran once
    print('  3  [>]               from 20 walks to 24 in 9 steps; from 21 it '
          'is skipped; from 24 it runs once')

    # 4. the copy loop
    m, n = run('[.>}]', '21=4,5,6', 'a=20 b=40')
    assert cells(m, 41, 3) == [4, 5, 6] and cells(m, 21, 3) == [4, 5, 6]
    assert (m.ips[0].a, m.ips[0].b) == (24, 44)
    print(f'  4  [.>}}]             copies 4,5,6 to 41..43 in {n} steps')

    # 5. if
    m, _ = run('?P!', '20=9', 'a=20 b=30')
    assert m.peek(30) == 1 and m.peek(20) == 9
    m, _ = run('?P!', '', 'a=20 b=30')
    assert m.peek(30) == 0
    m, _ = run('[P]', '', 'a=20 b=30')
    assert m.peek(30) == 1
    m, _ = run('[P]', '20=9', 'a=20 b=30')
    assert m.peek(30) == 0
    print('  5  ?P!  [P]          if-nonzero and if-zero')

    # 6. a counting loop with a history
    m, n = run('(}-<+>?P!)', '19=5,3', 'a=20 b=40')
    assert cells(m, 19, 2) == [8, 0]
    assert cells(m, 40, 5) == [0, 1, 1, 0, 0] and m.ips[0].b == 43
    print(f'  6  (}}-<+>?P!)        5 + 3 = 8 in {n} steps; history 0 1 1 0')
    # the same without the record cannot be written with one pair:
    m, _ = run('?-<+>!', '19=5,3', 'a=20 b=40')
    assert cells(m, 19, 2) == [6, 2]            # one round only
    m, n = run('?P!%}(}-<+>?P!)P&}', '19=5,3', 'a=20 b=40')
    assert cells(m, 19, 2) == [8, 0] and cells(m, 40, 5) == [1, 0, 1, 1, 1]
    m, _ = run('?P!%}(}-<+>?P!)P&}', '19=5,0', 'a=20 b=40')
    assert cells(m, 19, 2) == [5, 0] and cells(m, 40, 2) == [0, 0]
    assert m.ips[0].b == 41
    print('     ?P!%}(}-<+>?P!)P&}  the full while loop; x = 0 is handled')

    # 7. names
    named = 'b0[ b> a- a< a+ a> a1[ b+ ]a1 ]b0'
    assert fb1d.assemble(named) == fb1d.assemble('(}-<+>?P!)')
    assert fb1d.disassemble(fb1d.assemble('(}-<+>?P!)')) == named
    print('  7  names             ' + named)

    # 8. damage: one data bit keeps the op, two make a no-op
    plus = fb1d.OP_CELL['+']
    assert fb1d.CELL_OP[plus ^ (1 << 3)] == fb1d.CELL_OP[plus]
    assert fb1d.CELL_OP[plus ^ (1 << 0)] == fb1d.CELL_OP[plus]
    assert fb1d.CELL_OP[plus ^ (1 << 3) ^ (1 << 5)] == 0
    m = blank('+++>++', heads='a=20')
    m.flip(1, 3)
    finish(m)
    assert cells(m, 20, 2) == [3, 2]
    m = blank('+++>++', heads='a=20')
    m.flip(1, 3)
    m.flip(1, 5)
    finish(m)
    assert cells(m, 20, 2) == [2, 2]
    print('  8  damage            bit 3 of a + flipped: still +; bits 3 and 5: '
          'no-op (3,2 becomes 2,2)')
    print('ALL FB1D TUTORIAL EXAMPLES CHECKED')


if __name__ == '__main__':
    main()
