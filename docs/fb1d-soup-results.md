# The reversible primordial soup: results (M6)

*2026-12-05.  Written by Claude for Steve.  The experiment that
`docs/fb1d-soup-feasibility.md` (2026-11-25) scoped: Agüera y Arcas et
al.'s "Computational Life" soup protocol on the reversible 1D language
fb1d8, with a zero reservoir, against the paper's own BFF as the
baseline.  Code in `programs/soup/`, numbers and plots in
`programs/soup/results/`.*

## 1. Summary

The soup was built and run as scoped, and the information argument
held on every count.  BFF under the authors' own code transitions (2
of 8 seeds at 2^16 programs within 16384 epochs).  fb1d8 from a
uniform random soup does nothing, under the authors' protocol and
under the fully reversible one: high-order entropy flat at zero, every
program unique, no replicator at any of 3 × 2 × 16384 epochs.  With a
zero reservoir of 10% to 75% all-zero programs, still nothing: no
replicator is ever detected, the all-zero programs are halved within
4 to 12 epochs by junk partners writing into them, and the zero bytes
decay to the uniform value with a half-life of about 2450 epochs
(cubff protocol, heads reset) or 260 to 510 epochs (reversible
protocol, carried heads), the reservoir consumed without ever being
used.  Seeded at 1% with a hand-built fb1d8 replicator (11 symbols,
`0[}}>][.<{]<<`; exhaustive search finds no exact replicator up to 8
symbols), the replicators are extinct within a hundred epochs under
cubff's protocol and three hundred under the reversible one, at every
z, with one transient rise of ×1.7 at z = 0.75; the same seeding in
BFF takes over its soup.  The reason is arithmetic: an XOR copier
copies only into a zero partner and survives a random partner about
half the time, so it needs a third of its partners clean to break
even, and the junk has dirtied the zeros long before then.  The
feasibility doc said the wound clock of zeros bounds the replicator
phase; the measurement says the junk unwinds the clock first, and
faster when the protocol is reversible.  M6 is closed; the engine
(`programs/soup/`) stays as tooling.

## 2. What was built

**The authors' code.**  cubff (github.com/paradigms-of-intelligence/cubff,
Apache-2.0, main branch of 2026-12-05) is downloaded into
`external/cubff` (git-ignored; `programs/soup/build_cubff.sh` builds
it).  It builds on this Mac with Apple clang against Homebrew's brotli;
Homebrew has no `libomp`, so the `omp parallel for` pragma is ignored
and `bin/main` is single-threaded.  cubff's own regression test
(`test.sh bff_noheads`: 256 epochs at 2^17 programs, seed 10248) passes,
so this build reproduces the authors' numbers bit for bit.  Two things
about cubff worth knowing: its `--run` parser loops forever on a
character it does not know (use its `A`..`L` names for filler bytes),
and its `--eval_selfrep` detector pairs a program with *random* noise
partners, which can never show an XOR copier, so it is not used here.

**fb1d8 as a cubff language.**  `programs/soup/cubff/fb1d8_noheads.cu`,
one file on cubff's `BFF_CUSTOM_LOGIC` hook: XOR copy, symmetric
brackets, executing-byte guard, `a == b` guard, unmatched bracket as a
no-op, the same ten instruction bytes as BFF.  `bin/main --lang
fb1d8_noheads` then runs the paper's protocol on fb1d8 unchanged:
heads and pc reset to 0 for every interaction and discarded after it,
run ends when pc leaves the 128-byte pair or after 8192 steps,
per-byte replacement mutation at 1/4096 per epoch, pairing by a
seeded shuffle, metrics every 64 epochs (byte-histogram entropy, brotli
quality-2 bits per byte, their difference "high-order entropy").

**The engine.**  `programs/soup/fb1d8_soup.cc` (C++17, std::thread,
brotli) is where the experiments actually ran.  It reimplements
cubff's protocol from `common_language.h` with the same SplitMix64
seeding, shuffle and mutation formulas, and adds what cubff lacks:

