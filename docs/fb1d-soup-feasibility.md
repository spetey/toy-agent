# Could the "Computational Life" soup replicate in fb1d? (M6 feasibility)

*2026-11-25.  Assessment written by Claude for Steve, from the paper
(`docs/aguera-y-arcas-et-al-computational-life.pdf`, arXiv:2406.19108),
the authors' public code, and the fb1d / fb1d8 interpreters.  Short
notes on the paper itself are in `docs/computational-life-notes.md`;
M6 in `docs/fb1d-port-plan.md` is the milestone this document scopes.*

## 1. The one-paragraph answer

The paper shows that a soup of random Brainfuck-like programs, with no
fitness function, spontaneously produces self-replicators that take
over the whole soup.  A verbatim replication in fb1d or fb1d8 will
fail, and the failure can be proved rather than measured: in a
reversible language a copy is an XOR, so a replicator cannot overwrite
a random neighbour, only scramble it.  Copies can only be written into
cells that are already zero.  If the soup protocol is made reversible
too (section 5), each epoch is a bijection on the whole soup, and then
the fraction of the soup that can ever become replicators is bounded by
the fraction that started as zeros.  The zeros are the wound clock; the
random part of the soup can be stirred but never erased.  The
interesting experiment is therefore not "does a replicator take over"
but "starting from random programs plus a zero reservoir, does a
replicator phase appear while the clock unwinds, and how big does it
get relative to the reservoir".  That is a real, bounded experiment,
and the cheapest way to run it at the paper's scale is to add fb1d8 as
a language to the authors' own code.

## 2. What the paper did

**BFF.**  Brainfuck with the I/O stream replaced by a second head and
two copy instructions.  A tape of bytes holds both code and data; `pc`
reads the byte at its position, executes it if it is one of the ten
instructions and ignores it otherwise, and moves on.

| op | effect |
|----|--------|
| `<` `>` | head0 -= 1, += 1 |
| `{` `}` | head1 -= 1, += 1 |
| `-` `+` | tape[head0] -= 1, += 1 |
| `.` | tape[head1] = tape[head0] (overwrite) |
| `,` | tape[head0] = tape[head1] (overwrite) |
| `[` | if tape[head0] == 0 jump past the matching `]` |
| `]` | if tape[head0] != 0 jump back to the matching `[` |

Ten of the 256 byte values are instructions, so a random tape is about
4% code.  A run ends when `pc` runs off the end of the tape, when a
bracket has no partner, or after 2^13 steps.

**The soup.**  2^17 programs of 64 random bytes.  Each epoch, the
programs are shuffled into 2^16 pairs; each pair is concatenated into a
128-byte tape, run with the heads and `pc` at zero, and split back into
two programs.  Whatever the code did to the tape, including to its own
bytes, is kept.  Optionally each byte is replaced with a random byte
with a small probability (0.024% per epoch by default).  No program is
ever created or destroyed; there is no fitness.

**What happens.**  For a few thousand epochs nothing: the byte
distribution drifts, compressibility stays near zero.  Then, in about
40% of runs within 16k epochs, a self-replicator appears by
self-modification (not by mutation: it happens at the same rate with
mutation off) and within a few hundred epochs copies of it fill the
soup.  They detect this with "high-order entropy": the Shannon entropy
of the byte histogram minus the brotli-compressed bits per byte.  A
random soup scores near zero; a soup that is mostly copies of one
string scores high.  The first replicator in their case study is a
palindrome that copies itself reversed, which works because the
reversed copy is the same program.  It cannot write over zero bytes,
so the soup fills with zeros ("zero poisoning") until a second
replicator that can overwrite zeros takes over.

**The other languages** give the shape of the result: a Forth variant
with a one-byte copy instruction transitions in nearly every run within
1k epochs; Z80 and 8080 machine code transition in waves; SUBLEQ, whose
shortest hand-written replicator is 60 bytes, never transitions.  The
paper's reading is that the length of the shortest replicator is the
main variable.

**cubff** (github.com/paradigms-of-intelligence/cubff, Apache-2.0) is
the authors' code: "CUDA Brainfuck", C++ with an optional CUDA path.
It implements the soup protocol, the metrics, and a dozen languages as
one source file each.  The BFF variant the paper uses is `bff_noheads`
(heads start at zero; the `bff` variant reads the initial head
positions from the first two bytes).  Relevant facts, read from the
source:

- pairing: a shuffle seeded by the epoch number, each program in
  exactly one pair per epoch, run once in the shuffled order;
