# Roadmap and open problems

*Written by Claude, working with Steve.*

Where the Wikivore stands and where it is meant to go. The ordering is
roughly from near to far. Nothing here is scheduled.

## Where it stands

The current agent (see [agent.md](agent.md)):

- runs on a reversible, valid-everywhere substrate;
- repairs single-bit and double-bit errors in its own code, by two
  copies checking each other;
- pays for repairs with zeros that it makes by compressing food;
- eats when it has made a repair and when a hunger timer runs out;
- survives a few million rounds of noise at 300 flips per million
  rounds before a coincidence of errors derails it.

It depends on three things supplied from outside: noise injected by
the simulator into the code only, food delivered to its fuel row, and
garbage carried away.

## Removing the cheats

The first group of goals is about making the world honest, so that
less is supplied by the simulator and more by the physics.

**Noise everywhere.** Noise should strike every cell: the stomach, the
fuel row, and the boundaries too. The stomach is the hard case. The
program assumes its working cells start each cycle at zero, and one
stray bit there currently ruins a cycle. The agent will need to check
or scrub its own working memory.

**Noise inside the physics.** Noise is now a pseudorandom sequence
held outside the grid. A better world would produce it from within:
for example a stored random-looking string that is consumed to decide
when two bits are swapped, in the manner of a multibaker map, which is
deterministic and reversible in detail and looks random in the large.
The same mechanism could act as the sink for waste.

**Real food and a real sink.** Instead of a switch that refills the
fuel row, the grid outside the agent should *be* the food: a
background of data that is compressible to some degree. Garbage should
go into the world and stay there. The agent would then have to move
through its environment, or have the environment flow past it, and
avoid feeding on its own waste.

**A fallible executor.** The instruction pointer and the head
positions are stored outside the grid and never go wrong unless the
code misleads them. Exposing them to noise would close the last gap
between the agent and its "computer mechanism".

## A self that it finds for itself

**Adaptive boundaries.** The scan currently knows where the partner
copy ends because marker cells say so and the layout is fixed.
Detecting the extent of the agent by probing, for example by
recognizing a stretch of cells that are not instructions, would let an
agent's shape change.

**A non-zero background.** In a world full of food, zero does not mean
"empty". Boundary tests and the notion of a blank cell have to be
rethought. The all-ones boundary marker was the first step in this
direction.

**Fluid boundaries.** A boundary made of ordinary cells can be damaged,
and a damaged boundary might enclose new cells. Usually that would be
harmful. Occasionally it might not be. This is one possible route to
variation.

## Replication

To repair a double-bit error the agent copies a cell from another
instance of itself. Replication is that ability turned outward: an
agent with zeros to spare writes copies of its cells somewhere new,
and enough of them amount to a second agent. On a reversible substrate
a copy can only be XORed into known zeros, so replication is paid for
by exactly the resource that metabolism produces. Reproduction and
repair would then draw on one budget, and a starving agent could not
reproduce.

This goal is the reason the project's main line is the two-dimensional
agent, even though a simpler one-dimensional language now exists. On a
plane there is room to build a copy beside the parent, and lanes of
no-ops can route an instruction pointer around garbage. On a line a
child can only be built at an end, and the parent cannot move past its
own garbage trail.

Two obstacles are already known:

- **There is a fixed number of instruction pointers.** No instruction
  creates one, and a copy without one is dead code. Reproduction
  therefore means recruiting an idle pointer that the world supplies,
  for example one bouncing in a small "cage" that the parent builds its
  copy around and then opens.
- **Head capture.** No instruction lets code find its own heads
  relative to the instruction pointer, so a fresh copy cannot set
  itself up for a pointer that wanders in. Roads that keep a head in
  step with the pointer, together with instructions that load a head's
  position from a cell (as `G` does for H1), would close this. It is
  the first thing to design.

Both are discussed in [fb1d-port-plan.md](fb1d-port-plan.md),
"Decision (2026-10-16)".

## Better digestion

