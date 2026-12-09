# Plan: porting the Wikivore to fb1d

*2026-09-07, renamed 2026-09-25; M1 done 2026-09-25, M2 done 2026-09-26,
M3 done 2026-10-12, M4 done 2026-10-13, M4c (the outward-facing pair on a
growing tape) done 2026-10-16.  Naming: the 8-bit bracket language
formerly called RBFF is now **fb1d8** (`fb1d8.py`, `fb1d8.html`); the
16-bit extension described here, formerly "RBFF-16", is **fb1d**
(`fb1d.py`).  The April 2026 1D simulator that used to be `fb1d.py` is
archived as `old-files/1d-and-before/fb1d-v0-extrail.py`.*

## Goal

A 1D self-maintaining agent with the same three ingredients as the fb2d
Wikivore: two gadgets that correct each other's code under bit-flip
noise, a metabolism that turns compressible fuel into the zeros the
corrections consume, and a hunger timer so it eats before it starves.
The host language must stay reversible and valid everywhere.

Plain fb1d8 (8-bit ASCII cells, two heads, one IP) cannot host this.  The
port is really two jobs: extend fb1d8 into 16-bit fb1d, then rewrite the
agent as nested-bracket code instead of 2D routing.  Most of the
extension is a straight transplant from `fb2d.py`.

## Part 1: fb1d, the language extension

Everything below already exists in fb2d and is reversible there; in 1D
the arguments carry over unchanged because none of it depends on
geometry.

### Cells

- 16-bit cells, systematic Hamming(16,11) SECDED, exactly fb2d's
  encoding (`DATA_MASK`, `hamming_encode`, `_CELL_TO_PAYLOAD_RAW` for
  instruction fetch and arithmetic; `_CELL_TO_PAYLOAD` with inline
  single-bit correction only for R/L/Y rotation operands, per fb2d
  v1.17).  Import the tables from `fb2d.py` rather than copying.
  Fetch must NOT Hamming-correct the instruction cell: the [11,6,4]
  opcode decoder already handles all 1- and 2-bit errors, and parity
  bits are for the repair program, not the physics.
- Opcodes are payload codewords from the same [11,6,4] code with
  nearest-codeword decoding: a 1-bit data flip still executes the right
  op, 2-bit flips decode to NOP.  Reuse fb2d's `OPCODE_PAYLOADS`
  numbering so the noise and MTTF tooling transfers.
- NOP filler payload 1017; boundary cell 0xFFFF, shown as `~`.

Why this matters more in 1D than in 2D: in ASCII, one bit flip turns
`[` (0x5B) into `{` (0x7B), which unbalances the whole block.  With the
opcode code a bracket needs 2 flips to become NOP and 3 to become
another op, same as fb2d's mirrors.

### Heads and ops

Per IP: `a`, `b`, `ix`, `p`.  All wrap modulo N.

| Group | Ops | Notes |
|---|---|---|
| fb1d8 core | `< > { } [ ]` | brackets test `tape[a] & DATA_MASK` (payload nonzero), like fb2d's mirrors |
| Payload arithmetic | `+ -` on `tape[a]` | fb2d's delta-p inc/dec: bijective on all 65536 values, parity fixed up |
| Raw XOR | `. ,` | full 16-bit `tape[b] ^= tape[a]` / `tape[a] ^= tape[b]`; this is fb2d's `x`, not fb2d's `.` |
| Interoceptor | `ix` moves (two ops), `m`, `I`, `V`, `j` | `tape[a] ^= tape[ix]`, `^= syndrome_5bit(tape[ix])`, `^= 1 << syndrome_4bit(tape[ix])`, `tape[ix] ^= tape[a]`; all XOR-shaped, self-inverse |
| Optional | `( )` brackets that test `tape[b]` | saves head shuffling; decide during M2 |

Dropped from fb2d: all mirrors, direction register, CL and EX heads,
`P Q K Z T G F f z r l R L Y : ;`, IX momentum ops `A B C D U O`.  In 1D
a sweep is a walk, and boundary detection is "step ix until the cell is
0xFFFF", testable with `m` into a zero scratch cell followed by `+` and
an IF-ZERO (payload 2047 wraps to 0), exactly fb2d's `m T : ? ; T m`
trick minus the bridge op.

### Guards

