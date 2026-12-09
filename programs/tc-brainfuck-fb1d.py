#!/usr/bin/env python3
"""
tc-brainfuck-fb1d.py — Brainfuck compiled to fb1d, one zero per decision.

Authored or modified by Claude
Version: 1.0 (2026-12-09)

This is the executable half of the fb1d part of the Turing-completeness
proof in docs/turing-completeness.md.

Brainfuck's loop `[ S ]` means "while the current cell is not zero, do S".
That is not reversible: after the loop the cell is zero whether the loop
ran three times or not at all.  fb1d's brackets are reversible, and the
price is that the same cell must say "enter" at the opening bracket and
"leave" at the closing one.  The translation below pays that price in the
plainest way (Bennett's): every time Brainfuck tests a cell, the answer is
written into a fresh zero cell of a history tape under head b, and the
fb1d brackets test those history cells instead.

    Brainfuck     fb1d
    +  -          +  -
    >  <          <  >          (the data tape runs leftward from the code)
    [ S ]         ?P!  %  }  (  }  S'  ?P!  )  P  &  }

where S' is the translation of S, and

    ?P!     "if the cell under a is not zero, add one to the cell under b"
    % .. &  a block that runs once if the cell under b is not zero
    ( .. )  a block that repeats while the cell under b is not zero
    }       b moves right, onto the next fresh zero

Invariant: outside these three tests, b rests on a zero cell and every
cell to its right is zero.

Tape layout:   ... data  | code |  history ...
               a starts on the cell just left of the code (Brainfuck cell
               0), b on the first cell right of it.

Run:
    python3 programs/tc-brainfuck-fb1d.py            # all tests (~10 s)
    python3 programs/tc-brainfuck-fb1d.py --quick
    python3 programs/tc-brainfuck-fb1d.py --show '[->+<]'
"""

import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

import fb1d

MOD = 2048            # fb1d payloads are 11 bits


# ═══════════════════════════════════════════════════════════════════════
#  Brainfuck (no input/output; cells count modulo 2048)
# ═══════════════════════════════════════════════════════════════════════

class OutOfBounds(Exception):
    pass


def bf_match(prog):
    stack, match = [], {}
    for k, ch in enumerate(prog):
        if ch == '[':
            stack.append(k)
        elif ch == ']':
            j = stack.pop()
            match[j], match[k] = k, j
    assert not stack
    return match


def bf_run(prog, cells, max_steps, width):
    """Reference interpreter.  Returns (cells, head, steps, tests) or None
    if it does not halt within max_steps.  `tests` counts loop tests."""
    match = bf_match(prog)
    cells = list(cells) + [0] * (width - len(cells))
    head = pc = steps = tests = 0
    while pc < len(prog):
        if steps >= max_steps:
            return None
        ch = prog[pc]
        if ch == '+':
            cells[head] = (cells[head] + 1) % MOD
        elif ch == '-':
            cells[head] = (cells[head] - 1) % MOD
        elif ch == '>':
            head += 1
        elif ch == '<':
            head -= 1
        elif ch == '[':
            tests += 1
            if cells[head] == 0:
                pc = match[pc]
        elif ch == ']':
            tests += 1
            if cells[head] != 0:
                pc = match[pc]
        if not 0 <= head < width:
            raise OutOfBounds
        pc += 1
        steps += 1
    return cells, head, steps, tests


# ═══════════════════════════════════════════════════════════════════════
#  The compiler
# ═══════════════════════════════════════════════════════════════════════

FLAG = '?P!'          # history cell under b  +=  [cell under a != 0]


def compile_bf(prog):
    """Brainfuck text -> fb1d program text (symbols)."""
    out = []
    for ch in prog:
        if ch in '+-':
            out.append(ch)
        elif ch == '>':
            out.append('<')
        elif ch == '<':
            out.append('>')
        elif ch == '[':
            out.append(FLAG + '%}(}')
        elif ch == ']':
            out.append(FLAG + ')P&}')
        else:
            raise ValueError(f'not a Brainfuck instruction: {ch!r}')
    return ''.join(out)


def load(prog, cells, width, history):
    """Build an fb1d machine: data | code | history."""
    code = fb1d.assemble(compile_bf(prog))
    m = fb1d.Machine(size=width + len(code) + history)
    m.tape[width:width + len(code)] = code
    m.invalidate()
    for k, v in enumerate(cells):
        m.poke(width - 1 - k, v)          # Brainfuck cell k
    ip = m.ips[0]
    ip.a = width - 1
    ip.b = width + len(code)
    ip.p = width
    m.code_end = width + len(code)
    return m


def run_compiled(prog, cells, width, history, max_steps=10**7):
    """Run the fb1d translation to the end of its code.  Returns
    (machine, steps, cells, head, history_used)."""
    m = load(prog, cells, width, history)
    ip = m.ips[0]
    steps = 0
    while ip.p != m.code_end:
        assert width <= ip.p < m.code_end, 'IP left the code'
        assert steps < max_steps
        m.step_all()
        steps += 1
    got = [m.peek(width - 1 - k) for k in range(width)]
    head = width - 1 - ip.a
    used = ip.b - m.code_end
    # the invariant: b rests on a zero, and all to its right is zero
    assert all(v == 0 for v in m.tape[ip.b:]), 'history invariant broken'
    return m, steps, got, head, used