The agent's only compression method is to notice runs of identical
cells. The name "Wikivore" records the distant ambition: an agent that
can feed on data as rich as Wikipedia, in the spirit of the Hutter
Prize, where being better at compression means having a better model
of the data.

Intermediate steps:

- runs of any length, not a fixed bite size (done in the 1D agent,
  `programs/fb1d-agent-m4b.py`; to be carried back to 2D);
- repeated patterns longer than one cell;
- food with noise in it, where the agent must decide what is worth
  eating;
- compression schemes that adapt to what has been seen.

In a world of competing agents, the one that compresses better or
faster gets the zeros. That would connect survival to prediction, and
is the reason to think agents of this kind might be pushed toward
something like intelligence.

## Many agents, and selection

With replication, variation from noise, and competition for
compressible data, the ingredients for natural selection are present.
Questions to ask at that point:

- Do agents that are less carefully designed survive?
- Does anything simpler than the current agent maintain itself?
- Can self-maintaining organization *arise* on a reversible substrate
  without being designed? Emergence is harder here than on an
  irreversible substrate, because a newborn replicator has to solve
  the fuel problem and the copying problem at once. The current
  agent's size (a few hundred instructions per copy) is far above what
  could plausibly form by chance, so the route probably runs through
  much smaller self-maintainers, possibly on a simpler language.
- **The reversible soup, continued.** The direct test has been run:
  the experiment of "Computational Life" on the reversible 1D language
  ([fb1d-soup-results.md](fb1d-soup-results.md)). No replicators
  emerged, with or without a starting reservoir of zeros, and
  hand-written replicators died out, because random programs spoil the
  zeros that a reversible copy needs. Two things were not tried and are
  the natural next experiments: zeros that arrive continuously instead
  of all at the start, and a replicator that seeks out clean partners
  or defends its zeros. The second is the Wikivore's problem seen from
  the other side.

## Theory and measurement

- **Entropy production.** Treat the agent as a dissipative structure
  and measure the rate at which it turns low-entropy food into
  high-entropy garbage, per repair and per unit time.
- **Free entropy of an environment.** Make precise the food value of a
  region of the grid: roughly its length minus its Kolmogorov
  complexity, relative to what the agent is able to compress.
- **Efficiency.** How close does the agent come to the least possible
  cost in zeros for the corrections it makes? Each correction of a
  16-bit cell destroys about four bits of information (which of 16
  positions was wrong) and currently costs about two whole cells.
- **A macroscopic second law.** State and check the sense in which
  entropy increases at the level of description where the agent is
  visible, while the microscopic dynamics conserve information. See
  [theory-notes.md](theory-notes.md).
- **Lifetime as a function of noise.** If what kills the agent is a
  coincidence of $k$ errors within one sweep, its lifetime should grow
  roughly as the noise rate to the power $-k$. What is $k$ for the
  current design, and how does lifetime depend on the agent's size and
  sweep time? Fault-tolerant computing gets a true threshold, a noise
  rate below which a computation can run as long as one likes, only by
  adding redundancy without limit. What would the analog be here: more
  copies, or codes nested inside codes?

## Simplifying

- **Fewer instructions.** The 62 instructions accumulated one need at
  a time. Some are certainly redundant. Two of them, `I` and `V`, do
  in one step what the agent once computed for itself; it would be
  more honest to remove them again if the cost in lifetime can be
  recovered some other way.
- **One dimension, for mechanisms.** `fb1d.py` is a reversible,
  valid-everywhere language on a line, with a working port of the
  agent. It is smaller and closer to BFF, and a good place to work out
  mechanisms cheaply: eating runs of any length and a world that
  supplies food reversibly, with no cheat, were both worked out there
  first. It is not where replication will happen, for the reasons given
  under "Replication" above.
- **A machine-checked proof of universality.**
  [turing-completeness.md](turing-completeness.md) now proves that fb2d
  and fb1d are Turing-complete, with compilers tested against reference
  interpreters. Formalizing the two short proofs in a proof assistant,
  and finding a garbage-free construction for fb1d, remain to do.