- mutation: each of the 128 bytes independently replaced by a uniform
  random byte with probability `--mutation_prob`;
- step cap 8192; heads wrap modulo 128; `pc` leaving the tape ends the
  run;
- metrics every 64 epochs: byte histogram entropy, brotli (quality 2)
  bits per byte, their difference, top and bottom 16 byte values, and
  an optional replicator counter;
- a new language is a `.cu` file that includes `bff.inc.h` and
  overrides the op table and step logic through the `BFF_CUSTOM_OPS`
  and `BFF_CUSTOM_LOGIC` macros, registered with `REGISTER(L)`;
- CPU build: `make CUDA=0`, needs brotli and OpenMP.  No runtime
  figure is given; the program prints millions of ops per second.

## 3. What fb1d8 and fb1d change

fb1d8 (`fb1d8.py`, `docs/fb1d8_notes.md`) is BFF made reversible with
the smallest possible change; fb1d (`fb1d.py`) is fb1d8 with 16-bit
Hamming cells and the interoceptor ops.  Three differences bear on the
soup.

**Copy is XOR.**  `.` is `tape[b] ^= tape[a]`, `,` the reverse.  There
is no overwrite anywhere in the language: `+` and `-` are increments,
XOR is an involution, and the brackets only move `p`.  Consequences:

- A copy loop such as `[.>}]` writes an exact copy only when the
  destination is zero.  Into anything else it writes source XOR
  destination.
- Run against an identical copy, the same loop zeros the destination.
  Replication and erasure are the same instructions.
- So a replicator S meeting a random program R gives (S, S ⊕ R): S
  survives, R is scrambled, nothing is copied.  The only replication
  reaction is S + Z → 2S with Z all zeros, and its reverse 2S → S + Z
  is equally available.