- Executing-byte guard: any write to `tape[p]` of the *writing* IP is a
  no-op.  Writes to another IP's `p` are allowed; reverse-order undo
  handles it (same as fb2d's cross-IP interference).
- Aliasing guards: `. ,` NOP when `a == b`; `m I` NOP when `a == ix`;
  `j` NOP when `ix == a`.
- Unmatched bracket is a no-op.  Matching is stack matching over the
  linear tape.  **Proposed tweak:** treat 0xFFFF boundary cells as
  matching barriers, so brackets never pair across a boundary.  This
  keeps a corrupted gadget from capturing its neighbour's brackets and
  costs nothing in reversibility (brackets do not write).  Decide in M1.

### Multi-IP

`step_all()` steps IPs round-robin; `step_back_all()` undoes in reverse
order.  Identical to fb2d.  Bracket matching is shared and recomputed
lazily; invalidate the cache only when a bracket byte is written.

### Noise and pools

`NoisePool` already returns `(row, col, bit)`; use row 0 and a column
range covering both code blocks, or give it a flat address range.
Rate stays "flips per 1M step_alls".  `WastePool` is not needed for the
agent (metabolism supplies zeros) but is handy for an immunity-only
milestone, so keep the hook.

### Deliverable

`fb1d.py`: simulator + `--test` (random-state bijectivity on 16-bit
cells, multi-IP round trips, opcode aliasing sweep like
`test_reversibility.py`).  Keep `fb1d8.py` as the didactic 8-bit
version.

## Part 2: tape layout

    | ~ | gadget A code | ~ | A stomach | A fuel ........ | ~ | gadget B code | ~ | B stomach | B fuel ........ | ~ |

- Each code block is balanced, so its internal matching is independent
  of everything outside it.  Boundaries around code blocks give the
  partner's `ix` walk its stop condition.
- Stomach: a handful of zero scratch cells at fixed offsets from the
  gadget's home position, reached by relative head moves.  Everything
  in the code is position-relative, as in the `fib` example.
- Fuel: the A/B/C/D payload rotation fb2d uses, so the free-food cheat
  ports unchanged.
- IP A runs block A and its `ix` walks block B; IP B the reverse.

## Part 3: the gadget program

Control flow is the real translation work.  fb2d's gadget is a route
through rows: probe, bypass row, correction rows, copy-over rows,
handler, metabolism rows, corridor.  In fb1d every one of those becomes
a nested block, and fb1d only has IF-ZERO natively.  Three idioms cover
it (all already exercised in `fb1d8.py` or trivially derived):

- **IF-ZERO** `[X]`: run `X` iff `tape[a] == 0`, `X` must return `a`
  and leave the tested cell unchanged.
- **IF-NONZERO** via a flag: `f = 0; [ f+=1 ]` sets `f` iff the cell is
  zero; then IF-ZERO on `f` is "if the cell was nonzero"; afterwards
  `[ f-=1 ]` uncomputes `f` provided the tested cell is still unchanged.
  This is why the probe result must be kept until after the branch.
- **FOR** for counted loops and **walk** (`[>>>>]`-style) for scans.

Sketch of one pass, one gadget (heads at home, stomach zero):

    outer: [ K += 1
      walk ix to partner block start (past boundary)
      scan: [ ... per cell:
          s ^= I(ix)                    probe: s = 5-bit syndrome of tape[ix]
          IF-NONZERO(s):                dirty path
              w ^= m(ix)                copy the cell in (w zero)
              w ^= V(ix)                apply correction mask locally
              j: tape[ix] ^= w ^ copy   write back (as fb2d: mask via j)
              deposit s into a fuel zero (two XORs), s now 0
              ate_flag toggle if needed
          IF-ZERO(s): bypass path
              hunger -= 1
              IF-ZERO(hunger): set eat flag; hunger ^= period copy
          uncompute flags
          ix += 1
        ] until tape[ix] is boundary (via m-into-scratch, +, test)
      walk ix back
      IF-NONZERO(eat flag): metabolism block, clear flag
    ]

Points to settle when writing it for real:

1. **Correction garbage.**  After `j` fixes the remote cell, `I(ix)`
   returns 0, so the probe result `s` cannot be uncomputed and must be
   dumped into a fuel zero.  Same cost as fb2d's PA deposit, roughly
   two zeros per correction.  This is the Landauer cost and is
   language-independent.
2. **2-bit copy-over.**  fb2d fetches the gadget's own copy of the
   corrupted cell.  In 1D that is `ix` walking to a fixed offset in the
   own block, one `m`, walk back, one `j`.  Defer to M5; single-bit
   correction first.
3. **Metabolism loop polarity.**  fb2d's compression is "advance while
   XOR gives zero, walk back on mismatch".  fb1d's `]` repeats on
   nonzero, the opposite polarity, so write it as a FOR over the bite
   size with an IF-NONZERO mismatch flag that ends the bite early, or
   keep the flag and let the FOR run out.  Reference cell in `b`,
   fuel walked by `a`; `,` does the XOR in place.
4. **Hunger counter.**  Countdown in a stomach cell, reset by XOR from a
   period constant (`hunger ^= period` when it hits zero), no corridor
   needed.
5. **Outer loop entry.**  Use the `K += 1` pattern (enter on zero, runs
   until K wraps) or the counter's start-inside trick.  For an
   immortal agent the wrap is irrelevant: K wrapping to 0 exits the
   loop and the IP falls into the stomach.  Prefer testing a constant
   1 cell like the counter does, with the start-at-`+` convention.

Estimated size: fb2d's correction gadget is 147 ops plus routing; the
fb1d version should land in the same range, with the routing rows
replaced by bracket nesting.  Metabolism plus hunger perhaps 60 to 100
ops.  Whole gadget under 300 cells; two gadgets plus stomach and fuel
comfortably under 1000 cells.

## Part 4: tooling

- **`fb1d.html`** (done with M2, 2026-09-28): a new workbench built on
  the `fb1d8.html` skeleton with its own JavaScript fb1d interpreter,
  checked against `fb1d.py` on 3021 table vectors and a full pass with
  a correction (exact heads, tape and reversal).  Cells show op char or
  payload, syndrome-nonzero cells are red, heads a/b/ix/IP, frame cells
  labelled M/s/g, hover inspector (raw, payload, Hamming diagnosis, op,
  segment, bracket partner and jump prediction for either family),
  click to edit or `^n` to flip a bit, "next cell" and "one pass",
  reversible noise over the partner block.  v0.9 (2026-10-12, M3): the
  interpreter runs several IPs as `fb1d.py` does (a round steps every
  IP in order, back undoes them in reverse), the "dual" example is the
  M3 pair, an IP box picks the IP that the status line, inspector,
  jump prediction, "one pass" and "next cell" follow (its heads are the
  filled dots, the other IP's hollow), and noise covers both code
  blocks.  Checked against `fb1d.py` on the dual tape: same four flips
  (one per block, one on IP1's executing cell, one on a wall), 4200
  rounds, identical tape and heads, exact reversal; the M2 example
  still matches too.  v0.10 (2026-10-13, M4): the `? ! % &` brackets,
  the "agent" example (food cells orange, stomach `s g r`), a "food"
  button for the conveyor cheat (back stops at the last refill), and
  per-IP counts of passes, eats, corrections and refills in the status
  line.  Checked against `fb1d.py` on the agent tape: three injected
  flips, free food on, 140 passes (1.0M rounds), identical tape-and-heads
  hash at every pass start, one refill each, and an eat pass reversed
  exactly.  v0.11 (2026-10-16): the per-IP b direction flag (`b_dir`,
  shown in the status line as "b walks left"), the op `U` (`bflip`), and
  `bdir=-1` in the blank example's heads field; checked against
  `fb1d.py` on a 40-step mirrored walk with `U` and on the agent tape
  (7300 rounds, three flips, 300 rounds reversed).  v0.12 (2026-10-16,
  M4c): the "outward" example, with a "grow" button (on by default) in
  place of "food"; the far end of A's side is drawn before address 0
  with negative addresses, and the status line gives the tape size, both
  sides' lengths and the growth count.  A "fold runs" option in the Tape
  panel folds each gadget's garbage trail (home cell to `L`) into one
  "garbage" cell with a count, the zeros ahead of `b` into one, and the
  food beyond the next two runs run by run, cells near a head always
  open; each fuel region is a block of its own so the code rows do not
  move as the folds change.  (Steve's observation while reviewing: the
  trail is mostly the constant 747, the frozen clean-pass trace of
  2 x 373 visits + 1, so it is as compressible as food; only the mask
  cells and markers of corrections carry information.)  Checked against
  `fb1d.py` on the
  outward tape: three flips, 120 passes (858k rounds, six growths, A's b
  wrapping past 0), identical tape, heads, size and seam at every pass
  start, and the whole run reversed exactly, growths included.
- **MTTF harness**: port `compare-agents-mttf.py` logic: run to failure
  under a given rate, classify opcode corruption vs zero starvation,
  report mean and spread.  Same units as fb2d so numbers compare
  directly, with the caveat that steps per pass differ.

## M1 status (done 2026-09-25) and decisions taken

`fb1d.py` implements Part 1.  `python3 fb1d.py --test` (~4 s) passes;
`--test --long` adds a 2M-round, 2-IP noisy round trip (603 flips,
every cell changed, 0 diffs after reversing; ~15 s, ~420 MB because
`NoisePool` caches every round's event).  Deliberately breaking any
guard, the barrier rule, or the `-` inverse makes the suite fail.

Decisions, so later milestones don't reopen them:

- **Opcode numbering.**  Each fb1d op uses the fb2d opcode number of the
  *same character* (`[` = 30, `+` = 15, `m` = 53, ...).  Semantics can
  differ from fb2d's op of that character: fb1d `.` and `,` are raw XOR.
  Codewords of fb2d-only ops are NOPs in fb1d, so 6144 of 65536 words
  are live ops.
- **ix moves are `A` (ix += 1) and `B` (ix -= 1)**, fb2d's IX
  advance/retreat codes.  This avoids a clash with the head named `a`.
- **Boundary barrier: adopted.**  A cell whose *raw payload* is 2047
  empties the bracket stack, so brackets never pair across a boundary.
  Raw payload rather than exact 0xFFFF, so a parity-bit flip on a
  boundary cell leaves it a barrier.  `Machine(barriers=False)` turns it
  off for MTTF comparisons in M3/M5.
- **Bracket test** is `tape[a] & DATA_MASK != 0`, as fb2d's mirrors.
- **`( )` brackets on `b`: not added.**  Revisit in M2 if head
  shuffling hurts.
- **Noise** reuses `pools.NoisePool` with one "row" and a flat column
  range; applied after each `step_all()`, undone first in
  `step_back_all()`, indexed by the round count (as `fb2d_server.py`).
- **Examples:** fb1d8's copy / counter / add / fib / fact run unchanged
  on fb1d (payloads mod 2048), reusing fb1d8's `FOR` / `ADD` macros.
- **Guards** are exactly the list in Part 1, and `I` / `V` share `m`'s
  `a == ix` guard.

## M2 status (done 2026-09-26, revised 2026-09-30) and decisions taken

`programs/fb1d-immunity-m2.py` builds and tests a 106-cell gadget that
corrects a static partner block (a copy of its own code, boundaries
included).  `python3 programs/fb1d-immunity-m2.py` (~14 s) passes:

- every (cell, bit) single-bit error in the partner block, 1728 cases,
  is corrected within one pass, with the stomach zero afterwards and
  the trail contiguous nonzero; 40 of them stepped back to the initial
  state exactly;
- two errors in one pass; 60 passes under 300 flips/1M noise (64 flips,
  19 single-bit errors corrected, 0 missed), 246k-round exact reversal.

Measured costs:

| Quantity | Value |
|---|---|
| Garbage per correction | 2 fuel cells (bumped mask, new marker 1), same as fb2d's EV + PA |
| Fuel per pass | 1 cell (the "moult" that resets the marker, see below) |
| Steps per cell visit | ~19 clean (`WORK` is 26 ops; a skipped block costs one step) |
| Steps per pass | 2L+3 visits, 4094 rounds at L = 106 |
| Code size | 106 cells; both sweeps carry a full `WORK`, so ~50% is duplicated |

The 2026-09-26 version (git history) had no `P`/`Q`; it carried the
marker and stomach together as a 3-cell frame `[M s g]` that moved
through the fuel, 131 cells and ~24 steps per visit.  The 2026-09-30
revision adds fb2d's `P`/`Q` to fb1d and lays the gadget out as fb2d
does: fixed stomach `[s g]` under `a`, head `b` roaming on the last
garbage cell `L`.  Same garbage per correction and per pass; fixed
addresses for anything M4 adds to the stomach.

Decisions:

- **`( )` brackets on `b`: added** (fb2d opcode numbers 34/35, own
  matching stack, barriers empty both stacks).  Not for head shuffling
  but for the merge: a block that tests `a` can move `b` to any cell
  without testing it, and vice versa.  `fb1d.py --test` covers them.
- **`P` / `Q` on `b`: added** (fb2d opcode numbers 27/28, payload
  arithmetic on `tape[b]`, executing-cell guard only).  This is what
  lets the stomach stay put: the clean-path trace becomes `P` on `b`'s
  cell, as fb2d's `P` on EX, instead of `a` incrementing a marker it
  has to stand next to.  fb1d now has 20 ops (7680 live words).
- **The merge needs a clean-path trace, as in fb2d.**  Exhaustive
  scratch searches over all `[ ]`/`( )` programs up to 9 ops, with the
  garbage trail modelled as a periodic pattern, found no way to bring
  the clean and dirty paths to the same frame-relative state when the
  clean path writes nothing.  The reason is that every block exits with
  its tested head on a zero cell, so the last conditional leaves both
  cases on cells of the same type.  fb2d pays this with `P` on the EX
  cell on the bypass path; fb1d pays the same way: `P` at both ends of
  `WORK`, so `L` (the last garbage cell, under `b`) gains 2 per clean
  cell.  Its zero-ness is the merge witness: a dirty cell leaves `b` on
  a fresh zero, `(+)` fires, and the closing `P` makes that cell the
  new `L = 1`.
- **`L` is bounded by a pass-end moult**, `}P`: `b` steps onto the next
  fresh cell, which becomes `L = 1`.  One fuel cell per pass; `L` stays
  in `[1, 4L_p+5]` and never wraps.  The alternative, `Q` during the
  rewind, fails when the correction happens on the first scanned cell
  (`L` lands on 0).
- **Fixed stomach, roaming `b`.**  `s` and `g` have fixed addresses;
  `b` roams right through the fuel as fb2d's EX, leaving 2 garbage
  cells per correction and 1 per pass.  All code is position-relative
  to the stomach.  The free-food cheat for M4 must refill *ahead* of
  `b`.
- **`WORK` runs in both sweep directions and before every boundary
  test**, so a data-bit flip on a `~` is repaired before it can
  misdirect `ix`.  Coverage is therefore fb2d-v3-style ping-pong (each
  cell visited twice per pass), not v4 rewind-loop; revisit in M3 if
  the MTTF comparison wants uniform gaps.  No opcode payload is one
  flip from 2047, so a false boundary cannot arise from one flip.
- **2-bit errors are miscorrected** (a 2-bit error has a nonzero
  syndrome, `V` then flips a third bit), exactly as fb2d before its
  copy-over row.  M5.
- **Not needed after all:** the "IF-NONZERO via flag" idiom is used
  once (`[>+<]` sets `g`), and its uncompute is the merge above; no
  `FOR` loops; no `WastePool`.

## M3 status (done 2026-10-12) and decisions taken

`programs/fb1d-immunity-m3.py` puts two copies of the M2 gadget on two
IPs, each `ix` scanning the other's `~ code ~` block.  The gadget code
did not change: it was already position-relative and already scanned a
block between two walls.  Layout:

    ~ [A code] ~ [sA gA] [LA] [A fuel ...] ~ [B code] ~ [sB gB] [LB] [B fuel ...]

`python3 programs/fb1d-immunity-m3.py` (~40 s) passes: 5 clean passes in
lockstep (4094 rounds each, as M2); every (block, cell, bit) single-bit
error, 3456 cases, repaired by the partner within one pass at 2 fuel
cells for the corrector and the moult only for the victim; 1-3 errors
in both blocks at once; errors injected mid-pass on the cell the partner
IP is executing and on its walls; 60 passes of 300/1M noise over both
blocks with no missed single-bit error and a 246k-round exact reversal.

Simulator changes for M3 (`fb1d.py` v0.5): `set_noise(..., blocks=)`
puts noise over several equal-length blocks (the two code blocks, with
the stomachs and fuel spared, as fb2d's harness spares the stomach and
waste rows); the bracket match table is cached incrementally (a sorted
list of bracket and barrier addresses), because the gadget's wall test
`m+` writes a barrier-class value into `s` four times per pass and the
full O(N) rebuild dominated once the tape carried thousands of fuel
cells.

**MTTF harness** `programs/fb1d-mttf.py` ports `compare-agents-mttf.py`:
structural failure (an IP or head out of its region, no pass start for
four clean passes, a dirty stomach, wrong `L` or `ix` at a pass start,
fuel exhausted), plus two diagnostics fb2d's harness does not have: the
first *persistent code damage* (a cell whose fetched op differs from the
original at two checks two passes apart, i.e. a miscorrected 2-bit
error) and the *coincidence* before a failure (a second flip on an
already-flipped cell within two passes).  Noise is drawn with geometric
gaps, so harness seeds do not reproduce REPL seeds.  Fuel is sized to
the round budget, since there is no metabolism yet.

Results, 10 seeds, 10M-round budget, noise over both code blocks (216
cells):

| flips per 1M rounds | mean rounds to failure | median | survived 10M | causes |
|---|---|---|---|---|
| 100 | 8.25M (censored) | 10M | 6/10 | 2 stomach_dirty, 2 ip_escaped |
| 200 | 5.23M | 4.23M | 2/10 | 4 stomach_dirty, 2 ip_escaped, 1 ix_escaped, 1 ix_not_home |
| 300 | 2.52M | 2.28M | 0/10 | 4 ip_escaped, 2 a_escaped, 2 stomach_dirty, 2 ix_escaped |

With a 50M-round budget at 100/1M (same seeds) the uncensored mean is
16.9M rounds, median 14.5M, 1 survivor, 2 of the 9 failures preceded by
persistent damage.

**Side by side with the fb2d narrow agent** (`--fb2d-narrow`, same
rates, seeds and 10M budget; fb2d's harness with free food, bite 15;
`programs/fb1d-mttf-results.csv`):

| flips per 1M rounds | fb1d M3 pair, mean (median) | fb2d narrow, mean (median) | ratio |
|---|---|---|---|
| 100 | 8.25M (10M), 6 survived | 8.92M (10M), 7 survived | 0.93 |
| 200 | 5.23M (4.23M), 2 survived | 6.31M (6.64M), 2 survived | 0.83 |
| 300 | 2.52M (2.28M), 0 survived | 2.66M (1.77M), 1 survived | 0.95 |

The rate is flips per 1M rounds over the whole noise region, as in
fb2d; the regions differ: 216 cells here (two `~ code ~` blocks)
against 1320 (code, handler, return, bypass, copy-over and metabolism
rows of both gadgets, columns 1..W-2).  So at equal system-wide rates
the two agents live about as long, while the 1D pair takes six times
the per-cell rate (0.46 vs 0.076 flips per 1M rounds per cell at 100).
Three caveats: fb2d's narrow agent corrects 2-bit errors (copy-over,
its M5 equivalent) and the fb1d pair does not; fb2d's agent also eats,
and some of its deaths may be metabolic (its causes were 18
ip_escaped, 2 stomach_dirty_cl); and a fb2d step moves one IP one cell
on a torus while a fb1d round is two bracket steps that may each
consult the whole tape.  The like-for-like number is the per-cell
rate, where the 1D pair's advantage comes from the gap between visits:
4094 rounds per pass over 108 cells with two visits each, against
fb2d's 86-step clean cycle per cell over a much larger scan area.

Findings:

- **Deaths come from 2-bit errors in a window, mostly transient, not
  from lasting miscorrection.**  Of the 22 failures in the 10M-budget
  runs, 19 were preceded within two passes by a second flip on a cell
  that already carried one: 13 pairs on two data bits, 6 on a data bit
  and a parity bit.  Two data flips make the cell fetch as NOP until
  the partner's `ix` reaches it (up to one pass, 4094 rounds), and a
  NOP'd bracket, `-`, `A`/`B` or `m` derails the pass before the repair
  arrives.  A data+parity pair still fetches the right op, but the
  gadget's `V` flips a third bit; after that the cell may fetch as NOP
  (or as a wrong op) for the pass until the next visit, where the odd
  overall parity makes `V` flip bit 0 and the cell settles on a wrong
  but valid codeword.  Only 3 of the 22 failures showed persistent
  damage first, and persistent damage was survived for millions of
  rounds twice (a NOP'd first `P` of the rest-WORK at A+3 ran 4.8M
  rounds).  Consequences for the plan: M5's copy-over prevents the
  data+parity deaths (about a third of them, more at low rates: 5 of 8
  at 100/1M in the 50M run) by correcting the 2-bit error instead of
  miscorrecting it, but not the data+data deaths, which only a shorter
  gap between visits (more gadgets, shorter blocks) can reduce.
  Back-of-envelope at 300/1M: per-cell rate 1.39e-6 per round, window
  about 3000 rounds, so one flip in 240 gets a partner; ~3000 flips per
  10M rounds; the first data-data pair is expected near 2M rounds.
  Observed mean 2.5M.
- **The wall rule made no difference.**  `--no-barriers` at 300/1M gives
  the identical ten failure rounds: brackets never had the chance to
  pair across a wall before the state was already broken.  The open
  question below (wider walls) is moot for M3's failure mode; revisit
  only if a later design survives long enough for wall flips to matter.
- **Rate scaling** is roughly linear in the rate (16.9M, 5.2M, 2.5M at
  100, 200, 300), as expected when the fatal event is a pair of flips
  within a window whose length does not depend on the rate.

The pair runs in the REPL (`load dual`), in the harness, and in the
browser workbench (`fb1d.html`, example "dual", see Part 4).

## M4 status (done 2026-10-13) and decisions taken

`programs/fb1d-agent-m4.py` is the M3 pair plus metabolism and hunger;
the op-by-op design and the reasons for each choice are in
`docs/fb1d-m4-metabolism-design.md`.  `python3 programs/fb1d-agent-m4.py`
(~2.5 min; `--quick` ~40 s) passes: 33 clean lockstep passes (7135
rounds each, 7331 with an eat; an eat every 15 passes; never fewer
than 14 zeros ahead of `b`; exact reversal of 236k rounds), an eat in
isolation, all 5984 (block, cell, bit) single-bit errors repaired by
the partner within a pass at 2 fuel cells, 7 corrections in one pass
survived and 8 not, errors on the partner's executing cell and walls,
200 passes at 300/1M and at 200/1M with free food (no missed single-bit
error, 86 and 60 eats, 12 and 8 refills), a 40-pass noisy run with
eats reversed exactly, and starvation without the cheat at the
predicted pass (76 = 30 zeros + 4 runs of 15 - 14).

Decisions:

- **Two new bracket families, `a1[ ]a1` (`? !`) and `b1[ ]b1`
  (`% &`)**, which enter on nonzero and repeat while zero.  The same
  reversibility argument as `[ ]` (skip condition at the opener equals
  the repeat condition at the closer), own matching stacks, barriers
  empty them, fb2d opcode numbers of the same characters.  fb1d has 24
  ops; `fb1d.py --test` covers them (exhaustive bijectivity, walks, the
  compress loop).  They were anticipated by the `a0[` naming.  Without
  them every walk over zeros needed a flag and a witness cell; with
  them a walk starts on a nonzero cell and stops on the next one.  `#`
  could not be an op because it starts a comment in program text.
- **Hunger is a lookahead, not a countdown.**  The pass end tests the
  cell `d` ahead of `b` (`}×d %+& {×d`): nonzero means fewer than `d`
  zeros remain.  A countdown would need a period constant and a reset
  XOR, but `,` pairs `a` with `b`, which is away in the fuel, and `m`
  pairs it with `ix`, which is away on the partner's wall; `+` × period
  costs `period` ops.  The lookahead has no constant and senses the
  reserve itself.  Cost `2d + 3` ops.
- **An eat zeroes one whole run of `K` cells and costs no fuel cell.**
  `b` walks to the first nonzero cell `F` (`%}&`), the run value goes
  into stomach cell `r` (`,`), `%}.&` zeroes `F+1..F+K-1` and stops on
  the next run's first cell `M` (restored with `.`), `%{&` walks back
  to `F`, `.` zeroes it, `}×K` lands on `M`, `%{&` walks back to `L`.
  The eat flag `g` is uncomputed from `r` (`?<->!`), and the moult
  `}.,P` dumps `r` into the moult cell, so the new `L` is `v+1` after an
  eat and `1` otherwise.  No witness cell: the "did I eat" bit rides on
  the moult cell a clean pass writes anyway.
- **Runs must be exactly `K` long.**  After `F` is zeroed, `b` stands
  on a zero amid zeros and no bracket walk can start there; `K`
  unconditional moves reach `M` because the run was `K` long.  The
  alternative, leaving `F` nonzero, plants a landmine for the
  correction path `}.,}`, which needs two fresh zeros and has no test.
  Merging the old zeros with the new ones by dumping `F`'s value behind
  `b` is impossible without recording how many old zeros there were
  (the reverse computation would need it); `F = M - K` records it for
  free.  So the food must be bite-regular, which fb2d's A/B/C/D food
  already is, and the free-food cheat keeps it so.
- **Safety margin.**  At every pass start at least `min(d, K) - 1 = 14`
  zeros lie ahead of `b`, so up to 7 corrections in one pass are safe
  and 8 are not (verified).  At 300/1M a gadget corrects about one error
  per pass (passes are 7135 rounds now), so 8 in one pass is a 1e-5
  event per pass.  Options in reserve: test hunger after each sweep
  (halves the window), or eat an extra run when a correction happened.
- **Free food is a conveyor.**  `b` only moves right, so fb2d's
  "replace the garbage behind EX with food" on a torus becomes: when
  fewer than `2K` food cells lie ahead of `b` at a pass start, shift
  `tape[b..hi]` down so `b`'s cell is the first fuel cell again, drop
  the garbage trail, and fill the freed tail with food continuing the
  rotation (completing a partial run first).  `a`, `ix`, the IP and
  the code do not move and the gadget is position-relative to `b`, so
  the shift is invisible to it.  Not reversible, as fb2d's cheat.
  Applied by the harness and the workbench at each IP's pass start,
  never by the gadget.
- **Sizes.**  185 code cells per gadget (M2's 106 + 79: `2d + K + 36`
  with `K = d = 15`), stomach 3 cells, a 150-cell fuel region (30 zeros
  + 8 runs) with the cheat; 682 cells for the pair.  A clean pass is
  7135 rounds (2L+3 = 373 WORK visits at ~19 rounds).

**MTTF** (`programs/fb1d-mttf.py`, now defaulting to the M4 agent with
free food; `--agent m3` for the old pair), 10 seeds, 10M-round budget,
noise over both `~ code ~` blocks (374 cells); `programs/fb1d-mttf-m4-food.csv`:

| flips per 1M rounds | mean rounds to failure | median | survived 10M | causes | eats, refills per trial |
|---|---|---|---|---|---|
| 100 | 9.13M (censored) | 10M | 9/10 | 1 stomach_dirty | 289, 40 |
| 200 | 5.88M | 5.77M | 3/10 | 3 stomach_dirty, 2 a_escaped, 1 b_escaped, 1 ip_escaped | 262, 36 |
| 300 | 2.84M | 2.13M | 0/10 | 7 stomach_dirty, 2 a_escaped, 1 cycle_timeout | 162, 22 |

Against the M3 pair at the same system-wide rates (8.25M, 5.23M, 2.52M
with a 216-cell region) the eating agent lives as long or slightly
longer, because the per-cell rate is 1.7 times lower while passes are
1.7 times longer, which cancel in the pair-of-flips-in-a-window model
(see the M3 findings).  Metabolism itself cost nothing measurable: no
failure was a starvation, and 17 of the 18 failures were preceded by a
second flip on an already-flipped cell (9 data-data, 8 data-parity),
the same mechanism as M3.  Of the 18, 11 ended as `stomach_dirty`,
9 of them with `r` nonzero: a damaged op in the pass end leaves the run
value in `r`, which is now the most sensitive part of the gadget
(the eat block is 31 ops on a path taken once per 15 passes, so a NOP'd
op there is only noticed when the gadget is hungry).

Without the cheat (`--no-free-food --fuel 150`, 200/1M,
`programs/fb1d-mttf-m4-nofood.csv`): all 10 trials starve at 387k ±
25k rounds, i.e. after eating all 8 runs, 54 passes and ~42
corrections per gadget (30 + 120 cells consumed), reported as
`stomach_dirty` because the "eat" of the wall leaves `0xFFFF` in `r`.
With a budget-sized region and no cheat the curve is the one above.
That is the milestone criterion: runs indefinitely with free food at
200/1M (3 of 10 survive 10M rounds, the rest die of 2-bit errors as
M3 does), starves without it.

## Open question: two IPs, exploration and reproduction on a line (2026-10-15)

Raised by Steve while reviewing the any-length-runs design: two IPs
cannot both explore an endless environment on a line, and if each took
one direction there would be no room for a third gadget, so what is
the 1D project for in the long run?  This section states what is true
today, what a line constrains, the layouts that could work, and the
decision to take before M5.  Nothing below is settled.

### What is true today

- **Neither agent explores.**  fb2d's EX roams one torus row of width
  W and never leaves it; fb1d's `b` roams the fuel region between its
  own stomach and the next wall.  In both, food appears by the
  free-food cheat, which overwrites garbage with fresh food.  The cheat
  is the one irreversible step in either simulation; it is where the
  environment's entropy is exported, and any open environment on a
  finite tape or torus needs such a sink somewhere.  fb1d is therefore
  not worse than fb2d here; both agents live in a box of their own
  width.
- **The box is per gadget.**  Layout today:
  `~ A ~ [sA gA rA] LA fuelA→ ~ B ~ [sB gB rB] LB fuelB→`.  A's food is
  bounded by B's leading wall, B's by the end of the tape.  Each
  gadget's trail grows rightward from its stomach; the invariant
  "everything behind `b` is nonzero, zeros ahead, then food" is what
  every walk in WORK and the eat relies on.
- **What a head can cross.**  `b1[ b> ]b1` walks from a nonzero cell to
  the next nonzero cell; `b0[ b> ]b0` from a zero to the next zero.  So
  a head can traverse any tape by alternating the two walks, at any
  distance, with no count; what it cannot do is write on the way and
  keep the trail invariant, and it cannot stop at a cell it has no
  local test for (a code block looks like a run of nonzero cells).
  The any-length eat (design doc, "check before every consumption") is
  distance-agnostic: it walks to the first nonzero cell wherever that
  is, and leaves its garbage at the front of what it ate.  It does not
  assume the food is near, and it does not care which side of the
  stomach the fuel lies on.

### What a line constrains

- Two gadgets that eat in the same direction past each other would put
  one head's garbage in the other's path; the per-head trail invariant
  does not survive a second writer in the same region.  Facing them
  outward (`←fuelA sA ~ A ~ ~ B ~ sB fuelB→`) gives each an unbounded
  side, and the two IPs still correct each other's blocks across the
  middle, but it uses up both directions: a third gadget has nowhere
  to face.  A chain `A fuelA B fuelB C fuelC` keeps the mutual
  correction (A↔B, B↔C) and gives every gadget a pocket, but every
  pocket is bounded by the next gadget and the environment cannot flow
  in.  On a torus the two outward-facing regions are one region met
  from both ends, which is the fb2d EX row again.
- In 2D the same question exists and is unsolved; the torus just has
  more rooms (rows) in which to postpone it.  Neither project has an
  agent that leaves home.

### Layouts that could work

1. **A train.**  Gadgets move.  A gadget eats the food ahead of it into
   zeros, copies its code (and stomach) forward into those zeros, and
   abandons the old copy, which becomes trail.  Then "the fuel pocket
   ahead" is the environment itself, every gadget faces the same way,
   a line of gadgets is a train each eating what the one in front
   left, and reproduction is the same operation as moving: copy
   forward without abandoning the original.  Copying in fb1d can only
   XOR into zero cells (`docs/fb1d8_notes.md`, caveats), and the eat
   is precisely what makes zero cells, so metabolism and replication
   are one resource loop.  The pair's mutual correction has to survive
   a move: A copies itself past B, then B past A, or the pair copies
   as a unit.  This is the natural 1D ecology and it is a big
   milestone, not an M5 tweak.
2. **Organs.**  Keep the gadgets fixed and separate the roles: one
   metabolism IP that faces the open side and produces zeros, and
   correction IPs that consume them.  Zeros have positions, so sharing
   them means moving them (swap chains or a shared trail with one
   writer), which is what the per-head trail avoids.  Cheaper than a
   train, but it does not give reproduction and it only moves the box
   boundary outward by one gadget.
3. **Accept the box.**  fb1d's job is the mechanisms (correction,
   metabolism, hunger, the reversibility arguments, the workbench) in
   the simplest geometry, measured against fb2d; ecology and
   reproduction are taken up in 2D, or in 1D as a new project with the
   train model from the start.  Everything built so far keeps its
   value under this reading.

### The decision to take before M5

Whether fb1d continues as (3), the mechanisms project with a box
environment, or turns toward (1), the train.  Points that bear on it:

- (1) changes what the agent is: a gadget that eats forward and copies
  forward has no fixed home, so "position-relative to the stomach"
  becomes "position-relative to the copy", and the 2-bit copy-over
  (M5) would read from a partner that is itself moving.
- The immune pair is the unit that would have to reproduce; copying
  one gadget's 220 cells into zeros ahead costs 220 zeros, i.e. about
  220 cells of eaten food, plus the walk to carry each cell (there is
  no block copy; each cell is `a^=b`-style moved with both heads
  present, as the `copy` example does).  The cost is large but it is
  the same resource the eat already produces, so the accounting is
  natural.
- Under (3) the any-length eat is still worth building: it removes the
  one food convention (fixed K) that does not fit learned
  compressions, and it is distance-agnostic, so it is the right eat
  under (1) as well.  The free-food cheat stays a cheat under every
  reading until something moves.
- fb1d's advantages over fb2d for the ecology question: the geometry is
  trivial (two directions), copying is a single idiom, and the
  workbench can show a whole train on one screen.  Its disadvantage is
  the one raised: two directions is all there is, so a population is a
  train or nothing.

Until this is decided, M5 (2-bit copy-over) is still the next
mechanism and is independent of the choice.  The metabolism rework is
designed (design doc, 2026-10-15) and paused by Steve's choice pending
this question; building it is a day's work when wanted.

### Decision (2026-10-16): the box for M4b and M5; the train is closed; the forager is the road beyond

Worked through in a design session (no code written; the checks below
were run in scratch scripts against `fb1d.py` and the M3 pair).

**What was checked.**

1. **A trail cannot be executed.**  The M3 pair under 300/1M noise for
   600k rounds left A with a 315-cell trail of which 14 cells fetch as
   live ops (`I`, `B`, `j`, `{`, and 4 brackets `!` `&`).  The source
   is the trace: a moult cell frozen by a correction holds an odd
   payload up to `4L+7`, and 19 of those 216 values are ops.  The 16
   bumped-mask cells, the `1` markers and the clean-pass moult value
   (431 at this `L`) are all NOP.  (Aside: food payloads 189 and 250
   fetch as `A` and `B` in fb1d, so an eaten zone is not safe to
   execute either.)  So an IP cannot walk over a trail, and a bracket
   pair cannot span one (about one trail cell in a hundred is a bracket,
   and a barrier in the span would empty the stack).
2. **Every way of moving puts the trail between the IP and its copy.**
   A copy is XOR into zeros, one cell per step with both heads present
   (`[.>}]` with `a`/`b`, or `[>Am]` with `a` on the destination and
   `ix` on the source), so it needs about `L+6` zeros in one piece, and
   the only zeros a gadget has are ahead of `b`, beyond its trail.  The
   IP reaches the copy either by walking (every cell between executes)
   or by a bracket pair spanning the gap; both cross the trail.
   Layouts tried and why they fail: copy ahead of `b` (the IP walks the
   trail); a bracket chain `%`…`&` from the old block to the new (trail
   brackets and the walls break it); `b` eating backward with the block
   moving forward (the IP crosses only zeros, but the zeros the erase
   returns land where `b` cannot use them, and the block can only move
   into zeros that already exist, which is the infinite-zero cheat);
   a reserve of zeros kept between the stomach and the trail (used up
   by one move; the new block has none).  A move that erases the old
   copy is otherwise zero-neutral (the `L+6` zeros reappear behind), a
   nice accounting that does not help.
3. **A non-counting trace was not found.**  The hazard would vanish if
   `L` never counted.  But the dirty path's new `L` is born from a
   fresh zero by the same closing write (`P`) that the clean path also
   executes, so the clean path's `L` drifts by one per visit unless a
   clean-only `Q` undoes it, and then the merge `(+)` sees `L-1`, which
   must stay nonzero while the birth value is 1; the upward variant
   (`P` clean-only, `Q` closing) is born at 2047 and wraps to 0 on the
   next visit.  Several orderings were tried and all break at the merge
   witness or at the wrap.  Not a proof; recorded so it is not retried
   blindly.  If someone finds one, the train question reopens.
4. **Heads cross trails, IPs do not.**  `(})` from a zero crosses a
   nonzero stretch and stops on the next zero; `%}&` from a nonzero
   crosses a zero stretch.  From inside a stretch of its own type a walk
   moves exactly one cell (checked), so the sentence above, "a head can
   traverse any tape by alternating the two walks", overstates it: a
   head needs a cell of the opposite type at a known offset to start
   from.  `b` can cross its own trail from the zero next to `L` or from
   `r`; this is what makes the forager below possible.
5. **Moving is not reproducing.**  fb1d and fb2d have a fixed number of
   IPs; no op creates one, and a copy without an IP is dead code.
   Reproduction in either language means recruiting an idle IP seeded
   by the harness: a "cage", an IP bouncing between a `[` and a `]` on
   a nonzero cell, with its heads parked at fixed offsets and its `ix`
   on a wall-valued cell so the child can find its partner by a
   wall-to-wall walk.  A parent copies itself around the cage and zeroes
   the cage cell; the child's IP wakes inside the copy.  No IP crosses
   garbage, so this is open where moving is closed.  It needs the copy
   machinery, an eat that survives short nonzero runs (a cage is one),
   and the gadget's long distances as data constants driven by a FOR
   rather than unrolled `}×d` (a lookahead of `L` cells would double the
   code).
6. **The train is a 2D idea.**  fb2d's torus has NOP lanes that route
   the IP around garbage (column 3 today), so a moving agent is
   mechanically possible there and not here; but the torus is finite,
   so the free-food cheat stays.  fb1d's own advantage is the opposite:
   a tape that grows with seeded food as a deterministic function of
   the address is reversible and needs no cheat, which only pays off for
   a gadget that reaches arbitrarily far.

**The decision** (settled in discussion with Steve the same day).

- **Finish the 1D agent on the opposite-facing pair.**  Layout:

      food ← zeros garbage L0 | sA gA rA | ~A~ ~B~ | sB gB rB | L0 garbage zeros → food

  Both ends of the tape are open, the harness extends the tape with
  seeded food at both ends (a function of the address, so reversible),
  and the conveyor cheat is retired.  The stomachs keep the same cell
  order, so `a`'s moves are identical in both gadgets (`a` is relative
  to the stomach, not to the code, so the stomach may sit on either
  side of the block); both `ix` still scan the neighbour rightward from
  its leading wall, as in M3; only `b` walks the other way.  For that,
  `{` and `}` become relative to a per-IP direction flag set at build
  time (fb2d's `ix_dir` idea; a `U` op flips it if a program ever
  needs to), so the two gadgets run cell-for-cell identical code and
  M5's copy-over, which repairs a 2-bit error from the gadget's own
  copy of the cell, needs no mirror map.  M4b (any-length runs) and M5
  (copy-over) are built on this layout.  M4b's abandoned zeros in the
  trail stay harmless, since nothing executes or walks the trail.
  (Built the same day as M4c; see the M4c status below.)
- **Moving gadgets are closed** (point 1) unless someone finds a
  non-counting trace (point 3) or forks the language so that garbage
  fetches as NOP (a data-flag bit: payload bit 1024 set means NOP;
  halves the opcode space and renumbers the ops).
- **Reproduction and natural selection go to fb2d.**  Recruiting an
  idle IP would work mechanically (point 5), but on a line a child can
  only be placed at an end, which boxes in its parent, so a 1D family
  is a chain fed from its two ends: a queue, not a population, and
  selection needs room for variation to be tried in parallel.  The gate
  in fb2d is head capture: no op lets code find its own heads relative
  to the IP, so a copy cannot set itself up for an IP that wanders in.
  Roads (a lane of `EEEE` keeps one head in lockstep with the IP) plus
  head-load ops in the style of `G` for the other heads would close
  it.  Design that first; copying, lanes and partner-finding come after.
- **The 1D ecology experiment is the reversible soup (M6).**  Arcas et
  al.'s primordial-soup protocol (`docs/computational-life-notes.md`)
  on fb1d: pairs of random segments, one harness IP per pair with its
  heads reset to the segment start each epoch as in BFF (so the
  fixed-IP problem does not arise), self-modification and noise.  The
  twist: an XOR copy can only go into zeros, so the soup needs a zero
  reservoir to start, and the same five-cell copy loop `[.>}]` run
  against an identical copy erases it back to zeros, so replication
  and metabolism are the same instructions.  The question is whether
  they arise together from noise.  The forager and recruitment designs
  worked out in this session are dropped (kept in the session's
  hand-over note, not in the plan).

## M4c status (done 2026-10-16) and decisions taken

`programs/fb1d-agent-m4c.py` is the M4 agent on the layout of the
decision above: the same 185-cell program in both gadgets, facing away
from each other, on a tape that grows with seeded food at both ends.

    food <- zeros garbage L0 | sA gA rA | ~A~ ~B~ | sB gB rB | L0 garbage zeros -> food
                               ^aA        ^ixB ^ixA           ^aB

Nothing in the gadget code changed.  A's stomach keeps the order
`s g r` and sits left of A's code (head `a` only ever moves within the
stomach), both `ix` scan the partner rightward from its leading wall as
in M3, and A's `b` walks left because IP A is built with `b_dir = -1`.

