---
title: "The reversible primordial soup: a summary for Steve"
subtitle: "Computational Life, the fb1d8 replication attempt, what was expected and what came out (M6, 2026-12-05)"
---

# 1. The original project: "Computational Life" (Agüera y Arcas et al., 2024)

**The question.** Origin-of-life research asks how self-replicators arise
from a pre-life soup with no replicator in it. The paper (arXiv
2406.19108, Google's Paradigms of Intelligence team) asks the same
question on computational substrates: put random programs in a box
with no fitness function, let them interact, and see whether
self-replicating programs appear. They do, in most substrates tried,
and the paper's claim is that *self-modification through interaction*,
not random mutation, is what produces them.

**The substrate.** BFF is Brainfuck with the I/O removed and a second
head added: `< > { }` move the two heads, `+ -` change the byte under
head0, `.` and `,` copy a byte between the heads, `[ ]` loop while the
byte under head0 is nonzero. Code and data are the same tape, so a
program rewrites itself and its neighbour as it runs. Of 256 byte
values only 10 are instructions; the rest are no-ops, so every random
string is a valid program.

**The protocol** (figure 1). A soup of 2^17 programs of 64 random
bytes. Each epoch, programs are paired at random, each pair is
concatenated into one 128-byte tape and run on itself for up to 8192
steps, then split and put back. Nothing is born or dies; the only
change comes from the programs rewriting each other, plus a small
background mutation (0.024% of bytes per epoch). A replicator is a
program S with S + food → 2S.

![Figure 1. The soup protocol, and the two languages compared in this
project.](../programs/soup/results/fig_protocol.png)

**The metric.** "High-order entropy" = the byte entropy of the whole
soup minus its compressed size in bits per byte (brotli). A random
soup scores 0: every byte is surprising, nothing compresses. A soup
full of copies of one program scores high: the byte histogram is still
broad but brotli finds the repeats. The transition from pre-life to
life shows up as a jump in this number.

**The results.**

- In 1000 BFF runs of 16k epochs, about 40% make the transition, at
  unpredictable times; the entropy first drifts to 0.4 in the first
  1000 epochs and falls back before the jump, which is sudden.
- With the mutation rate at zero the rate is the same (about 40%); with
  no mutation *and* a fixed pairing order it rises to about 50%. So
  mutation is not the source; interaction is. Random initialisation
  alone almost never contains a replicator (3 of 1000 short runs).
- The first replicator that appears often cannot overwrite zeros, and
  as its copies spread they fill the soup with zeros ("zero
  poisoning"); a second, more robust family then takes over. Many
  replicators are palindromes, copied in reverse and still working.
- Seeding one hand-written replicator into a fresh soup takes it over
  22% of the time in 128 epochs.
- Spatial (2D grid) soups show the same transition with competition
  between replicator families. Forth transitions almost always (a
  one-byte replicator exists); Z80 and 8080 machine code give waves of
  increasingly capable replicators. SUBLEQ, though Turing complete,
  never transitioned: its shortest known replicator is about 60
  bytes, too long to be found. The length of the shortest replicator
  is the gate.

# 2. The replication attempt, and what was expected

**Why try it on a reversible language.** The toy-agent project builds
agents that resist noise on reversible, valid-everywhere languages
(fb2d in 2D, fb1d in 1D). A reversible soup is the natural ecology
experiment for the 1D line: the plan's milestone M6. The substrate
used is fb1d8, the 8-bit 1D language of this repo: BFF's shape and
instruction set, but the copy ops are XOR (`tape[b] ^= tape[a]`), both
brackets test the same cell, and a few guards (an op may not write the
byte being executed; the two heads may not coincide) make every step
undoable from the state alone. In BFF a copy destroys what was there;
in fb1d8 nothing is ever destroyed.

**The theoretical expectation** (`docs/fb1d-soup-feasibility.md`,
written before any code). Three claims, all from the reversibility:

1. *A uniform random soup cannot transition under a reversible
   protocol.* If every epoch is a bijection on the soup's state, the
   uniform distribution over states is invariant (Liouville): the soup
   stays random-looking forever, whatever the programs do. For this to
   bite, the protocol itself has to be reversible, not just the
   language: heads must be carried from epoch to epoch rather than
   reset, the halt must be a counter rather than a discard, and the
   noise must be an XOR from a seeded stream rather than a byte
   replacement.
2. *Replication needs a zero partner* (figure 2). An XOR copy of S
   onto a random partner R gives S ⊕ R, junk. Only S + Z → 2S works,
   where Z is all zeros, and the same copy loop run on 2S erases one
   copy back to Z: replication and erasure are the same instructions
   run on different partners. So a reversible soup needs a reservoir
   of zeros (low entropy, "a wound clock") to replicate at all, and
   every copy spends one zero program.
3. *The replicator fraction is bounded by the zero fraction z.* Each
   replicator beyond the seeds consumed one zero program, so with a
   fraction z of zeros at the start the replicators can never exceed
   about z, and the phase decays as the reservoir is consumed. The
   prediction was therefore not "takeover" but a transient replicator
   phase whose size tracks z, to be measured as replicator fraction
   against z.

![Figure 2. Copying in BFF against copying in
fb1d8.](../programs/soup/results/fig_xor_copy.png)

The authors' own protocol (heads reset to zero and discarded each
epoch, random-byte mutation) leaks about 21 bits per interaction, so
claim 1 is not a theorem there; but fb1d8 has no instruction that
clears a cell except XOR with an equal one, so the same behaviour was
expected in practice.

**What was built** (`programs/soup/`, all checked against existing
code):

- *fb1d8 in C++*: the step and its deductive inverse, verified state
  for state against `fb1d8.py`.
- *fb1d8 as a cubff language*: the authors' code (cubff, Apache 2.0)
  cloned and built here, with one file adding fb1d8 on its
  custom-logic hook. The build reproduces the authors' regression data
  bit for bit.
- *An engine of our own* with two protocols. `cubff`: the authors'
  protocol reproduced exactly (same random generator, pairing,
  mutation and halting), checked byte for byte against cubff's own
  logs with and without a zero reservoir. `reversible`: per-program
  heads carried between epochs, a program counter that keeps counting
  while halted (so halting is undone by counting back), XOR noise from
  the same random stream; one epoch is a bijection, checked by running
  40 epochs forward and back and comparing the soup.
- *A replicator detector that fits XOR copying*: cubff's own detector
  pairs a program with random noise, which an XOR copier can never
  pass. Ours pairs each distinct program with 64 zeros and asks for
  two exact copies (or a mirror copy), and also runs the eraser test
  S + S → S + Z.
- *Hand-built replicators as positive controls*: for fb1d8,
  `0[}}>][.<{]<<` (walk head a over the 64 nonzero cells while b
  moves two per step and lands on the partner, then copy backwards
  into the zeros; 11 symbols; an exhaustive search finds no exact
  replicator up to 8 symbols). For BFF, a palindrome in the paper's
  style. Robustness against 20000 random partners: the fb1d8 copier
  survives as the first of the pair 64% of the time and copies 0%;
  the BFF palindrome survives and copies 100%.
- The paper's metrics (high-order entropy with brotli at the paper's
  settings, unique programs, top program count) plus zero bytes, zero
  programs, replicator and eraser fractions, logged per run to CSV;
  matplotlib plots; a 16-bit fb1d pilot in pure Python at 2^12
  programs.

