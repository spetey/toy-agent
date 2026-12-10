# fb2d: the language

*Written by Claude, working with Steve.*

fb2d is the "physics" of the Wikivore's world. This document explains
its design and what it is like to program in. The complete instruction
list, with exact semantics, is in [isa.md](isa.md).

## Four requirements

The language was designed backward from what the agent experiment
needs.

| Requirement | Why |
|-------------|-----|
| **Reversible** | So that information is conserved and nothing is erased for free. This is the point of the project; see [philosophy.md](philosophy.md). |
| **Valid everywhere** | So that noise cannot crash the world. Any pattern of bits must be a program that runs. |
| **Turing-complete** | So that the agent can in principle compute anything, including better compression. |
| **Programmable** | So that a person (or a language model) can actually write an error-correcting, self-feeding program in it. |

The starting point was BFF, the two-headed Brainfuck variant from
["Computational Life"](https://arxiv.org/abs/2406.19108). BFF is valid
everywhere and Turing-complete, but its copy instructions overwrite
their destination, so it is not reversible. fb2d is what came out of
trying to fix that. The name is short for "fuckbrain": Brainfuck in
reverse.

Existing reversible languages such as Janus did not fit, because they
are not valid everywhere. A Janus program must pass a compiler's
checks, and a random string of characters will not.

Meeting all four requirements took more machinery than expected. BFF
has two heads and ten instructions. fb2d has five heads and 62
instructions. Each addition answered a specific need, and the set has
not yet been pared down.

## The execution model

The world is a rectangular grid of cells that wraps around at the
edges. An **instruction pointer** (IP) sits on one cell and has a
direction: north, east, south, or west. On each step it

1. reads the cell it is on and decodes an instruction,
2. executes the instruction, and
3. moves one cell in its current direction.

There are no jumps. Control flow is done with **mirrors**. A `/` or
`\` cell deflects the IP by 90°, like a mirror deflecting a beam of
light. A *conditional* mirror deflects only if some cell is zero (or
nonzero), and otherwise lets the IP pass straight through. Loops are
rectangles of mirrors that the IP circulates around.

This is how the language came to be two-dimensional: on a plane, the
two outcomes of a test are simply two directions. It was not, as first
thought, the only way. A reversible one-dimensional design exists, using
matched brackets that test the same cell at both ends; see
[fb1d8_notes.md](fb1d8_notes.md) and [tutorial-fb1d.md](tutorial-fb1d.md).
The plane remains the project's main line because it leaves room for an
agent to build a copy of itself beside itself, which a line does not.

Several IPs can share one grid. They take turns, one step each per
round. Each IP has its own heads.

## Heads

An IP's instructions act on the grid through five **heads**, each of
which is the address of a cell.

| Head | Name | Typical use |
|------|------|-------------|
| `H0` | data head 0 | The cell most instructions write to |
| `H1` | data head 1 | The second operand |
| `CL` | control latch | The cell that conditional mirrors test; also gives the amount for rotations |
| `EX` | exteroceptor | Loop breadcrumbs, garbage disposal, eating |
| `IX` | interoceptor | Reading and repairing a distant cell |

In the notation used throughout the project, `H0` is the head's
position and `[H0]` is the value of the cell there. `[H0]++` adds one
to the cell; `H0` moving east is a different instruction.

Code and data share the grid. A cell is "code" when an IP walks over
it and "data" when a head points at it. Nothing else distinguishes
them.

## Cells

A cell is 16 bits, laid out as a Hamming(16,11) SECDED codeword:

```
Bit: 15  14  13  12  11  10   9   8   7   6   5   4   3   2   1   0
     d10 d9  d8  d7  d6  d5  d4  p3  d3  d2  d1  p2  d0  p1  p0  p_all
```

The eleven `d` bits are the **payload**, a number from 0 to 2047. The
five `p` bits are parity checks. All 65,536 bit patterns are legal
cells. Only 2,048 of them have correct parity.

Two different error-protecting codes are at work, and it helps to keep
them apart.

**The cell code** is the Hamming code above. It lets a *program*
locate one flipped bit in a cell, or detect two. The physics does not
use it to fix anything. Arithmetic instructions keep the parity bits
consistent with the payload, and three instructions (`I`, `V`, `j`)
let a program read the parity information and act on it.

**The instruction code** decides which instruction a payload stands
for. The 62 instructions are assigned payloads that differ from one
another in at least four bits. A payload exactly one bit away from an
instruction's payload decodes to that instruction. Everything else is
a no-op. Of the 2,048 payloads, 744 are instructions and 1,304 are
no-ops.

When the IP reads a cell it looks at the payload bits only. Parity
bits never affect what is executed. So:

- a flipped parity bit changes nothing about behavior;
- one flipped payload bit still executes the intended instruction;
- two flipped payload bits give a no-op, never a wrong instruction.

Two special values appear all over the agent. `o` (payload 1017) is
the filler no-op, chosen so that even two bit flips leave it a no-op.
`~` (all sixteen bits set) is the boundary marker.

## What reversibility demands

"Reversible" here means something strict: from the current state of
the grid, IPs, and heads alone, there is exactly one possible previous
state, and the simulator can compute it. There is no history log.
`step_back` looks at the cell *behind* the IP, works out which
instruction was just executed, and undoes it.

Several features of the language follow from this.

**No instruction overwrites.** There is no "set this cell to 5". Data
instructions are increments and decrements, additions and subtractions,
XORs, swaps, and bit rotations. Each has an inverse. To copy a value
you XOR it into a cell that holds zero, which is a copy only if the
destination really was zero.

**Conditional mirrors come in matched pairs.** Where two paths merge
into one, the step back has to know which path the IP came along. A
merge is therefore itself a conditional mirror, testing a cell whose
value differs between the two incoming paths.

**Loops leave breadcrumbs.** For the same reason, a loop needs some
cell that changes on every pass. Otherwise the state after pass three
would be the same as after pass two, and stepping back would be
ambiguous. The usual pattern increments a counter cell under `EX`.
That cell was a zero and is now garbage. Computation has a running
cost in zeros.

**Uncomputation.** The way to avoid garbage is to run a calculation,
use the result, and then run the calculation backward so the scratch
cells return to zero. The agent's fast path for clean cells works this
way, which is why it costs no zeros.

**Guards.** Some instructions stop being invertible in corner cases.
`[H0] ^= [H1]` is its own inverse, unless `H0` and `H1` point at the
same cell, in which case it sets the cell to zero and destroys its
value. The rule adopted is that such an instruction does nothing in
the bad case. There are four families of guard:

- two heads on the same cell, for instructions that combine them;
- `H0` on the cell that supplies a rotation amount;
- any write aimed at the cell the IP is standing on, since changing
  that cell would change what `step_back` thinks was executed;
- an out-of-range value in the one instruction that loads a head's
  position from a cell.

These cases never come up when the agent is healthy. They matter when
noise has knocked a head off course and the wreckage must still obey
the physics.

**Arithmetic works on every cell value.** Increment and its relatives
act on the payload bits and adjust the parity bits by the same amount,
so they are one-to-one on all 65,536 values, corrupted cells included.

A round trip of two million steps under noise, forward and then back,
returns the grid to its exact starting state.

## Zeros as a resource

It follows from all this that a reversible program needs cells it can
count on to be zero, both as scratch space and as destinations for
copies, and that it uses them up. Programming in fb2d is largely the
management of zeros: knowing which cells are zero when, restoring
them by uncomputation where possible, and disposing of the rest.

A reversible language that is valid everywhere seems to need such a
"quiescent" background in order to be universal. This is no stranger
than a Turing machine's need for blank tape. What is different is that
here the blank tape is the thing the agent has to work for.

## Turing completeness

fb2d on an unbounded grid is Turing-complete.
[turing-completeness.md](turing-completeness.md) proves it by compiling
any reversible two-counter machine, a model known to be universal, into
a fixed pattern of mirrors. The construction uses eight instructions
and never writes a cell: each counter is the distance of a head from a
wall, and each state of the machine is a place on the grid.
`programs/tc-counter-machine.py` is the compiler, tested against a
reference interpreter.

Two things the proof does not need are worth knowing about anyway. A
cell's payload is a number below 2,048, and arithmetic wraps around, so
programs that compute with cell values have to spread large numbers
across several cells; `programs/carry-demo.py` shows a carry that
ripples along a row. And any particular finite grid has finitely many
states, so, as with any real computer, universality is a statement
about the language on unbounded grids.

## Writing programs

**Start with the tutorial.** [tutorial-fb2d.md](tutorial-fb2d.md) walks
through seven tiny programs in the browser page `fb2d.html`.

**By hand.** The browser page `fb2d.html` has an edit mode with an
instruction picker, copy and paste of regions, notes on cells, and
stepping in both directions. Open the file in a browser; see
[gui.md](gui.md).

**With builders.** The agents are laid out by Python scripts in
`programs/` that place instructions row by row.

**With the compiler.** `ifbc.py` compiles a small imperative language,
ifb, into fb2d grids:

```
var n = 5
var result = 1
var acc = 0
var count = 0

while n do
    count += n
    while count do
        acc += result
        count -= 1
    end
    swap acc result
    zero acc
    n -= 1
end
// result = 120
```

`python3 ifbc.py --test-all` compiles and runs sixteen such programs.
Choosing **Factorial** in `fb2d.html` is a good way to see loops, mirrors, and
the trail of breadcrumbs for the first time.

## The instruction set at a glance

| Group | Count | Examples |
|-------|-------|----------|
| Mirrors | 6 | `/` `\` always reflect; `%` `?` `&` `!` reflect depending on `[CL]` |
| Head movement | 20 | `N S E W` move `H0`; similar sets for `H1`, `CL`, `EX`, `IX` |
| Cell arithmetic and swaps | 8 | `+` `-` increment and decrement `[H0]`; `X` swaps `[H0]` and `[H1]`; `F` is a controlled swap (Fredkin gate) |
| Bit operations | 10 | `x` XOR; `r` `l` rotate; `Y` rotate-and-XOR |
| Exteroceptor | 8 | `P` `Q` breadcrumb up and down; `Z` swap `[H0]` with `[EX]`; mirrors that test `[EX]` |
| Interoceptor | 4 | `m` XOR the remote cell into `[H0]`; `I` syndrome; `V` correction mask; `j` write back |
| Interoceptor scanning | 6 | `A` `B` advance and retreat; `U` reverse direction; `C` `D` `O` the same vertically |

Full details are in [isa.md](isa.md).