def check(prog, cells, width=24, max_bf_steps=3000):
    """Compare the translation with the reference; then run it backward.
    Returns None if the Brainfuck program was unsuitable (ran off the
    tape or did not halt in time)."""
    try:
        ref = bf_run(prog, cells, max_bf_steps, width)
    except OutOfBounds:
        return None
    if ref is None:
        return None
    ref_cells, ref_head, bf_steps, tests = ref
    history = 2 * tests + 8
    m0 = load(prog, cells, width, history)
    start = m0.state()
    m, steps, got, head, used = run_compiled(prog, cells, width, history)
    assert got == ref_cells, f'{prog!r}: tape differs\n {got}\n {ref_cells}'
    assert head == ref_head, f'{prog!r}: head differs'
    assert used <= 2 * tests, (prog, used, tests)
    for _ in range(steps):
        m.step_back_all()
    assert m.state() == start, f'{prog!r}: reversal failed'
    return bf_steps, steps, tests, used


# ═══════════════════════════════════════════════════════════════════════
#  Tests
# ═══════════════════════════════════════════════════════════════════════

NAMED = [
    ('add',        '[->+<]',                          [3, 5],
     lambda c: c[1] == 8 and c[0] == 0),
    ('multiply',   '[->[->+>+<<]>>[-<<+>>]<<<]',      [6, 7],
     lambda c: c[2] == 42),
    ('scan right', '[>]+',                            [1, 1, 1, 1],
     lambda c: c[4] == 1),
    ('scan back',  '>>>>[<]>-',                       [0, 2, 2, 2, 2],
     lambda c: c[1] == 1),
    ('power of 2', '[->[->++<]>[-<+>]<<]',            [10, 1],
     lambda c: c[1] == 1024),
    ('a*b*c',      '[->[->[->>+>+<<<]>>[-<<+>>]<+<<]>>[-<<+>>]<<<]', [2, 3, 4],
     lambda c: c[5] == 24 and c[1] == 3 and c[2] == 4),
    ('never runs', '[+]>[[[+]]]>+',                   [0, 0, 0],
     lambda c: c[:3] == [0, 0, 1]),
    ('wraps',      '-[-]',                            [0],
     lambda c: c[0] == 0),
]


def test_named():
    print('── named Brainfuck programs ──')
    for name, prog, cells, ok in NAMED:
        res = check(prog, cells, width=16, max_bf_steps=10**6)
        assert res is not None, name
        bf_steps, steps, tests, used = res
        ref = bf_run(prog, cells, 10**6, 16)
        assert ok(ref[0]), (name, ref[0][:6])
        print(f'  {name:11s} {bf_steps:6d} Brainfuck steps, '
              f'{steps:6d} fb1d steps, {tests:5d} tests, '
              f'{used:5d} history cells')


def random_bf(rng, length, depth=0):
    out = []
    while len(out) < length:
        r = rng.random()
        if r < 0.22 and depth < 3 and length - len(out) >= 3:
            body = random_bf(rng, rng.randint(1, max(1, (length - len(out)) // 2)),
                             depth + 1)
            out.append('[' + body + ']')
        else:
            out.append(rng.choice('+-<>-->'))
    return ''.join(out)


def test_random(n_programs, seed=1964):
    print(f'── random Brainfuck programs ──')
    rng = random.Random(seed)
    done = tried = bf_total = fb_total = hist = 0
    looped = 0
    while done < n_programs:
        tried += 1
        prog = random_bf(rng, rng.randint(3, 28))
        cells = [rng.choice([0, 0, 1, 2, 3, 5]) for _ in range(8)]
        res = check(prog, cells, width=24, max_bf_steps=3000)
        if res is None:
            continue
        done += 1
        bf_total += res[0]
        fb_total += res[1]
        hist += res[3]
        looped += res[2] > 2
    print(f'  {done} programs that halt (of {tried} generated; {looped} '
          f'with loops that iterate): {bf_total} Brainfuck steps, '
          f'{fb_total} fb1d steps, {hist} history cells; every final tape '
          f'and head agrees, every run reverses exactly')


def show(prog, cells):
    code = compile_bf(prog)
    print(f'Brainfuck: {prog}')
    print(f'fb1d:      {code}')
    print('named:     ' + fb1d.disassemble(fb1d.assemble(code)))
    width = 12
    ref = bf_run(prog, cells, 10**6, width)
    m, steps, got, head, used = run_compiled(prog, cells, width, 2 * ref[3] + 8)
    print(f'start {cells}  ->  end {got[:max(len(cells), 4)]}, '
          f'{ref[2]} Brainfuck steps, {steps} fb1d steps')
    hist = [m.peek(m.code_end + k) for k in range(used)]
    print(f'history ({used} cells): ' + ''.join(str(v) for v in hist))


def main():
    args = sys.argv[1:]
    if '--show' in args:
        k = args.index('--show')
        prog = args[k + 1]
        cells = [int(x) for x in args[k + 2].split(',')] if len(args) > k + 2 else [3, 5]
        show(prog, cells)
        return
    test_named()
    test_random(150 if '--quick' in args else 1500)
    print('ALL BRAINFUCK-TO-FB1D TESTS PASSED')


if __name__ == '__main__':
    main()