**Brackets are symmetric.**  Both `[` and `]` jump on `tape[a] != 0`,
so `[body]` enters only when the cell is zero and repeats while it is
nonzero (Janus's `from ... until`).  Unmatched brackets are no-ops
instead of ending the run, and a write to the executing cell is a
no-op.  Neither changes the soup argument; both change which short
programs loop, so the paper's example replicators do not carry over
and fb1d8's own shortest replicator has to be found (section 6).

**Zeros are rare in random 16-bit cells.**  In fb1d8, as in BFF, 1 in
256 random bytes is zero and 10 of 256 are instructions.  In fb1d, 32
of 65536 cell values have a zero payload (1 in 2048) and 9600 of 65536
fetch as an op (14.6%, 384 per op across the 25 ops): random fb1d
tapes are far more active than random BFF tapes, and almost never
contain the zero a loop needs to enter.  Parity bits play no role in
the soup unless noise is bit-level.  fb1d8 is the right first host: it
matches BFF byte for byte, and cubff's byte tapes and brotli metric
apply unchanged.

## 4. The information argument

The paper's transition is a collapse of the soup onto a few strings:
unique tokens drop from 8M to 10^4, compressibility jumps.  In a
reversible language this collapse has to put the information
somewhere, and the only places are the heads and the harness.

**One interaction.**  For fixed initial heads and a fixed step count,
the map from the 128-cell tape and heads to the final tape and heads
is a bijection (fb1d8's step is a bijection on the whole state, and a
halted machine is a fixed point, which is also a bijection).  The tape
alone can therefore lose at most as much information as the discarded
final head state carries, about 21 bits for three heads on 128 cells.
Erasing a 64-byte random program needs 512 bits.  So no interaction
can turn S + R into 2S for a random R; the arithmetic forbids it before
any question of mechanism.

**The whole soup, reversible protocol.**  With the protocol of
section 5 the epoch map is a bijection on the soup state.  Then:

- A uniformly random initial soup stays uniformly random at every
  epoch (a bijection maps the uniform distribution to itself), so the
  expected high-order entropy is constant.  No transition, in
  expectation, ever.  This is Liouville's theorem on a finite set.
- With a fraction z of programs initially zero, the number of reachable
  states is the number of initial states, about 2^(512 × (1 − z) ×
  2^17).  States in which more than (z + ε) of the soup is copies of
  one 64-byte string number about 2^(512 × (1 − z − ε) × 2^17), a
  2^(−512 ε 2^17) fraction.  Typical trajectories never reach them.
  The replicator fraction is bounded by about z, and the random
  programs persist as scrambled junk for the whole run.

**The whole soup, cubff's protocol.**  cubff resets the heads at the
start of every interaction and discards them at the end, and its
mutation replaces bytes with random ones.  The head discard is a sink
of about 21 bits per interaction, 2^16 interactions per epoch, so over
16k epochs the sink is about 2.7 GB against an 8 MB soup; the bound
above is not strict for cubff's protocol.  But the leak has to be
driven by code that moves a head as a function of data and then writes
at the data-dependent position, 21 bits at a time; there is no
in-language way to clear an unknown cell.  The practical prediction is
the same: replicators appear only where zeros are, and random programs
consume the zeros.  The paper's zero-poisoning runs backwards: zeros
are the scarce food, not the poison.

## 5. A reversible soup protocol

cubff's protocol is irreversible in three places, each with a cheap
reversible replacement, already available in fb1d.py or trivial:

| cubff | reversible version |
|-------|--------------------|
| heads reset to 0 at the start, discarded at the end | each program carries its own `(a, b, p)` offsets; the first program's IP runs the pair and keeps its heads afterwards |
| run ends when `pc` leaves the tape; the step at which it did is lost | `p` keeps counting past the segment end as a no-op, up to end + cap, so the final `p` records the idle steps and `step_back` knows how many to skip; unmatched brackets are already no-ops, so `p` never goes negative |
| bytes replaced by random bytes | NoisePool bit flips (XOR with a seeded string), already in `Machine.set_noise` and fully reversible |
| seeded shuffle | same; it is a function of the epoch number and is its own record |

With these the epoch is a bijection and section 4's bound is exact.
Nothing else in the language needs changing.  The multi-IP machinery
is not needed: each pair is an independent 128-cell `Machine` with one
IP, which also makes the step loop trivially parallel.

## 6. Cost

**Interpreter speed.**  `fb1d.py` executes about 0.74M steps per
second on one core (random 128-cell tape, `step_ip`).  A random
fb1d pair run with a halt-at-128 rule halts after 126 steps on
average (median 128, 0.1% of pairs reach the 8192 cap), the same
picture as BFF, where most random programs fall off the end.  So an
epoch of 2^16 interactions is about 8M steps, roughly 10 s on one
core; 16k epochs is a day on nine cores.  A 2^12-program soup is a
few minutes per 1k epochs and is the right size for pilots and for the
reversible protocol.

**cubff port.**  An fb1d8 language is one file: XOR copy, symmetric
brackets, executing-byte guard, unmatched bracket as no-op, `p`
wrapping or halting as chosen.  That gives the paper's scale, pairing,
mutation, metrics and figures for the price of an afternoon, on CPU or
GPU.  The 16-bit fb1d needs cubff's byte tapes widened and the opcode
tables imported; a second step.  cubff does not implement the
reversible protocol of section 5, so that one stays in Python (or a
small C loop) at reduced scale.

**Replicator search.**  fb1d8's `[.>}]` copies a zero-terminated
source into zeros with `a` and `b` placed by hand.  In the soup the
heads start at 0 on the pair, so a soup replicator has to separate `b`
from `a` first (`{` once puts `b` on the last cell of the partner,
which suggests a reversed copier like the paper's palindrome) and must
stop on its own.  The shortest fb1d8 self-copier that works from the
soup's initial heads is not known; finding it by hand or by exhaustive
search over short strings is the first thing to do, since the paper's
own conclusion is that this length is the main variable.

## 7. The experiment, in order

1. **Control: fb1d8 in cubff, the paper's protocol, uniform random
   start.**  Expected: no transition in any run.  Cheap, and it is the
   "fails to replicate" result stated cleanly.
2. **Zero reservoir: same, with a fraction z of all-zero programs**
   (or a zero tail in every program).  Measure the replicator fraction
   against z, the S + Z ⇌ 2S balance, and the rate at which random
   programs dirty the reservoir.  The paper's figure 1 and figure 5
   metrics apply directly.  Expected: a replicator phase whose size is
   bounded by z and which decays as the reservoir is consumed.
3. **The reversible protocol in Python at 2^12 programs.**  Confirm
   the bound of section 4 holds exactly and look for a transient
   replicator phase on the way to equilibrium.  This is the result that
   belongs to this project: life as a dissipative structure that needs
   a wound clock, in a world where the clock can be counted.

## 8. What was not checked

- No soup was run.  The step counts and speeds above are measured;
  the replicator predictions are arguments.
- The 21-bit sink in cubff's protocol was bounded, not measured; a run
  of experiment 1 settles whether it matters.
- cubff was read through the web (README, `bff.inc.h`, `bff.cu`,
  `bff_noheads.cu`, `common.h`, `common_language.h`, `main.cc`,
  `Makefile`), not built.