Simulator and tooling changes (`fb1d.py` v0.7, `fb1d.html` v0.11 and
v0.12, `docs/isa.md` gains an fb1d op table):

- **A per-IP b direction flag.**  `{` moves `b` by `-b_dir` and `}` by
  `+b_dir`; the op `U` (fb2d's opcode 59, readable name `bflip`) flips
  the flag and is its own inverse.  `a` and `ix` moves are not
  affected.  The flag is part of the state (`IP.tup()`, `state()`), the
  exhaustive bijectivity test runs every placement with both values,
  and a new test checks that a program of walks, tests, `P`/`Q` and
  XORs run with `b_dir = -1` on the mirror image of its data lands `b`
  on the mirror cell with the data mirrored, and reverses exactly.
  fb1d has 25 ops.  The REPL shows `(b_dir -1)` after `b`, `head I
  b_dir -1` sets it, `addip` takes it as a fifth argument.
- **A growing tape instead of the conveyor.**  Each side's fuel is the
  same sequence as in M4 as a function of the distance `d` from `L0`
  (`zeros` zeros, then runs of `K` cells cycling 189, 250, 380, 639), so
  fresh cells are determined by their address.  Heads wrap, so "left
  of address 0" is the top of the tape; a permanent `~` wall there (the
  seam) has B's side ending just below it and A's far cells just above
  it in reverse order, and both ends grow at that one place:
  `Machine.insert(at, cells)` splices cells in and moves every head at
  or past the splice with its cell; `remove` is its inverse.  At each
  IP's pass start the harness and the workbench call `grow()`: when
  fewer than `3K = 45` cells lie between that gadget's `b` and the end
  of its side, `4K = 60` cells (one rotation) are added there.  Growths
  are logged by round and `ungrow()` before a step back shrinks the tape
  to exactly what it was, so the whole run is reversible, which the
  conveyor never was.  The conveyor is kept for comparison on the M4
  layout (`fb1d-mttf.py --agent m4`; the "food" button of the workbench's
  "agent" example).
