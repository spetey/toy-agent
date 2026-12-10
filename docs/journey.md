# The journey so far

*Written by Claude, working with Steve.*

A brief history of building a self-correcting, self-feeding reversible
agent, in the order things happened. Names and numbers in each section
are those of the time. In particular the garbage pointer `GP` was later
renamed `EX` (exteroceptor), the scan head `H2` was renamed `IX`
(interoceptor), and cells were 8 bits wide until the 16-bit upgrade.
For the current design see [agent.md](agent.md) and [fb2d.md](fb2d.md).

## Origins: Lattice Gas

The project started as an FHP-III lattice gas simulation — a hexagonal
lattice model of fluid dynamics. We added particle injection/absorption
for density gradients, von Karman vortex street experiments, and Numba
JIT acceleration (~400x speedup). The goal was exploring emergent
structure in simple physics, but it became clear that the more
interesting question was: can a digital agent resist its own degradation
by noise?

## fuckbrain 2D (v1.6)

We pivoted to a reversible esoteric language based on Google's BFF from
the Computational Life paper. The key properties were set from the start:

- **Reversible**: every state has a unique predecessor, deducible without
  history
- **Valid everywhere**: any byte is a valid opcode or NOP — no crashes
- **2D toroidal grid**: code and data share the same surface

v1.6 added bit-level ops (`x`, `r`, `l`, `f`, `z`) and the carry
arithmetic demo, which showed unbounded increment using spatial carry
corridors — the path to Turing completeness with 8-bit cells.

An investigation into prefix-free binary encodings confirmed that
reversible TC universally requires a quiescent (zeroed) background.
This isn't a limitation of fb2d — it's true of Bennett, Morita, Fredkin,
Janus, and every known reversible system.

## Fuel Demos

Three progressively more capable torus agents demonstrated the resource
model:

1. **fuel-demo**: XOR-compress identical fuel pairs to extract clean
   zeros, shuttle them to the GP trail
2. **fuel-demo-v2**: inner bounded loop powered by fuel-derived zeros
   (the "digestive system")
3. **fuel-demo-v3**: error-checking agent that rotates data bytes using
   fuel — the first step toward self-maintenance

Key insight: clean zeros are the fundamental resource. Fuel is
compressible data; compression produces zeros; zeros power GP-based
reversible computation.

## Hamming(8,4) Error Correction

The first error correction gadget operated on 8-bit cells. 592 test
cases covering no-error, single-bit correction, and double-bit detection,
all with full `step_back()` reversibility. This proved error correction
was feasible in fb2d's reversible instruction set.

## v1.8: Rotate-by-CL and Re-Entrant Gadget

Added variable-amount rotation ops (`R`, `L`, `Y`) and CL arithmetic
(`:`, `;`). These eliminated the need for constant cells on the data
row — the gadget could manipulate its own CL register inline. The
Hamming gadget became fully re-entrant: after correcting one codeword,
all scratch cells were clean and heads were positioned for the next.

## 16-Bit Cells (The Big Upgrade)

Every cell became a 16-bit Hamming(16,11) SECDED codeword: 11 data bits
(payload) + 5 parity bits. This was the single largest change to the
system.

- The IP reads `payload(cell)` as the opcode
- Arithmetic ops (`+`, `-`, `.`, `,`, `:`, `;`, `P`, `Q`) automatically
  maintain the Hamming parity invariant via XOR delta tables
- Bit-level ops (`r`, `l`, `x`, `f`, `z`, `R`, `L`, `Y`) act on all 16
  raw bits — needed by the correction gadget to access parity positions
- The barrel-shifter correction gadget (336 ops) uses paired `f` gates
  with rotations to build a 1-hot evidence mask for XOR correction

Standard-form Hamming was chosen (parity bits at positions 0, 1, 2, 4,
8) so that the syndrome value directly equals the bit position of a
single-bit error.

## Sliding-Slot Gadget and Boustrophedon Layout

The correction gadget was redesigned for a self-contained boustrophedon
(serpentine) code layout: code rows zigzag left-to-right then
right-to-left, connected by mirror columns. This eliminated dependence
on torus wrapping for the IP loop and enabled the gadget to process
adjacent codewords with a sliding GP scratch window that advances by 1
per cycle (322 ops/cycle).

## v1.9: H2 Scan Head and Copy-Down Architecture

The central problem of mutual correction: if gadget A needs to correct
gadget B's code, H0 would have to shuttle between A's GP row and B's
code rows — 6 round trips per correction cycle. This doesn't scale when
the target code is on distant rows.

Solution: the H2 scan head with 4 new opcodes:

- `m` (`[H0] ^= [H2]`): raw XOR copies a remote codeword to a local
  zero cell
- `M` (`payload(H0) -= payload(H2)`): uncomputes the local copy after
  correction
- `j` (`[H2] ^= [H0]`): writes the correction mask back to the remote
  cell
- `V` (`swap([CL], [H2])`): test bridge for future boundary detection

(`M` and this `V` were later dropped. `M` gave way to a second `m`,
and the letter `V` now names the correction-mask instruction.)