**The experiments**, all at 2^16 programs unless stated:

1. BFF baseline in the authors' code, 8 seeds, 16k epochs.
2. fb1d8 from a uniform random soup, both protocols, 3 seeds, 16k
   epochs. Expected: no transition.
3. Zero reservoir z ∈ {0.1, 0.25, 0.5, 0.75} of all-zero programs,
   both protocols, 3 seeds each, 16k epochs; and the same reservoirs
   seeded with 1% hand-built replicators, 1024 epochs; and z = 0.5 as a
   zero tail in every program. Expected: a transient replicator phase
   bounded by z.
4. The 16-bit pilot, 512 epochs.

# 3. What came out

**The baseline reproduces.** 2 of the 8 BFF seeds transition within
16k epochs (at epochs 3009 and 13441), after the paper's early drift
to 0.4; the paper reports about 40% at twice this soup size (figure
3, magenta).

**fb1d8 from a random soup does nothing**, under both protocols: the
high-order entropy stays at zero to four decimals, all 65536 programs
stay unique, the detector never fires in 3 × 2 × 16384 epochs (figure
3, blue, flat on the axis). Claim 1 held exactly for the reversible
protocol and in practice for the authors'.

![Figure 3. High-order entropy of a uniform random soup: BFF (two of
eight seeds transition) against fb1d8 under both
protocols.](../programs/soup/results/baseline_uniform.png){width=82%}

**A zero reservoir does not help** (figure 4, right). At every z, in
every run, no replicator was ever detected. The reservoir simply
decays: junk partners write into the all-zero programs and halve them
within 4 to 12 epochs, and the zero bytes then drain to the random
value with a half-life of about 2450 epochs under the authors'
protocol (heads reset to the start of the pair, so distant bytes are
rarely reached) and 260 to 510 epochs under the reversible one, whose
carried heads reach everything. A zero tail in every program behaves
the same.

**Seeded replicators go extinct** (figure 4, left). With 1% of the
soup hand-built replicators, they decline from the first epoch at
every z and are gone within a hundred epochs (authors' protocol) or
three hundred (reversible). The one exception is z = 0.75 under the
authors' protocol: ×1.7 in nine epochs, then decline. The same 1%
seeding in BFF takes over 81–93% of the soup by epoch 1024. The
arithmetic says why: a copier that copies only into zeros and survives
a random partner about half the time needs a third of its partners
clean just to break even, and the junk has dirtied the zeros to below
that within ten epochs, at any z.

![Figure 4. Left: the seeded replicator fraction over time, fb1d8 at
four values of z against BFF. Right: peak and final replicator
fraction against z, with the bound of claim
3.](../programs/soup/results/replicators_vs_z.png)

**The 16-bit pilot** shows the same picture at small scale.

**Verdict.** Claims 1 to 3 held; claim 3 held trivially because the
bound was never approached. The feasibility doc said the wound clock
of zeros bounds the replicator phase; the measurement says the junk
unwinds the clock before anything can use it, and faster when the
protocol is reversible. Spontaneous emergence is ruled out twice over
in a reversible soup: the shortest replicator is 11 symbols, and the
zeros it would need are gone long before the soup could find it. M6 is
closed as an experiment. The open design question it leaves is a
copier that *selects* zero partners, which belongs to the 2D
reproduction work, not the 1D soup. Full numbers, tables and caveats
are in `docs/fb1d-soup-results.md`.