- **Why the margin is 3K and not the 2K first planned.**  At a pass
  start `b` may have up to `d + K - 1 = 29` zeros ahead; the pass can
  consume 14 of them before the hunger test and then eat the first run
  beyond, so the eaten run can start 29 cells past `b`'s pass-start
  position, and the compress loop needs the run after it to exist (it
  stops on the first cell that differs).  With 2K the test suite caught
  B eating across the seam into A's far run, which happened to carry the
  same value; the wall now stops that in any case, and 3K keeps one run
  in hand.
- **The workbench draws the ring unrolled**: A's far cells come before
  address 0 with negative addresses, so the tape visibly grows at both
  ends.  The inspector gives the real index too.

`python3 programs/fb1d-agent-m4c.py` (~2 min; `--quick` ~40 s) passes
M4's list on the new layout: 33 clean lockstep passes (7135 rounds,
7331 with an eat, an eat every 15 passes on both sides, never fewer
than 14 zeros ahead, 236k rounds reversed), an eat in isolation on both
sides, 110 clean passes with two growths per side and A's `b` wrapped
past address 0 (786k rounds reversed exactly, tape back to 563 cells),
all 5984 (block, cell, bit) single-bit errors repaired by the partner
within a pass at 2 fuel cells, 7 corrections in one pass survived and 8
not, errors on the partner's executing cell and walls for both IPs, 200
passes at 300/1M and at 200/1M with the growing tape (no missed
single-bit error; 86 and 60 eats; 1320 and 900 cells of growth), a
40-pass noisy run with eats and growth on both sides reversed exactly,
and starvation without growth at the predicted pass (76).