- `--protocol reversible`: the protocol of the feasibility doc's
  section 5.  Every program carries its own heads `(a, b)` and a
  program counter `q`; the first program of a pair supplies them and
  keeps them.  `p` runs past the end of the pair as an idle counter
  modulo 128 + 8192, so a program that halts after `s` steps idles for
  the remaining 8192 − s, and next time idles `s` steps and then runs
  from 0 (so halted programs do run again, and nothing about when they
  halted is forgotten).  Noise is `tape[i] ^= r` with the same random
  byte `r` that cubff's mutation would have written.  Every interaction
  is then a bijection on (pair tape, heads) and every epoch a bijection
  on the soup; `--reverse-check E` runs E epochs forward and E back
  (deductive `step_back` per step, noise re-applied) and compares.
- a zero reservoir: `--zero-frac z` makes a fraction z of the programs
  all-zero (`--zero-mode tail`: a zero tail of 64z bytes in every
  program instead); `--seed-program`/`--seed-count` plant copies of a
  program.
- the zero-partner replicator detector at every log line: program S
  with 64 zero bytes as its partner, heads at 0, cubff's halting rule;
  S is a replicator if the result is (S, S); mirror copies (S,
  reverse S) and, under the reversible protocol, copies from the
  program's own carried heads are counted separately, as is the eraser
  reaction S + S → S + Z.  All-zero programs are excluded.  Also
  logged: zero bytes, all-zero programs, unique programs, the most
  common program and its count, steps and ops per interaction.
- `--lang bff`: cubff's BFF (`bff_noheads`) for the seeded control, so
  the same detector and metrics apply to both languages.
- `--robustness PROG`: a program against 20000 random partners in both
  slots: does it survive, does the partner become a copy.
- `--save-init`: the initial soup in cubff's checkpoint format, so cubff
  can `--load` the same soup.

**Checks.**  `fb1d8_soup --selftest`: bracket matching by forward and
backward depth scan equals fb1d8.py's stack matching on 2000 random
tapes (0 mismatches); 500 random self-modifying trajectories of 2000
steps reverse exactly, both with wrapping `p` and with the reversible
protocol's idle counter; the hand-built replicators pass the detector
and the eraser test.  `check_core.py`: 500 seeded random states
stepped 300 times agree with `fb1d8.py` exactly.  Engine against cubff:
the `fb1d8_noheads` logs at 4096 programs, 257 epochs agree to the last
digit (brotli size and high-order entropy), also with a z = 0.5
reservoir loaded into cubff, and so do the `bff` logs against
`bff_noheads`.  Reversible protocol: 40 epochs at 4096 programs with
noise, reservoir and seeded replicators forward and back give 0 bytes
and 0 heads different.

**Cost.**  At 2^16 programs the engine runs the cubff protocol at about
4 ms per epoch and the reversible one at about 10 ms (9 cores), so
16384 epochs take one to three minutes; the detector adds under a
second per log line.  cubff's single-threaded BFF runs 40 ms per epoch
before a transition and seconds per epoch after it (replicators use the
full 8192 steps).

## 3. The hand-built replicators