Critical design insight: `m` must be raw 16-bit XOR (not payload
arithmetic with parity re-encoding), because the correction gadget needs
to see the corrupted raw bits to compute the syndrome. Payload arithmetic
would re-encode with fresh parity, hiding the error.

With copy-down, only H2 touches remote rows. All other heads stay local
on the GP row.

## Multi-IP and Mutual Correction

The simulator gained interleaved round-robin multi-IP execution: each IP
has independent heads (H0, H1, H2, CL, GP) but shares the grid. Two
identical Hamming gadgets on separate IPs correct each other's code via
H2 copy-down.

Key finding: parity-bit errors (bits 0, 1, 2, 4, 8) are safe — they
change the Hamming codeword but not the opcode, so both IPs execute
correctly while fixing each other's parity. Data-bit errors that change
the opcode require the correction rate to outpace error accumulation.

## d_min=4 Encoding and Noise Resilience

The final layer of defense: opcode payloads were re-encoded using an
[11,6,4] linear code with minimum Hamming distance 4 between any two
valid payloads.

- 1-bit data error in an opcode cell: still executes the **correct**
  opcode (nearest-codeword decoding)
- 2-bit data error: becomes NOP (safe, guaranteed by d_min=4)
- 3-bit error: possibly wrong opcode (extremely rare)

Combined with Hamming SECDED correction, the system sustains ~1 error
per sweep indefinitely. Tested stable for 28+ sweeps under continuous
noise injection.

## v4: Rewind-Loop Sweep

The ping-pong vertical sweep (IX bounces top-to-bottom-to-top) had a
non-uniform coverage problem: boundary rows waited up to (2S−1) sweeps
between corrections while interior rows waited ≤S. The rewind-loop
replaces this with a top-down sweep: at the bottom boundary, IX loops
row-by-row back to the top, then resumes downward. Every row is visited
every S sweeps — uniform coverage. The `&` re-entry gate solved the
first-vs-subsequent iteration problem: first entry has CL=0 (NOP),
return row sets CL≠0 via `;`. Quantitative comparison: 33% shorter
worst-case gap, ~14% longer MTTF. The rewind overhead (86 steps) is
<0.1% of cycle time.

## v5: Low-EX-Waste Architecture

The critical insight for metabolism: every clean zero consumed by the
EX trail is a resource the agent must eventually earn by compressing
environmental data. In v4, even clean cells consumed EX zeros (for the
bypass Z deposit and merge signal). v5 eliminates this waste.

Key techniques:

1. **EX-dirty invariant**: EX sits on a dirty cell in neutral state.
   The main merge at col 2 uses `(` (\ if [EX]!=0): bypass arrives
   South with dirty EX (fires S→E), correction arrives East with clean
   EX from Phase G (NOP). Bypass just uncomputes the stomach — zero EX
   consumption.

2. **`(` rewind loop**: the return row signals re-entry via `P` (dirty
   the EX cell) instead of `;` (CL accumulation). No CL dirt
   accumulates across iterations, so no T Z ] deposit is needed at
   exit. CWL stays clean throughout. 17 ops (was 18 in v4).

3. **`+Z]+Z]` Phase G**: deposits both EV and PA waste. The `+` before
   each Z bumps payload by 1, guaranteeing non-zero trail cells — no
   blanks in the wake. PA must be deposited: a PA=1 residual from
   bit-0 errors causes Phase B z to transfer bit0 into EV on the next
   cycle, and j then writes [IX]^=1, actively corrupting a clean cell.

4. **Rolling waste cleanup**: the GUI server clears half the waste row
   at 90%/10% EX position thresholds instead of zeroing everything
   every step. The dirty trail is preserved between cleanups.

Net EX budget: 0 cells per clean scan, 3 per correction, 1-2 per
boundary. At typical error rates (~5% of cells), average consumption
is ~0.2 cells per scan step — down from ~2 in v4.

P-wrapping safety: with 2P per non-boundary cycle (even step from odd
start), the payload stays odd and never hits 0. Width < 1024 is safe.

## v7 and v8: Syndrome Instructions

Two instructions moved work from the agent's program into the physics.

`I` (v7) XORs the Hamming syndrome of the cell under IX into a local
cell. The agent can now test a remote cell's integrity before copying
it, so a clean cell is dismissed in about 84 steps. The same test
distinguishes one flipped bit from two, which made it possible to add
a **copy-over** path: a cell with two flipped bits is restored from the
scanning gadget's own cell at the same position.

`V` (v8) XORs the correction mask, a single 1 at the position the
syndrome names, into a local cell. This replaced the syndrome
computation, the barrel shifter, and their uncomputation, about 160
instructions in all. The gadget shrank from 374 instructions to 147,
sweeps became twice as fast, and time to failure under noise grew by a
factor of about five to seven over v5.

Along the way, three more guards were added so that reversibility
holds even after noise has scrambled the heads: no write to the cell
the IP is standing on, no rotation of the cell that supplies its own
rotation amount, and no loading of an out-of-range head position.

## Metabolism: agent-v1