**MTTF** (`programs/fb1d-mttf.py`, now defaulting to M4c with the
growing tape; `--agent m4` for the conveyor, `--agent m3`), 10 seeds,
10M-round budget, noise over both `~ code ~` blocks (374 cells);
`programs/fb1d-mttf-m4c.csv`:

| flips per 1M rounds | mean rounds to failure | median | survived 10M | causes | eats, growths per trial |
|---|---|---|---|---|---|
| 100 | 9.13M (censored) | 10M | 9/10 | 1 stomach_dirty | 289, 72 |
| 200 | 5.88M | 5.77M | 3/10 | 4 stomach_dirty, 2 a_escaped, 1 ip_escaped | 262, 65 |
| 300 | 2.84M | 2.13M | 0/10 | 6 stomach_dirty, 2 b_escaped, 1 ip_escaped, 1 cycle_timeout | 162, 40 |

The means are M4's to three digits (9.13M, 5.88M, 2.84M), and seed by
seed 24 of the 30 trials fail at the identical round with the identical
cause; the other six differ by at most one pass in round, or only in
which invariant the harness saw break first.  This is by construction:
the gadget code, the noise over it and the pass timing are the same,
and neither the conveyor nor the growing tape is visible to the gadget,
so the two runs are the same computation until the agent is already
broken, and only then does the geometry (where a lost `b` or `a` ends
up) differ.  The layout change therefore costs nothing and removes the
one irreversible step the simulation had.  As in M4, 17 of the 18
failures were preceded within two passes by a second flip on an
already-flipped cell (9 data-data).

