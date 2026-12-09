# How the Wikivore works

*Written by Claude, working with Steve.*

This document describes the fb2d agent: its parts, what it does on
each cycle, what it spends and earns, and how long it lasts under
noise. For why the agent is built this way, see
[philosophy.md](philosophy.md). For the language it is written in, see
[fb2d.md](fb2d.md).

The main example is the **narrow agent**,
`programs/agent-v1-narrow-w46.fb2d`, built by
`programs/agent-v1-narrow.py`. A **wide agent**
(`programs/agent-v1.py`) has the same design on a wider, shorter grid.

## The world

The world is a grid of 16-bit cells that wraps around at the edges (a
torus). Code and data live on the same grid. An **instruction pointer**
(IP) travels across it one cell per step, executing whatever
instruction the cell under it encodes, and turning when it hits a
mirror instruction. Each IP owns five **heads**, which are pointers to
cells that its instructions read and write.

Every step can be undone exactly. See [fb2d.md](fb2d.md) for how.

## Anatomy

The agent is two copies of the same program, A and B, stacked
vertically. Each copy has its own IP and its own heads, and each
repairs the *other* copy. One copy of the narrow agent is 19 rows of 46
cells:

```
Row  0       ~~~~~~~~  boundary marker row
Rows 1-3     copy-over: repair of two-bit errors
Row  4       bypass: fast path for clean cells, and the hunger countdown
Row  5       return path for the scan's rewind loop, and the hunger detour
Row  6       handlers: what to do at a boundary
Rows 7-12    main code: probe a cell, correct it if needed (serpentine)
Rows 13-15   metabolism: turn food into zeros
Row  16      ~~~~~~~~  boundary marker row
Row  17      stomach: a few working cells that must start each cycle at zero
Row  18      fuel row: food, zeros, and garbage
```

Two copies make a 38×46 grid of 1,748 cells. The wide agent is 26×89
cells (2,314).

The five heads have biological nicknames:

| Head | Role |
|------|------|
| `IX` | **Interoceptor.** Roams over the partner copy's code, one cell at a time. The only head that touches the partner. |
| `EX` | **Exteroceptor**, the mouth. Lives on the fuel row. Takes in zeros, puts out garbage, and compresses food. |
| `H0`, `H1` | Two data heads for calculation. They stay in the stomach. |
| `CL` | **Control latch.** The cell it points at is tested by conditional mirrors, and so decides which way the IP turns. |

## Three layers of redundancy

**Cells.** Each cell is a Hamming(16,11) SECDED codeword: 11 data bits
(the *payload*) and 5 parity bits. "SECDED" means single error
correcting, double error detecting. From the parity bits one can
compute a *syndrome*. For a cell with one flipped bit, the syndrome
gives the position of that bit. For a cell with two flipped bits, the
syndrome shows that something is wrong but not what.

**Instructions.** Only the 11 payload bits decide which instruction a
cell is. The 62 instructions are spread out among the 2,048 payload
values so that any two differ in at least four bits, and every payload
one bit away from an instruction is read as that same instruction. So
one flipped data bit does not change what the cell does, and two
flipped data bits turn it into a no-op, never into a different
instruction. This matters because the whole repair routine has to run
correctly in order to repair a single cell. The agent keeps working
while slightly damaged, long enough for a repair to arrive.

**Copies.** A cell with two flipped bits cannot be fixed from its own
parity bits. The scanning copy fixes it by looking up its *own* cell at
the same position, which should hold the same value.

## The immune cycle

Each IP repeats the following for every cell of its partner.

1. **Probe.** The `I` instruction XORs the syndrome of the cell under
   `IX` into a stomach cell. If the result is zero, the cell is clean.

2. **Clean: bypass.** The IP takes a short path that undoes the probe,
   advances `IX` to the next cell, and starts over. This costs no
   zeros and takes 86 steps in the narrow agent. Most cells take this
   path.