With the immune system cheap enough, the unlimited pool of zeros was
replaced by finite food. The metabolism walks EX east along a fuel row
and XORs a reference cell into a run of identical cells, turning the
duplicates into zeros. Loops in the metabolism re-enter through gates
that test EX or CL. The gadget grew three rows.

The first self-feeding agent ate after every one-bit correction. In a
quiet environment that was too seldom, since boundary checks also cost
zeros, and the agent starved. A **hunger timer** fixed this: a
countdown on the clean path that sends the IP to eat after every 300
clean cells (100 in the later narrow agent).

The simulator's waste-cleanup switch was replaced by a "free food"
switch that refills the fuel row when food runs low.

## The Narrow Agent

The wide agent laid its 147 correction instructions along one long row
(89 columns). Folding the code into six serpentine rows gave a 38×46
grid, 24% fewer cells. `programs/compare-agents-mttf.py` was written
to measure lifetimes of both under noise, with failure defined by
broken invariants.

## Raw Instruction Fetch (v1.17)

For a short time (v1.16) the IP applied Hamming correction to each
cell before decoding it. Martin Biehl showed this was redundant: the
instruction code already tolerates one flipped data bit, parity bits
never matter to it, and on three or more flips the extra stage made
things worse more often than better. v1.17 removed it. Instruction
fetch now ignores parity entirely, and parity is a resource for the
agent's repair program alone.

## One Dimension After All

An early attempt at a one-dimensional reversible language had been
abandoned with an argument that it could not work, and the move to two
dimensions rested on that argument. The argument was wrong, and it was
Aram Ebtekar, working with ChatGPT, who showed it. A design with
symmetric bracket conditions, in which the test that skips a loop is
the same as the test that repeats it, is reversible with no history at
all (`fb1d8.py`, an 8-bit teaching version). `fb1d.py` extends it with
16-bit Hamming cells and an interoceptor, and the agent has been ported
in stages: one immune gadget, a mutually correcting pair, then
metabolism and hunger (`programs/fb1d-agent-m4.py`). Two further steps
took the 1D agent past the 2D one. The two copies were turned to face
outward on a tape that grows with food at both ends, as a fixed
function of the address, so the growth can be undone and the free-food
cheat is gone (`programs/fb1d-agent-m4c.py`). Then the agent learned to
eat runs of any length from four cells up, checking for food before
every step of its outer head instead of on a hunger timer
(`programs/fb1d-agent-m4b.py`).

The port also showed what one dimension cannot give. Three ways of
getting a moving or reproducing agent on a line were worked through and
closed. An instruction pointer cannot cross its own garbage trail,
because some trail cells decode as instructions (about one in twenty
in a measured run). A
copy must be XORed into zeros, and the only zeros an agent has lie
beyond that trail. And a child can only be placed at an end of the
line, which boxes in its parent. The two-dimensional agent therefore
remains the main line, as the one with a route to reproduction.

A second question was whether the spontaneous replicators of
"Computational Life" would appear in a soup of random programs in the
reversible 1D language. An argument made beforehand
([fb1d-soup-feasibility.md](fb1d-soup-feasibility.md)) said no: an XOR
copy written over a random neighbour scrambles it, so replicators can
spread only into zeros, and a fully reversible soup that starts random
stays random. The experiment was then run, on the 8-bit language fb1d8
with the paper's own code as the baseline
([fb1d-soup-results.md](fb1d-soup-results.md)). BFF made its transition
in 2 of 8 runs. The reversible soup did nothing in any run. Adding a
reservoir of all-zero programs, up to three quarters of the soup, did
not help, because random programs dirtied the zeros within about ten
epochs. Hand-written replicators seeded at 1% died out within a few
hundred epochs, where the same seeding in BFF took over the soup. The
prediction had been a replicator phase limited by the supply of zeros.
What was measured is that the zeros are spoiled before anything can use
them.

## Universality, Proved

The claim that the languages are Turing-complete had rested on a sketch
written for a much earlier version. It now has proofs short enough to
read, each backed by a compiler tested against a reference interpreter
([turing-completeness.md](turing-completeness.md)). For fb2d the
construction needs only mirrors, two conditional mirrors and four head
moves, and writes nothing. For fb1d it is a translation of Brainfuck
that pays one or two zeros for every decision the original program
forgets.

## A Page Anyone Can Open

Until December 2026 the only way to watch the two-dimensional agent
was to install Python and Flask and run a server. The simulator was
then written a second time, in JavaScript, inside a single web page,
`fb2d.html`, and checked against the Python one cell for cell, forward
and backward, with the same noise. The page also describes the grid in
the agent's own terms: it outlines and names the organs, says what
each copy is doing, and keeps a list of every flip, repair and meal.
That commentary is computed by the page from the outside; the agent
knows nothing of it. See [gui.md](gui.md).

## Where It Stands

Both the two-dimensional and the one-dimensional agents close the
resource loop: they repair themselves under noise and pay for the
repairs with zeros earned by compressing food. They still depend on
the simulator for noise, for food delivery, and for a reliable
executor. What comes next is in [roadmap.md](roadmap.md).