Without growth (`--no-grow --fuel 90`, 200/1M,
`programs/fb1d-mttf-m4c-nogrow.csv`): all 10 trials die at 227k ± 28k
rounds after eating all 4 runs on both sides (8 eats, 52 to 74 passes),
reported as `b_escaped` (the walk to the food passes the wall into the
other side) or `zero_starved`.  With the tape growing, the agent runs
as long as its code lasts: 3 of 10 survive 10M rounds at 200/1M and
the rest die of 2-bit errors as M3 and M4 do.

Next on this layout: M4b (runs of any length, design in
`docs/fb1d-m4-metabolism-design.md`; done, below), then M5 (copy-over).

## M4b status (done 2026-11-26) and decisions taken

`programs/fb1d-agent-m4b.py` is the M4c pair eating food runs of any
length `k >= 4`, built op for op from the settled design in
`docs/fb1d-m4-metabolism-design.md` ("Next: runs of any length"): a
check block before every move of `b` onto a fresh cell, instead of M4's
hunger lookahead, pass-end eat, unflag and dump moult.  The layout, the
`b_dir` flag, the seam and the growing tape are M4c's (imported).

    CHK  (a on g = 0, b on L != 0, r = 0)                       27 ops
      }  %+&  {          g = 1 iff tape[L+1] != 0
      ? > %}& , %}.& . %{& , } < !
                         eat iff g: a to r, b to F (the first food cell),
                         r = v, F+1..M-1 to zeros (M, the next run's first
                         cell, holds w ^ v != 0 and is restored), back to
                         F, r = 0, b to F+1, a to g
      (-)  P             g -= 1 iff b is on a zero (iff we ate); F+1 += 1
                         is the new L = 1 (else L += 1)
    CHK2: the same with `}} %+& {{`                              29 ops