3. **One flipped bit: correct.** The `V` instruction turns the
   syndrome into a *mask* with a single 1 at the faulty bit position,
   and `j` XORs the mask into the partner's cell, which flips the bit
   back. The scratch values left over are information about which
   error occurred. They cannot be erased, so they are swapped out onto
   the fuel row as garbage, and fresh zeros are swapped in. A
   correction costs about two zeros. The IP then goes to eat.

4. **Two flipped bits: copy over.** The IP takes the copy-over rows.
   `IX` makes a round trip to the scanning copy's own corresponding
   cell, and the difference between the two cells is XORed into the
   damaged one.

5. **Boundary.** If the cell under `IX` is a boundary marker (all 16
   bits set, shown as `~`), `IX` has reached the edge of the partner.
   At a side edge it steps to the next row and reverses direction, so
   the scan snakes back and forth. At the bottom edge it climbs back to
   the top row and starts the sweep again. Every row is visited equally
   often. Testing for a boundary is a conditional, and conditionals
   cost zeros.

A full sweep of the partner, about 660 cells, takes roughly 65,000
steps in the narrow agent when there is nothing to fix.

Only `IX` ever leaves home. The other heads work in the stomach on
local information about the remote cell. Earlier designs moved a data
head back and forth to the partner's rows, which did not scale.

## The stomach and the price of a repair

The stomach is a handful of cells that the program assumes are zero at
the start of each cycle. They are where syndromes, masks, and test
flags are computed.

A reversible program cannot throw a value away. When a calculation
leaves something in the stomach that cannot be *uncomputed* (run
backward to zero), the only way to get a clean stomach again is to
swap the value with a zero from somewhere else. That is what `EX` is
for. It sits on the fuel row, at the edge between used cells and fresh
zeros. A swap puts garbage on the fuel row and a zero in the stomach,
and `EX` moves one cell east.

So the fuel row, read from west to east, is a record of the agent's
life: garbage it has excreted, then the zeros it has left, then food it
has not yet eaten.

The design goal throughout has been to spend as few zeros as possible.
A clean cell costs none, because everything the probe computed can be
uncomputed. A correction costs some, unavoidably: fixing an error
destroys the information of which error it was, and that information
has to be put somewhere.

## Metabolism

Food, for now, is as simple as it could be: runs of 15 identical
cells. A run is redundant, since 14 of the cells say nothing the first
did not.

When the IP enters the metabolism rows:

1. `EX` walks east past the remaining zeros until it reaches food.
2. The first food cell is swapped into the stomach as a **reference**,
   where `H1` can read it. A zero is left in its place.
3. `EX` moves along the run, XORing the reference into each cell. A
   cell equal to the reference becomes zero.
4. When a cell does *not* become zero, the run has ended. That cell is
   restored, and `EX` walks back west to the edge of the garbage.
5. The IP returns north to the immune code.

In the narrow agent a meal turns a run of 15 food cells into 15 zeros.
The bookkeeping around it dirties about five: the loop count, the
previous meal's reference, and resetting the hunger countdown are all
values that have to be put somewhere. The net gain is about ten zeros.

This is reversible. Each XOR can be undone as long as the reference
survives, and the count records how many cells were eaten. It is also
the entire sense in which the agent "compresses": it replaces fifteen
cells with one cell, a count, and a block of zeros.

### Hunger

The agent eats after every one-bit correction. That alone is not
enough. With little noise there are few corrections, but boundary
checks still use up zeros, and the agent would starve in a quiet
world. So a countdown in the stomach is decremented on every clean
bypass. When it reaches zero, the IP takes a detour into the
metabolism and the countdown is reset. The period is 100 clean cells
in the narrow agent and 300 in the wide one.

## The environment: noise, food, and waste

Three things come from outside the agent. All are provided by the
simulator, and all are stand-ins for parts of the world that have not
been built yet.

**Noise.** A pseudorandom sequence, fixed by a seed, says which bit of
which cell to flip and when. Because the sequence is determined by the
seed and the step number, noise can be run backward too. The rate is
given in flips per million rounds (a round is one step by each IP).
Noise strikes all the rows between a copy's two boundary rows, which
are the immune code and the metabolism code: 1,320 cells in the narrow
agent. It does not strike the stomach, the fuel row, the boundary
rows, or the positions of the IPs and heads.