**fb1d8.**  The feasibility doc noted that `{` once puts `b` on the
partner's last cell.  The shorter route turned out to be a walk that
*separates* the heads: `[}}>]` moves `b` two cells per cell of `a`
while `a` walks right over nonzero cells, so after walking the 64 cells
of the program (`a` stops on the partner's first cell, which is zero)
`b` has moved 128 ≡ 0 and the heads are 64 apart.  Then `[.<{]` copies
the program backwards into the zero partner, one XOR per cell, and
stops when `a` reaches the program's first cell, which must be zero
to let both loops enter.  So

    0 [}}>] [.<{] F F F ... F        (F = any nonzero non-op byte)

ten code bytes behind a leading zero, every other byte nonzero, is a
replicator under the soup's initial conditions: with a zero partner it
gives two copies in 1136 steps, and with a copy of itself it erases
the copy back to zeros (S + S → S + Z) in 632 steps, the reverse
reaction the feasibility doc predicted.  After the copy the IP runs on
into the copy, whose walk and copy loops run with `a == b` and so do
nothing.  Two more variants (`0[}>][<][.>}]`, `0[}}}}}>][<][.>}]`) work
the same way.  The same program, with fb1d's NOP filler, replicates
unchanged on the 16-bit fb1d (`fb1d_soup_pilot.py --selftest`).

Against random partners (`--robustness`, 20000 partners per slot):

| program | slot 0: survives | slot 0: partner copied | slot 1: survives |
|---|---|---|---|
| fb1d8 `0[}}>][.<{]` + A… | 0.49 | 0.00 | 0.92 |
| fb1d8 `0[}}>][.<{]<<` + A… | 0.64 | 0.00 | 0.92 |
| BFF `[{.>]` + 54 A + `]>.{[` | 1.00 | 1.00 | 0.22 |
| BFF `[}}>]<{[.<{]` + A… | 0.78 | 0.005 | 0.78 |

The fb1d8 copier never copies into junk (XOR cannot overwrite), and
in slot 0 it dies half the time: after copying, `a` is back on its
entry zero, and when the partner's code runs next any `+`, `-` or `,`
there writes into that cell.  Two `<` after the copy loop park `a` in
the partner first (0.64).  Zeros in the partner are the other killer:
the walk stops at them and the copy loop then XORs the partner over
the program.  In slot 1 it survives 92% of pairings because the
partner's code runs first with its heads at its own start, and the
copier's loops then skip (they enter only on a zero).

**BFF.**  For the control a BFF copier that works from heads at 0 was
needed.  `[{.>]` copies the program reversed into the partner's tail
and, continued, its own copy back onto itself (identity writes); made
palindromic, `[{.>]` + 54 `A` + `]>.{[` writes an exact copy over
*any* partner in slot 0 (1.00 above), which is the asymmetry the
whole experiment is about.  In slot 1 it dies 78% of the time: the pc
runs off the partner into the copier's code with the partner's heads,
and the copy loop copies the partner over the copier, the paper's
"it may be irreversibly destroyed by the left-hand side code".

**Is there a shorter one?**  `fb1d8_soup --search L` runs every
program whose first L bytes are over the twelve symbols {ten ops, 0,
A} with `A` filler after them through the detector.  Up to L = 8
(430M programs) there is no exact replicator; the hand-built one needs
11 symbols.  Mirror copiers (S + Z → S, reverse S) appear from L = 6
(`<[{>,]`, `<[>{,]`: `,` reads the program backwards through `b` while
`a` walks into the partner), but their mirror images are inert
(reverse S + Z → reverse S, Z), so unlike the paper's palindromes they
do not found a two-cycle species.  BFF has no exact replicator of this
form up to L = 6 either; its mirror copiers start at L = 5, and the
palindrome above is the shortest BFF self-copier found here.

## 4. Experiment 1: the BFF baseline

`programs/soup/results/baseline_uniform.png`, the magenta lines;
`results/bff/bff_noheads_n65536_s*.csv`.  cubff `bff_noheads`, the
paper's language and protocol, 2^16 programs (the paper uses 2^17),
default mutation 1/4096, eight seeds, up to 16384 epochs, stopped
early once brotli fell below 3 bits per byte (deep in a transition).
31 minutes for the eight runs in parallel.

| seed | epochs | high-order entropy: early peak (epoch) | final | transition (first > 1.0) |
|---|---|---|---|---|
| 0 | 16384 | 0.39 (705) | 0.13 | none |
| 1 | 3073 | 0.37 (833) | 3.07 | epoch 3009 |
| 2 | 16384 | 0.39 (577) | 0.13 | none |
| 3 | 14849 | 0.40 (577) | 3.16 | epoch 13441 |
| 4 | 16384 | 0.36 (641) | 0.14 | none |
| 5 | 16384 | 0.39 (833) | 0.14 | none |
| 6 | 16384 | 0.39 (833) | 0.13 | none |
| 7 | 16384 | 0.40 (769) | 0.15 | none |

The paper's picture reproduces in this build: the high-order entropy
first rises to about 0.4 within 600–800 epochs and then falls back
towards 0.1 (the paper's figure 5, "strangely, but consistently,
increases in the first 1000 epochs, only to decrease again"), and two
of the eight runs then make the transition, at epochs 3000 and 13400,
with the entropy jumping past 3 bits per byte within a hundred epochs
of the onset.  The paper reports about 40% of runs transitioning
within 16k epochs at twice this soup size; 2 of 8 is in line with
that.  This is the irreversible baseline that the fb1d8 runs below
are measured against.

## 5. Experiment 2: fb1d8 from a uniform random soup

`programs/soup/results/baseline_uniform.png`, the blue lines.  Three
seeds per protocol, 2^16 programs, 16384 epochs, mutation on.

| protocol | high-order entropy, epoch 1 → 16384 | zero bytes, epoch 1 → 16384 | unique programs | replicators |
|---|---|---|---|---|
| cubff | −0.00005 → −0.00015 | 0.00385 → 0.00411 | 65536 throughout | 0 |
| reversible | −0.00005 → −0.00005 | 0.00385 → 0.00394 | 65536 throughout | 0 |

Nothing happens, in either protocol, at any epoch: the high-order
entropy sits at the random-soup value of zero (BFF's drifts to 0.4 in
its first 600 epochs even before any transition), every program stays
unique, the detector never fires, no program is ever duplicated.
The only motion is in the zero-byte count: under cubff's protocol it
rises by 7% over 16k epochs (XOR of a cell with an equal cell, or `+`
and `-` meeting, makes zeros, and the discarded heads carry the
information away), under the reversible protocol by 2% (the heads
start at (0, 0, 0), a small reservoir of their own: 2^16 × 21 bits
against the soup's 2^25 bits; once they are scrambled the drift must
stop, since the soup plus heads is then a bijective image of a
near-uniform state).  Under the reversible protocol the byte entropy
H0 is unchanged to five digits.  This is the feasibility doc's
Liouville prediction: a bijection maps the uniform soup to itself.

## 6. Experiment 3: the zero reservoir

Both protocols, 2^16 programs, mutation on, z ∈ {0.1, 0.25, 0.5,
0.75} of the programs all-zero, three seeds each.  Two series: plain
(no seeding; 16384 epochs) and seeded (1% of the programs, 655, are the
sturdier hand-built replicator `0[}}>][.<{]<<` + `A`; 1024 epochs,
logged every epoch for the first 64).  The detector counts any
program that copies itself into a zero partner, so mutated
descendants count too.

### 6.1 Seeded: the positive control, and the replicator fraction against z

`programs/soup/results/replicators_vs_z.png` and `reservoir_seeded.png`.
The same seeding in BFF (the palindrome, `--lang bff`, three seeds)
is the comparison: there the copiers take over 81–93% of the soup by
epoch 1024 (over half by epoch 60–70), the high-order entropy rising
to 1.9–3.2.  In fb1d8 the replicators go extinct in every run:

| protocol | z | replicators after epoch 1 | peak (epoch) | extinct by epoch | zero bytes, epoch 1 → 1024 | all-zero programs halved by epoch |
|---|---|---|---|---|---|---|
| cubff | 0.1 | 0.0096 | 0.0096 (1) | 30–35 | 0.10 → 0.07 | 5 |
| cubff | 0.25 | 0.0124 | 0.0124 (1) | 29–31 | 0.25 → 0.17 | 5 |
| cubff | 0.5 | 0.0201 | 0.0201 (1) | 39–62 | 0.49 → 0.34 | 7 |
| cubff | 0.75 | 0.0413 | 0.069 (9) | 60–97 | 0.74 → 0.43 | 10 |
| reversible | 0.1 | 0.0096 | 0.0096 (1) | 153–185 | 0.10 → 0.006 | 4 |
| reversible | 0.25 | 0.0124 | 0.0124 (1) | 145–265 | 0.25 → 0.011 | 5 |
| reversible | 0.5 | 0.0201 | 0.0201 (1) | 201–289 | 0.49 → 0.026 | 6 |
| reversible | 0.75 | 0.0414 | 0.042 (1) | 281–345 | 0.74 → 0.056 | 10 |

(Fractions are of the nonzero programs, which is why the same 655
seeds read 0.01 at z = 0.1 and 0.04 at z = 0.75.)

The only growth at all is at z = 0.75 under cubff's protocol: ×1.7 in
nine epochs, then decline.  The arithmetic of section 3 says why.
With a fraction c of partners still clean zeros, a replicator's
expected multiplier per epoch is ½(2c + 0.64(1 − c)) + ½·0.92 =
0.68c + 0.78, so it grows only while c > 0.32.  At z = 0.75, c starts
at 0.69 (×1.25 per epoch, which is what the first nine epochs show)
and the all-zero programs are halved every ten epochs: by epoch 10
c is below the threshold, and from then on the replicators lose a
steady 15–20% per epoch to the junk that writes into them.  At
z ≤ 0.5 they never grow at all.  The eraser reaction S + S → S + Z
is available (every replicator passes the eraser test) but never
matters: two replicators are paired too rarely at 1%.

The junk consumes the reservoir in both protocols, and the
all-zero programs are the first to go, at the same speed in both.
The zero *bytes* behave differently: with heads reset to 0 every
interaction, a random program's writes land near its own start or,
through `{`, at its partner's end, so most of a zero partner's bytes
are never reached and the cubff-protocol runs keep 60–70% of their
zero bytes at epoch 1024; with carried heads the junk's heads end up
anywhere on the 128 cells and come back next epoch pointing into a
new partner, and the reversible runs are down to 1–6% of their zeros
by epoch 1024, mostly gone by epoch 500.  The reversible protocol is
the better stirrer.  Its high-order entropy even goes negative
(−0.25 at z = 0.75 around epoch 450): the byte histogram is still
zero-heavy while the sequence has no structure brotli can use.

Under the reversible protocol the detector was also run from each
program's own carried heads (what would actually happen next epoch
with a zero partner): at most 0.6–2.8% of the nonzero programs, two
thirds of the heads-at-0 count after the first epoch, falling to zero
with it.

### 6.2 Plain: no seeding

`programs/soup/results/reservoir_plain.png` (16384 epochs) and
`reservoir_plain_early.png` (the first 256).  Three seeds per cell,
which agree to three digits, so one line per cell:

| protocol | z | all-zero programs halved by epoch | zero bytes: half-life (epochs) | zero bytes at 1024 | at 4096 | at 16384 | high-order entropy: epoch 1 → minimum (epoch) → 16384 | replicators |
|---|---|---|---|---|---|---|---|---|
| cubff | 0.1 | 5 | 2500 | 0.074 | 0.035 | 0.0051 | 0.33 → −0.04 (2500) → −0.0004 | 0 |
| cubff | 0.25 | 5 | 2430 | 0.180 | 0.081 | 0.0066 | 0.61 → −0.10 (2600) → −0.0013 | 0 |
| cubff | 0.5 | 7 | 2430 | 0.358 | 0.160 | 0.0095 | 0.83 → −0.19 (2200) → −0.0043 | 0 |
| cubff | 0.75 | 12 | 2430 | 0.542 | 0.243 | 0.0122 | 0.70 → −0.34 (2200) → −0.0084 | 0 |
| reversible | 0.1 | 4 | 257 | 0.006 | 0.004 | 0.0039 | 0.33 → −0.03 (385) → −0.0001 | 0 |
| reversible | 0.25 | 5 | 321 | 0.011 | 0.004 | 0.0040 | 0.61 → −0.08 (385) → −0.0001 | 0 |
| reversible | 0.5 | 6 | 385 | 0.028 | 0.004 | 0.0039 | 0.83 → −0.15 (449) → −0.0001 | 0 |
| reversible | 0.75 | 10 | 513 | 0.073 | 0.004 | 0.0039 | 0.70 → −0.26 (577) → −0.0000 | 0 |

No replicator was ever detected, at any z, in any run, at any of the
257 log lines per run; every program is unique from the first epoch
on (the only duplicates are the all-zero programs themselves, and
they are gone within the first hundred epochs).  What the reservoir
does is decay, in two stages.  The all-zero *programs* are halved
within 4 to 12 epochs, by the junk partner that writes into them; at
z = 0.75 slower than at z = 0.1 because three quarters of the
partners are themselves zeros and a zero pair does nothing.  The zero
*bytes* linger much longer, scattered through programs that are no
longer all zero, and here the two protocols differ by an order of
magnitude: under cubff's protocol the zero bytes have a half-life of
about 2450 epochs whatever z is, and are still above the uniform
value (1/256 = 0.0039) at epoch 16384; under the reversible protocol
the half-life is 260 to 510 epochs and the soup is at the uniform
value by epoch 4096.  With heads reset to the start of the pair every
epoch, a byte far from position 0 is rarely reached; carried heads
come back next epoch wherever they stopped, in a new partner, and
reach everything.

The high-order entropy follows the zeros down and then overshoots to
negative values (down to −0.34 at z = 0.75 under cubff, −0.26 under
the reversible protocol) before returning to zero.  Negative means
brotli does worse than the byte histogram: the soup is still
zero-heavy (H0 below 8 bits) but the zeros are now sprinkled through
random bytes, which brotli cannot exploit.  The small sawtooth jumps
on the cubff curves after epoch 7000 are brotli's window, not the
soup.  Nothing in this series looks like the BFF baseline's rise to
0.4 and nothing looks like a transition; the reservoir is consumed
without ever being used.

### 6.3 Zero tails instead of zero programs

`programs/soup/results/reservoir_tail_plain.png` and
`reservoir_tail_seeded.png`.  One seed per protocol, `--zero-mode
tail`: z = 0.5 as the last 32 bytes of every program set to zero,
rather than half the programs all zero.  The bytes decay as in the
plain series (half-life 2433 epochs under cubff, 257 under the
reversible protocol, against 2433 and 385 for whole-program z = 0.5),
and nothing else happens: no replicator at any log line, 65536 unique
programs throughout.  Seeded with the same 655 replicators (full
64-byte programs, no tail), only 334 are intact after the first epoch
and the rest are gone by epoch 60 (cubff: stragglers of one or two
programs up to epoch 233; reversible: nine survivors until epoch 40,
the last one gone at epoch 121).  The hand-built copier needs a whole
zero partner: its copy loop writes all 64 bytes, so against a
tail partner it XORs its first half onto 32 random bytes and makes
junk, and never once copied.  A copier for this supply would have to
be half-length and know where the zeros are.  The tail form is the
weaker shape of reservoir for any copier whose length is the program
length, which is why only one seed was run.

## 7. Experiment 4: the 16-bit fb1d pilot

`programs/soup/results/fb1d16_pilot.png`.  Pure Python on
`fb1d.py`'s own Machine (barriers on, 25 ops, 16-bit Hamming cells),
2^12 programs, 512 epochs, cubff's protocol, mutation replacing a cell
with a uniform random 16-bit value at 1/4096: about 15 minutes per
run.  The hand-built replicator with fb1d's NOP filler passes the
zero-partner test and the eraser test on fb1d (`--selftest`).

| run | high-order entropy 1 → 512 | zero cells 1 → 512 | all-zero programs 1 → 512 | replicators |
|---|---|---|---|---|
| uniform, seeds 0 and 1 | −0.0004 → −0.0004 | 0.00001 → 0.00001 | 0 | 0 |
| z = 0.5 | 0.86 → 0.44 | 0.50 → 0.38 | 0.37 → 0 by epoch 20 | 0 |
| z = 0.5, 1% seeded | 0.94 → 0.51 | 0.49 → 0.37 | 0.37 → 0 by epoch 20 | 0.0155 → 0 by epoch 17 |

The 16-bit soup behaves as the 8-bit one.  Random 16-bit cells are
ops 14.6% of the time, so a random fb1d program is far more active
than a random BFF program, and the reservoir of all-zero programs is
gone in 20 epochs; the seeded replicators go with it.  A uniform
16-bit soup has no zeros to begin with (1 in 2048 cells has a zero
payload, 1 in 65536 is the zero cell), and nothing creates them.

## 8. What the information argument predicted, and what held

The feasibility doc made three claims; all three held, and the
experiment adds a fourth that is stronger than any of them.

1. *A uniform random soup shows no transition under the reversible
   protocol* (Liouville).  Held exactly: 3 × 16384 epochs with the
   high-order entropy at zero, H0 unchanged to five digits, no program
   ever duplicated.  The same was predicted "in practice" for cubff's
   protocol, since the 21-bit head sink has no in-language use; it
   held there too (section 5), with the sink visible only as a 7%
   rise in zero bytes over 16k epochs.  BFF under the same conditions
   does transition (section 4).
2. *Replication needs a zero partner: S + Z ⇌ 2S, and the same loop
   erases.*  Held, by construction and by the detector: the
   hand-built copier makes two copies from a zero partner and erases
   its own copy, and against 20000 random partners it never once
   produced a copy (BFF's palindrome: every time).  The search found
   no copier of any kind shorter than 6 symbols and no exact one up to
   8.
3. *The replicator fraction is bounded by about z.*  Held, trivially:
   it never exceeded 0.07 at any z in any run, and the bound was not
   the binding constraint.
4. *What actually limits replication is the race for zeros.*  The
   doc expected "a replicator phase whose size is bounded by z and
   which decays as the reservoir is consumed".  There is no phase.
   Random programs dirty the all-zero programs with a half-life of
   4–12 epochs, and a replicator needs a third of its partners clean
   to break even; so even seeded at 1% into a soup that is
   three-quarters zeros, the replicators are extinct within a hundred
   epochs (cubff protocol) or three hundred (reversible).  Spontaneous
   emergence is then out of the question twice over: the shortest
   replicator is 11 symbols, and the zeros it would need are gone long
   before the soup could find it.  The information argument said the
   clock bounds the phase; the measurement says the junk unwinds the
   clock first, and faster when the protocol is reversible, because
   carried heads stir the soup better than reset ones.  Steve's
   summary stands with one amendment: the wound clock of zeros is
   necessary, and in a soup it is also contested.

## 9. What was not checked

- The reversible protocol's noise is XOR with cubff's random byte,
  not NoisePool's single-bit flips; the rate is the same (1/4096 per
  byte per epoch).  No run was made without mutation.
- Only one zero layout per series (all-zero programs, and a zero tail
  in section 6.3); no run with zeros arriving continuously (a fed
  reservoir), which is the condition under which a replicator could
  persist, and no run with a sturdier replicator than 0.64 slot-0
  survival.  Whether some fb1d8 copier could hold a niche against junk
  at a steady zero inflow is the open question this leaves.
- The shortest-replicator search covers prefixes over {ops, 0, A}
  only, up to 8 symbols for fb1d8 and 6 for BFF; copiers whose
  non-code bytes matter, or longer than that, were not enumerated.
- The 16-bit pilot is 2^12 programs for 512 epochs, cubff protocol
  only; the reversible protocol was not run on fb1d, and the pilot's
  mutation replaces whole cells rather than flipping bits.
- BFF baseline: eight seeds at 2^16 programs, not the paper's 2^17
  and thousand runs, so the 2-of-8 transition rate is a sanity check,
  not a measurement of the rate; the seeded BFF control uses a
  hand-built palindrome, not one of the paper's evolved replicators.
- The head-state drift under the reversible protocol (2% more zero
  bytes over 16k epochs from a uniform start) was explained as the
  heads' own initial order being spent, not measured directly.

## 10. Reproducing

```bash
brew install brotli                       # once; agent-venv has numpy, matplotlib, brotli
programs/soup/build.sh && programs/soup/fb1d8_soup --selftest
python3 programs/soup/check_core.py
programs/soup/build_cubff.sh              # external/cubff from github.com/paradigms-of-intelligence/cubff
(cd external/cubff && bash test.sh bff_noheads)
programs/soup/run_bff_baseline.sh         # 8 seeds in parallel, ~40 min
programs/soup/run_fb1d8_soups.sh          # ~1 h on 9 cores; skips runs whose CSV exists
programs/soup/run_bff_seeded.sh           # ~1.5 h (replicators use all 8192 steps)
programs/soup/run_fb1d16_pilot.sh         # ~15 min, pure Python
agent-venv/bin/python programs/soup/plot_results.py
```