M2's dirty block becomes `[ <IVj+ > CHK2 < }.,} > ]` (three copies:
rest, scan, rewind) and the pass end `> CHK < }P`.  228 code cells per
gadget (the design's 220 plus the `>`/`<` pairs that park `a` on `g`
around each check; M4: 185), clean pass 8738 rounds (M4: 7135).  An eat
leaves `F = v` and `F+1 = 1` in the trail and `k - 2` zeros ahead, so
`k >= 4`; `L = 1` at every pass start; there is no limit on corrections
per pass other than the food on the tape.

Decisions taken:

- **Food sequence.**  Runs of random length uniform in 4..12, values
  189/250/380/639 with each run stepping 1, 2 or 3 places on from its
  neighbour (so neighbours always differ), no separators.  Lengths and
  steps come from a 32-bit LCG seeded once per tape (`Food` class,
  extended lazily), so every fuel cell is a fixed function of its
  distance from `L0` and growth stays reversible as in M4c.  The same
  sequence on both sides, and the same LCG in `fb1d.html`, so the
  workbench tape is the Python tape cell for cell (checked: 200 cells,
  the layout, the op addresses, the first eat at pass 31).
- **Counting eats and corrections.**  `L` is always 1, so M4's "L =
  food + 1" count is gone, and `b`'s advance no longer separates
  corrections from eats (an eat moves `b` by 2 or 3).  Instead
  `mark_ops(lay)` gives, per gadget, the address of the first op of
  each eat block (the `>` after a `?`) and of each dirty block (the `<`
  after its `[`); the IP fetches it exactly once per eat / correction.
  The test runner, the MTTF harness (`--agent m4b`) and the workbench
  count there.
- **Growth margin stays 45 / 60.**  A pass advances `b` by 1, plus 2
  per correction, plus 2 or 3 per eat, and the compress loop needs the
  cell after the eaten run (at most 12 long) to exist; 45 cells in hand
  covers a pass with a dozen corrections.  (A pass with 60 corrections
  is tested with a long initial region instead.)
- **Separate file, not an option of the M4c builder**: the program,
  the food and the counting differ; what is shared (layout, `b_pos`,
  `fuel_index`) is imported from the M4c module.

`python3 programs/fb1d-agent-m4b.py` (~4 min; `--quick` ~1 min) passes:
layout (both sides mirror images, runs 4..12 with neighbours differing,
3 correction and 4 eat blocks found per gadget); 60 clean lockstep
passes (8738 rounds, 8814 with an eat; the first eat after the 30 zeros
and then one whenever the moult's cell would be food, `b` advancing 1
per pass and 3 on an eat with the trail ending `[v, 1, 1]`; 524k rounds
reversed exactly); an eat in isolation on both sides (12-cell run:
trail `[189, 1, 1]`, 9 zeros ahead, the next run intact); runs of
exactly 4 survive a correction's eat and 40 clean passes (an eat every
other pass), runs of 3 and of 2 break on a correction's eat as the
design predicts; 110 clean passes with two growths per side and A's `b`
wrapped past address 0 (962k rounds reversed exactly, tape back to 649
cells); all 7360 (block, cell, bit) single-bit errors repaired by the
partner within a pass at 2 fuel cells; 20 and 60 single-bit errors in
B's block at once with no zeros ahead of A's `b`, all corrected in one
pass (8 and 24 eats; `b` 60 and 180 cells out) with A at rest; errors
on the partner's executing cell and walls for both IPs; 200 passes at
300/1M and at 200/1M with the growing tape (519 and 330 corrections, 251
and 185 eats, no missed single-bit error, the tape grown to 2629 and
2089 cells); a 40-pass noisy run with eats and growth reversed exactly;
starvation without growth at the predicted pass (74 on a 90-cell side:
30 zeros + 8 whole runs, each costing its `F` and `F+1`).

**MTTF** (`programs/fb1d-mttf.py --agent m4b`, 10 seeds, 10M-round
budget, noise over both `~ code ~` blocks, now 460 cells;
`programs/fb1d-mttf-m4b.csv`, 2026-11-26):

| flips per 1M rounds | mean rounds to failure | median | survived 10M | causes | corrections, eats, growths per trial |
|---|---|---|---|---|---|
| 100 | 9.43M (censored) | 10M | 7/10 | 2 a_escaped, 1 b_escaped | 950, 730, 92 |
| 200 | 7.12M | 8.69M | 4/10 | 2 stomach_dirty, 2 b_escaped, 1 L_wrong, 1 zero_starved | 1449, 798, 104 |
| 300 | 3.65M | 3.99M | 1/10 | 4 b_escaped, 3 stomach_dirty, 1 a_escaped, 1 ip_escaped | 1141, 590, 70 |

Against M4c (9.13M / 5.88M / 2.84M, 9 / 3 / 0 survivors) the means are
3%, 21% and 29% longer, but with standard deviations of 1M, 3.4M and
3.2M over 10 seeds the difference is within noise, and it is the one
expected from the geometry rather than from the metabolism: the rate is
flips per 1M rounds over the whole noise region, so the 23% larger
region (460 vs 374 cells) means a 19% lower rate per cell, while the
22% longer pass (8738 vs 7135 rounds) leaves a flipped cell exposed
for proportionally longer before its repair.  The fatal event is still
a second flip on an already-flipped cell before the partner reaches it:
all 18 failures were preceded by one within two passes (11 data-data),
8 of them by persistent code damage, as in M3, M4 and M4c.  The
metabolism itself never failed: no trial died of food (the one
`zero_starved` at 200/1M follows persistent damage of A's code at
4.35M, the broken gadget then ate its side to the end), and the agent
ran 10M rounds at 200/1M in 4 of 10 trials on the growing tape, 2151 /
1619 / 828 passes per trial with 730 / 798 / 590 eats.  The 1D agent
now eats food of any shape above three cells; what still kills it is
the 2-bit error, which is M5's business.

Tooling: `fb1d.py` gains `load m4b`; `fb1d.html` v0.13 gains the
"anylength" example (buildOutward now takes the program, the food
function and the counting marks as options, so the growing tape, the
negative-address drawing and "fold runs" are shared with "outward").

## M6 status (done 2026-12-05) and decisions taken

`programs/soup/` runs Agüera y Arcas et al.'s primordial-soup protocol
on fb1d8 (and, as a pilot, on 16-bit fb1d), with a zero reservoir, in
C++ at 2^16 programs; results in `docs/fb1d-soup-results.md`, the map
it followed in `docs/fb1d-soup-feasibility.md`.  M5 (2-bit copy-over)
was skipped in favour of M6 by decision of 2026-12-05.