**Free food.** When food runs low, the simulator replaces the garbage
on the fuel row with fresh food. This does two jobs at once. It
supplies low entropy, and it carries high entropy away. Without it the
torus is a closed box, and the agent would use up its zeros, wrap
around the fuel row, and run into its own waste.

**Waste cleanup.** An older switch, used with the immunity-only
examples, that simply replaces dirty working cells with zeros from an
unlimited outside pool. The full agent does not use it.

## How long it lives

`programs/compare-agents-mttf.py` runs the agent under noise until an
invariant fails: an IP or head leaves the area it belongs in, a cycle
takes too long, the stomach is dirty at the start of a cycle, or the
zeros run out. The recorded runs in `programs/mttf-results.csv` used
300 flips per million rounds, free food on, 50 seeds, and a cap of 10
million rounds.

| Agent | Grid | Median lifetime (rounds) | Survived to the cap |
|-------|------|--------------------------|---------------------|
| Narrow | 38×46 | 2.9 million | 3 of 50 |
| Wide | 26×89 | 3.8 million | 5 of 50 |

At this rate there is a flip about every 3,300 rounds, so the narrow
agent typically absorbs several hundred flips before it fails, about
twenty of them during each sweep.

In 80 of the 100 runs the failure was an IP leaving its own copy. This
is what happens when damage to an instruction is executed before it is
repaired: a mirror goes missing or appears, and the IP sails off into
the rest of the grid. Most of the other failures were a stomach cell
left dirty. No run ended by starvation.

The agent is therefore mortal, and what kills it is a coincidence of
errors faster than the sweep can clear them. Lowering the time between
visits to a cell is the main lever on lifetime, which is why so much
of the design history is about making the clean path short.

## How the design got here

The correction routine has been rebuilt several times. The numbers are
instructions per copy and steps per cell.

| Version | Instructions | Clean cell | Dirty cell | Fixes two-bit errors | What changed |
|---------|--------------|------------|------------|----------------------|--------------|
| v5 | 374 | 162 | 390 | no | Low-waste design: a clean cell costs no zeros |
| v7 | 379 | 84 | 394 | yes | `I` instruction: test a remote cell's syndrome without copying it |
| v8 | 147 | 84 | 198 | yes | `V` instruction: build the correction mask in one step |
| agent-v1 | v8 plus metabolism | | | yes | Finite food in place of unlimited zeros; hunger timer |

`I` and `V` are worth a comment. Up to v5, the syndrome was computed
by the agent's own program out of rotations and XORs, which took a few
hundred instructions. `I` and `V` make the syndrome and the correction
mask single instructions, part of the physics. That is a real
concession. It made the agent 61% smaller and several times longer
lived, and it means the agent does less of its own error-correcting
arithmetic than it once did. The older, self-computing gadgets are
still in `programs/` (`immunity-gadgets-v5-low-waste.py` and earlier)
and still run.

Other design notes:

- [i-opcode-design.md](i-opcode-design.md): the `I` and `V`
  instructions.
- [barrel-shifter-correction.md](barrel-shifter-correction.md): how
  the pre-`V` gadget located the faulty bit.
- [nested-loops-notes.md](nested-loops-notes.md): why reversible loops
  consume zeros, and how to nest them.
- [journey.md](journey.md): the history in order.

## Building and testing

```bash
python3 programs/agent-v1-narrow.py
```

```bash
python3 programs/agent-v1.py
```

Each builds its agent and saves the `.fb2d` grid file. The narrow
script also checks that the agent cycles and that 10,000 steps forward
and back restore the starting state exactly.

```bash
python3 programs/metabolism-v1.py
```

```bash
python3 programs/immunity-gadgets-v8-correction-mask.py
```

These test the metabolism loops and the immune system separately. To
measure lifetimes:

```bash
python3 programs/compare-agents-mttf.py --rates 300 --seeds 50 --max-steps 10000000
```