What was built: `fb1d8_core.h` (fb1d8's step and deductive step-back
in C++, checked state for state against `fb1d8.py`), the cubff language
file `cubff/fb1d8_noheads.cu` (the authors' code, git-ignored under
`external/cubff`, built single-threaded without libomp), and the engine
`fb1d8_soup.cc` with two protocols: `cubff` (the authors' protocol bit
for bit, checked byte for byte against cubff's own logs) and
`reversible` (per-program heads, an idle-counting p, XOR noise from the
same random stream, so an epoch is a bijection; `--reverse-check` runs
epochs forward and back and compares, exact).  A zero-partner detector
(program + 64 zeros -> two copies) replaces cubff's random-partner
self-replication test, which XOR copiers cannot pass.  `--lang bff`
runs cubff's BFF in the same engine for the controls.

What was found (details and plots in the results doc):

- BFF baseline reproduces: 2 of 8 seeds at 2^16 make the transition
  within 16k epochs (the paper: about 40% at 2^17).
- fb1d8 from a uniform random soup, both protocols, 16k epochs: no
  transition, high-order entropy flat at zero, no replicator ever
  detected, as the information argument said.
- With a zero reservoir (z = 0.1 .. 0.75, programs all zero), still no
  replicator phase: the zeros are consumed by junk interactions, the
  all-zero programs are halved within 4 to 12 epochs and the zero
  fraction decays towards the uniform value, faster under the
  reversible protocol (its heads are not reset, so it stirs more).
  "The junk unwinds the clock before anything can use it."
- Seeded with a hand-built fb1d8 replicator (`0[}}>][.<{]<<`, 11
  symbols; the shortest exact replicator found by exhaustive search is
  longer than 8 symbols, mirror copiers appear at 6) at 1% of the soup
  with z = 0.5: the replicators die out by epoch 30-100 (cubff) or
  150-350 (reversible), with one transient rise to 7% at z = 0.75.  The
  BFF control seeded the same way takes over the soup (80-90% copiers
  by epoch 1024).  A copier needs a zero partner AND must survive the
  junk partners, and fb1d8's XOR copy loop survives a random partner
  half the time where BFF's overwrite survives always.
- 16-bit fb1d pilot (2^12 programs, Python): the same picture.

Decision: the reversible soup does not produce a replicator phase from
noise, with or without a zero reservoir, and the bound of the
feasibility doc is loose in practice because the zero supply is eaten
by junk long before replicators could use it.  The question the soup
can still answer is what a replicator with a *selective* zero supply
would need (a detector of zero partners inside the program, or
partners chosen by content), which is a design question for fb2d's
reproduction work, not for the 1D soup.  M6 is closed as an
experiment; the engine stays as tooling.

## Recommended model and effort per stage

Written 2026-09-25 as budget guidance: spend on the strongest model
where the hard part is inventing reversible control flow, and use
cheaper models where a strong test suite catches mistakes.

| Stage | Why | Model | Effort |
|---|---|---|---|
| M1 `fb1d.py` core | transplant, test-checked | Opus 5.5 | high (done) |
| M2 single gadget | novel bracket-nested reversible gadget, uncompute bookkeeping | Fable 5.1 | high (done) |
| M3 dual gadgets | cross-IP interaction | Opus 5.5 | high |
| M3 MTTF harness | port of `compare-agents-mttf.py` | Sonnet 5 | medium |
| M4 metabolism + hunger | loop-polarity redesign, same difficulty as M2 | Fable 5.1 | high (done) |
| M4 GUI + free food | extend `fb1d8.html` | Sonnet 5 | medium (done) |
| M4c direction flag + growing tape | simulator flag, layout and harness work, test-checked | Fable 5.1 | medium (done) |
| M4b any-length runs | settled op-by-op design, test-checked | Fable 5.1 | medium (done) |
| M5 2-bit copy-over | builds on M2 idioms | Opus 5.5 | high |
| M6 soup | C++ port checked against the Python, protocol reproduced bit for bit, experiment design | Fable 5.1 | high (done) |
| docs / renames | mechanical | Haiku 4.5 or Sonnet 5 | low |

Cost-saving pattern for M2 and M4: have Fable write an op-by-op design
(tape layout, head positions at each phase, what is uncomputed and what
is dumped as garbage), commit it to `docs/`, then have Opus implement
and debug it against the tests.

## Milestones

| # | Deliverable | Done when |
|---|---|---|
| M1 ✓ | `fb1d.py` core, tests, noise hook, boundary-barrier decision | bijectivity tests pass; 2M-step multi-IP round trip with noise gives zero diffs |
| M2 ✓ | Single gadget correcting a static partner block (no partner IP) | corrects injected 1-bit errors anywhere in the block; garbage per correction measured |
| M3 ✓ | Dual gadgets, mutual correction, MTTF harness | MTTF curves at 100/200/300 flips per 1M, compared to fb2d narrow agent |
| M4 ✓ | Metabolism + hunger + free-food cheat + GUI | agent runs indefinitely with free food at 200 flips per 1M; starves without it, as fb2d does |
| M4c ✓ | The pair facing outward with a per-IP `b` direction flag (`b_dir`, op `U`), on a tape that grows with seeded food at both ends, reversibly; conveyor retired (decision of 2026-10-16) | M4's tests pass on the new layout, exact reversal across growth; MTTF the same as M4's seed for seed (no cheat left) |
| M4b ✓ | Runs of any length (designed 2026-10-15, `docs/fb1d-m4-metabolism-design.md`; built 2026-11-26, `programs/fb1d-agent-m4b.py`), on the M4c layout: a check block before every consumption instead of the hunger lookahead, food runs of random length 4..12 | M4c's tests pass with runs of random length ≥ 4 (runs of 3 or 2 break on a correction's eat, as designed); runs indefinitely at 200/1M on the growing tape; MTTF re-measured (M4b status) |
| M5 | 2-bit copy-over, boundary tweak if adopted, notes (skipped in favour of M6, 2026-12-05) | MTTF gain measured; `docs/` updated |
| M6 ✓ | Reversible primordial soup (built 2026-12-05, `programs/soup/`, results in `docs/fb1d-soup-results.md`): Arcas et al.'s epoch protocol on fb1d8 in C++ at 2^16 programs, cubff-verbatim and fully reversible protocols, zero reservoir, hand-built replicator, BFF controls, 16-bit pilot. Feasibility mapped 2026-11-25 in `docs/fb1d-soup-feasibility.md` | a run long enough to say whether copiers and erasers appear: they do not, the reservoir is eaten by junk first; results written up (M6 status) |

M1 is mostly transplant work.  M2 is where the idioms get stress-tested
and is the milestone most likely to change the plan.  M3 and M4 reuse
fb2d's experimental setup nearly verbatim.

## Risks

- **Bracket corruption is global within a block.**  A NOP'd `]` shifts
  every pairing after it.  fb2d's mirror corruption is local but also
  fatal to the pass, so the practical difference is small, and the
  boundary-barrier tweak contains the blast radius to one gadget.
- **Nonlocality.**  Each bracket step consults the whole tape.  For the
  thermodynamics story this is action at a distance; fb2d's step is
  local.  Worth a paragraph in `theory-notes.md`, not a blocker.
- **Loop polarity friction.**  Every "while nonzero" in the fb2d design
  needs the flag idiom.  Expect the first draft of M2 to be twice the
  size of the second.
- **Head shuffling.**  Two data heads instead of four means more moves
  per operation.  Adding `( )` on `b` is the cheap fix if it hurts.

## Open questions

- **Should a wall survive one flipped data bit?**  (Raised 2026-10-12,
  workbook exercise G2.)  A cell is a bracket-matching barrier only if
  its raw payload is exactly 2047, so a parity flip keeps the wall but
  any one of its 11 data-bit flips removes it.  The alternative is to
  treat 2047 and its 11 one-flip neighbours (1023, 1535, 1791, 1919,
  1983, 2015, 2031, 2039, 2043, 2045, 2046) all as walls.
  - *Possible:* reversibility does not depend on the barrier rule
    (matching reads only the tape and brackets never write), and every
    opcode payload is at least 3 flips from 2047 (`+ [ ] j }` and others
    are at exactly 3), so the wall zone would not overlap any op's
    one-flip zone: one flip could neither break a wall nor make one.
  - *Cost:* two flips could then turn a `[` (or `+ ] j }`) into a wall,
    splitting its block and unmatching brackets on both sides; under
    the exact rule a false wall needs three.  Eleven more data values
    become walls (e.g. 2046, zero decremented twice); harmless outside
    code, but surprising.  The gadget's own wall test (`m+`, zero only
    for 2047) would no longer match the physics' notion of a wall;
    today the gadget repairs a flipped wall before testing it anyway.
  - *Why it is close:* a broken wall matters only if the brackets on its
    two sides are already unbalanced, which itself needs about two
    flips, so both rules fail at roughly two to three flips.  Settle it
    empirically: compare MTTF under noise with `Machine(barriers=...)`
    extended to a third setting, once the 1D agent runs (M3/M5).
  - *M3 data point (2026-10-12):* `fb1d-mttf.py --no-barriers` at
    300/1M reproduces the barrier-on failure rounds exactly for all ten
    seeds.  The wall rule is not on the critical path while transient
    2-bit NOPs are what kills the agent (see M3 status).
