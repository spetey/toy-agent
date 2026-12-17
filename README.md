# The Wikivore: A Digital Deacon Autogen

The Wikivore is a toy agent that has to work to stay alive.

**[▶ Run it in your browser](https://spetey.github.io/toy-agent/fb2d.html)** (press "Run the demo")
· [project page](https://spetey.github.io/toy-agent/)

> **Read next:** [why build it](docs/philosophy.md) ·
> [how the agent works](docs/agent.md) ·
> [a hands-on tutorial](docs/tutorial-fb2d.md) ·
> [the language](docs/fb2d.md) ·
> [proofs of Turing completeness](docs/turing-completeness.md) ·
> [where it is going](docs/roadmap.md) ·
> [all documents](docs/README.md)
>
> **Who wrote this.** The project, its philosophical argument and its
> design decisions are Steve's. The documentation in this repository,
> this page included, was written by Claude, Anthropic's AI model,
> working with him; where it states the philosophy it draws on his
> notes, talks and drafts. Most of the code was written by Claude too.
> The proofs and measurements are checked by the test scripts named
> beside them, not by an independent human referee.

It is a block of code on a noisy grid. Random bit flips corrupt it, and
it repairs itself. The grid's "physics" is **reversible**: no operation
can erase information. So the agent cannot simply overwrite a bad bit
with a good one. Every repair has to be paid for with a cell that is
known to hold zero, and the agent earns those zeros by compressing
structured data in its environment. It has to eat, it has to excrete,
and if the food runs out it dies.

Nothing called "energy" is built in. The need to eat follows from one
fact about the substrate: information is conserved.

![The narrow Wikivore in fb2d.html, agent view](docs/img/wikivore-agent-view.png)

*The narrow agent (38×46 cells) under noise, in the browser page
`fb2d.html`. Two copies of the same program, A above B, each with its
own instruction pointer (the red and orange arrow cells), each scanning
and repairing the other. Yellow cells currently hold a flipped bit; the
blue ring is the other copy's eye, checking one cell. On each copy's
bottom row, orange cells are food and blue 0s are zeros waiting to be
spent. The panel on the right says what each copy is doing.*

## Why build this?

The project is an experiment in the philosophy of agency. The argument,
briefly:

1. **Agents are organized, and organization is low entropy.** A
   maximally disordered thing is not an agent. In a world where total
   entropy does not decrease, anything organized is always at risk of
   losing its organization. To persist, it has to do work, and to do
   work it has to find low entropy in its environment. This is
   Schrödinger's old point that life "feeds upon negative entropy".

2. **Most artificial life gets this for free.** Standard digital
   substrates allow irreversible operations such as overwriting a cell.
   Landauer showed that erasing a bit costs at least $kT \ln 2$ of
   energy, so a substrate with free erasure is quietly supplying its
   creatures with unlimited free energy. A rule that can forget is an
   unlimited entropy sink, so low-entropy states are attractors: order
   comes for free. Self-repair and
   self-reproduction, the central achievements of a living thing, are
   exactly the operations that need erasure. Terrence Deacon makes
   this complaint in *Incomplete Nature*:

   > ... the production of computer code is entirely parasitic on the
   > physical work done by the computer mechanism. Issues of component
   > synthesis, access to free energy and substrates, and translating
   > the instructions into actions can thus be entirely bracketed from
   > consideration.

3. **A reversible substrate keeps the books honest.** If every step of
   the world can be run backward, then nothing is ever erased, only
   moved. Error correction maps many bad states to one good state, so
   the information about *which* error occurred has to go somewhere.
   The agent swaps it into a cell that it trusts to be zero. Trusted
   zeros are therefore the scarce resource, the digital analog of free
   energy, and compressible data is where new zeros come from.

4. **The result is a closed loop of dependence.** The code runs the
   metabolism; the metabolism produces zeros; the zeros pay for error
   correction; error correction maintains the code.

```mermaid
flowchart LR
    code["Code<br/>(the organization)"] -->|runs| metab["Metabolism<br/>(compress food)"]
    metab -->|produces| zeros["Known zeros"]
    zeros -->|pay for| immune["Immune system<br/>(error correction)"]
    immune -->|repairs| code
    noise(["Noise"]) -.->|degrades| code
    food(["Compressible data"]) -.->|eaten by| metab
    immune -.->|excretes| waste(["Garbage bits"])
```

The organization persists *because of* the work it does, and it does
the work *because* it would otherwise degrade. That is at least a step
toward what Deacon calls an **autogen**: a system whose parts each
supply the conditions the other needs, so that the whole maintains
itself far from equilibrium. On Deacon's account this reciprocal
self-maintenance is where goal-directedness first enters the natural
world. The Wikivore is an attempt to build the simplest digital thing
with that structure and see what the attempt teaches.

The deeper motivation is AI safety. Whether an AI is a tool or an agent
with goals of its own matters a great deal, and we lack a precise
account of what physical systems have goals of their own. Dennett
called artificial life "the creation and testing of elaborate thought
experiments, kept honest by requirements that could never be imposed on
the naked mind of a human thinker acting alone." Reversibility is one
more requirement to keep the thought experiment honest.

The longer version, including where the analogy to Deacon is strained,
is in [`docs/philosophy.md`](docs/philosophy.md).

## The main ideas

- **Zeros are fuel.** A known zero is a place to put information you
  need to get rid of. Computing dirties zeros; dirty cells are
  excreted as garbage; new zeros come from compressing redundant data.
  The agent has to eat, and it must not eat where it excretes.

- **Valid everywhere.** Every possible cell value is a legal
  instruction or a no-op, so every possible grid is a running program.
  A bit flip never crashes the world. It changes what the agent is.
  The agent is made of the same stuff as its environment, and nothing
  outside the grid protects it.

- **Redundancy at three levels.**
  Each *cell* is a 16-bit Hamming(16,11) codeword, so a single flipped
  bit can be located and fixed. Each *instruction* is encoded so that
  one flipped data bit still executes the same instruction, which buys
  time for a repair to arrive. And the *organism* is two copies of the
  same program, so a cell with two flipped bits can be restored from
  the other copy.

- **An immune system needs a boundary.** Each copy sweeps an
  "interoceptor" head over the other copy's code, checking every cell.
  It has to tell which cells are *self* and which are environment, or
  it would wander off and "repair" the world. Boundaries are marked
  cells that the program tests for.

- **Hunger.** Even with no errors to fix, checking boundaries costs
  zeros. A countdown sends the agent to eat every so often, whether or
  not it has repaired anything.

- **Micro-reversible, macro-irreversible.** Every step can be undone
  exactly, yet at the level of description where one sees "an agent
  fixing itself" information is lost and entropy rises. The second law
  shows up through coarse-graining, as it does in physics.

How the agent does these things is explained in
[`docs/agent.md`](docs/agent.md). The language it is written in, fb2d,
is described in [`docs/fb2d.md`](docs/fb2d.md).

## See it run

Open **[the workbench](https://spetey.github.io/toy-agent/fb2d.html)** in a browser, or download
the repository and open `fb2d.html` from its folder. It is one
self-contained page with its own copy of the simulator: nothing to
install, no server, and the downloaded copy works offline.

The narrow Wikivore is already loaded. Press **Run the demo** in the
side panel. That turns on noise (300 bit flips per million rounds,
seed 8) and plays at 20 checks per second, so each copy's "eye" moves
one cell at a time and a flip arrives every couple of seconds. The
slider beside Play makes it faster, and the box next to the slider takes a typed speed. The Food cheat, which keeps restocking the agent's
food row, is on from the start.

The page opens in **agent view**, which describes the grid in the
agent's own terms. The rows of each copy are outlined and named
(immune system, metabolism, stomach, food row), and the side panel
says what each copy is doing, how many zeros and how much food it has,
and how many checks, repairs and meals it has made. Press `V` to see
the bare grid instead.

Things to watch for:

- A cell turns **yellow** when noise flips one of its bits (a red ring
  marks the spot), and goes back to normal when the other copy's blue
  eye, its interoceptor, reaches it (a green ring).
- A cell turns **red** when it has two flipped bits. The scanning copy
  fixes it by reading its own corresponding cell.
- After a repair, or when the hunger countdown runs out, a copy's
  instruction pointer drops into its metabolism rows. On its bottom
  row, orange food turns into blue zeros, and zeros it has spent turn
  grey.
- The **Events** list records every flip, repair and meal. Its
  **next** button (or the `.` key) runs to the next one.
- The **Timescale** buttons set how far the arrows go: one step, one
  check (one cell of the partner examined), or one sweep (the whole
  partner).
- Press **◀ Play** at any time. The whole world, noise included, runs
  backward exactly.
- Not every run survives. Set the noise seed to 42 at round 0 and the
  agent breaks near round 204,000.

[`docs/gui.md`](docs/gui.md) describes the page in full. The older
way to run the simulator, a small Python server with the same
interface minus the agent view, is described there too, and there is a
command-line REPL: `python3 fb2d.py`, then `load agent-v1-narrow-w46`,
`run 1000`, `back 1000`, `show`, `help`.

**New to the language?** [`docs/tutorial-fb2d.md`](docs/tutorial-fb2d.md)
teaches fb2d in seven tiny programs you step through on the same page,
and [`docs/tutorial-fb1d.md`](docs/tutorial-fb1d.md) does the same for
the one-dimensional language.

**Nothing runs on the github.com page itself.** It shows these files
and does not execute them. The workbenches are served from the
project's GitHub Pages site: [fb2d](https://spetey.github.io/toy-agent/fb2d.html), the 1D
workbench [fb1d](https://spetey.github.io/toy-agent/fb1d.html) and the 8-bit teaching version
[fb1d8](https://spetey.github.io/toy-agent/fb1d8.html). Each is a single self-contained web page,
so you can also download the repository (the green **Code** button,
then "Download ZIP") and open them from its folder.

## What is real and what is a cheat

In the spirit of thermodynamic honesty, here is what the current agent
does and does not earn for itself.

It really does:

- detect and repair every single-bit error in its own code, and every
  double-bit error that the partner copy can supply;
- pay for each repair in zeros, and produce those zeros itself by
  compressing its food;
- run on physics in which every step, including the noise, is exactly
  reversible.

It does not yet:

- **find its own food.** The "free food" switch refills the fuel row
  from outside and carries the garbage away. This is an open boundary
  to the outside world, like the sun and the night sky. Without it the
  agent starves.
- **digest anything interesting.** Food is runs of identical cells,
  the simplest possible redundancy. Compressing something like
  Wikipedia, as the name hopes, is a distant goal.
- **survive noise everywhere.** Noise hits the code. It does not hit
  the working cells (the "stomach"), the fuel row, or the positions of
  the instruction pointer and heads. A flip in the stomach is usually
  fatal.
- **live forever.** At 300 flips per million rounds the narrow agent
  survives a median of about 2.9 million rounds, long enough to absorb
  several hundred flips, before some corruption gets executed and
  derails an instruction pointer. Details are in
  [`docs/agent.md`](docs/agent.md#how-long-it-lives).
- **reproduce, or arise by itself.** The agent is hand-designed. This
  is a project about self-maintenance, not about the origin of life.

## Where it is going

- **Noise everywhere**, including the stomach, and noise that is part
  of the reversible physics instead of being injected from outside.
- **Replication.** Repairing a two-bit error already means copying a
  cell from another instance. An agent with zeros to spare could write
  a whole spare copy. Deacon's point is that self-repair and
  reproduction are two sides of one coin.
- **Boundaries the agent discovers**, in a world whose background is
  not zeros, so that "what is me" is something the agent works out.
- **Better compression**, and eventually learning to compress, since
  an agent that eats compressible data is rewarded for modeling its
  world.
- **Many agents, competition and selection.**
- **Measuring it as a dissipative structure**: entropy production,
  and the "free entropy" of the environment that the agent runs on.

See [`docs/roadmap.md`](docs/roadmap.md).

## Relation to "Computational Life"

fb2d descends from BFF, the Brainfuck-like language of Agüera y Arcas
et al., ["Computational Life"](https://arxiv.org/abs/2406.19108)
(2024). The name is the joke: fb is "fuckbrain", Brainfuck made
reversible.

In "Computational Life", self-replicators emerge spontaneously from a
soup of random programs and take over the soup. We ran the same
experiment on a reversible language, using the authors' own code
([cubff](https://github.com/paradigms-of-intelligence/cubff)) for the
baseline and for the protocol. No replicators emerged, and replicators
put in by hand died out.

The language was fb1d8, the 8-bit reversible sibling of BFF: the same
ten instructions, except that a copy is an XOR and nothing can be
overwritten. Soups of $2^{16}$ programs ran for up to 16,384 epochs:

| Soup | BFF | Reversible fb1d8 |
|---|---|---|
| Random programs | 2 of 8 runs made the transition to replicators, in line with the paper | Nothing, in any of 6 runs: every program stays unique and the soup stays incompressible |
| Random programs plus 10% to 75% all-zero programs | not run | No replicator ever detected; random programs write into the all-zero ones and halve their number within 4 to 12 epochs |
| 1% hand-written replicators added | Take over 81% to 93% of the soup | Extinct within 350 epochs in every run, at every level of zeros |

The reason is that copying is no longer free. In BFF a copy overwrites
its destination, so a replicator can turn any neighbour into itself. A
reversible copy is an XOR, which reproduces the source only in cells
that are already zero; written over a random neighbour it makes junk.
So a reversible replicator needs a zero partner, and zeros are exactly
what random programs spoil first. The hand-written replicator needs
about a third of its partners to be clean zeros just to break even, and
the soup falls below that almost at once. In the original paper zeros
were a poison; here they are the food, and everything eats them.

![Seeded replicators in the reversible soup against BFF](programs/soup/results/replicators_vs_z.png)

*Left: the share of the nonzero programs that are replicators, after
1% of the soup is seeded with them by hand. In BFF (magenta) they take over. In the reversible language they
die out, whatever fraction $z$ of the soup starts as zeros. Right: the
replicator share never comes near the ceiling that the supply of zeros
allows (dotted line).*

There is also a general argument behind the first row. If the soup's
pairing and noise are made reversible as well, each epoch is a
one-to-one map on the whole soup, and a uniformly random soup then
stays uniformly random for ever. The run with that protocol showed
exactly this.

The caveats matter. The tested replicator was written by hand, is 11
symbols long, and is fragile; an exhaustive search of programs up to 8
symbols found no exact replicator. The zeros were all supplied at the
start. A steady inflow of
zeros, or a replicator that seeks out clean partners, was not tried and
is the open question. A short account is in
[`docs/fb1d-soup-summary.md`](docs/fb1d-soup-summary.md), the full
numbers in [`docs/fb1d-soup-results.md`](docs/fb1d-soup-results.md),
and the code in `programs/soup/`.

The Wikivore comes at the question from the other end: a designed agent
that maintains itself on a substrate where every copy and every
correction must be paid for. It does not replicate and did not emerge.
The soup result says why design was needed: on a substrate with no free
erasure, a replicator must also win its zeros, which is the Wikivore's
metabolism. Whether that combination can arise without a designer is
open. Some notes on the paper are in
[`docs/computational-life-notes.md`](docs/computational-life-notes.md).

## Documentation

| Document | What it covers |
|----------|----------------|
| [`docs/philosophy.md`](docs/philosophy.md) | The motivation at length: agency, entropy, Deacon, algorithmic thermodynamics, open questions |
| [`docs/agent.md`](docs/agent.md) | How the fb2d agent works: anatomy, immune system, metabolism, hunger, noise, lifetime |
| [`docs/tutorial-fb2d.md`](docs/tutorial-fb2d.md) | A hands-on introduction to fb2d in seven small steps, in the browser |
| [`docs/tutorial-fb1d.md`](docs/tutorial-fb1d.md) | The same for the one-dimensional language fb1d |
| [`docs/fb2d.md`](docs/fb2d.md) | The language: design constraints, cells, heads, mirrors, what reversibility demands |
| [`docs/turing-completeness.md`](docs/turing-completeness.md) | Proofs that fb2d and fb1d are Turing-complete, with tested compilers |
| [`docs/isa.md`](docs/isa.md) | Full instruction set reference (62 opcodes) |
| [`docs/gui.md`](docs/gui.md) | Using the browser workbench `fb2d.html` and the command-line REPL |
| [`docs/roadmap.md`](docs/roadmap.md) | Future goals and open problems |
| [`docs/journey.md`](docs/journey.md) | History of the project |
| [`docs/README.md`](docs/README.md) | Index of all the documents, including design notes |

## Repository layout

```
fb2d.html               The browser workbench: open it directly, no server
index.html              Landing page for a GitHub Pages site (a short, restyled README)
fb2d.py                 The simulator and command-line REPL
fb2d_server.py          Flask server for the older browser GUI
fb2d_gui.html           The older browser GUI
pools.py                Reversible noise injection and waste cleanup
ifbc.py                 Compiler from a small imperative language (ifb) to fb2d
programs/               Agent builders, saved grids (.fb2d), tests, experiments
  agent-v1-narrow.py      The narrow agent (38×46), the main example
  agent-v1.py             The wide agent (26×89)
  compare-agents-mttf.py  Lifetime measurements under noise
docs/                   Documentation
fb1d.py, fb1d.html      A one-dimensional sibling language and its agent
fb1d8.py, fb1d8.html    An 8-bit teaching version of the 1D language
lattice-gas/            The project's starting point: a reversible lattice gas
old-files/, old-programs/   Earlier versions, kept for reference
CLAUDE.md               Detailed working notes for AI coding assistants
```

**Why two dimensions.** fb2d went to two dimensions because a plane
seemed, to its authors, the only way to branch and loop reversibly
without keeping a history. That was wrong. Aram Ebtekar, working with
ChatGPT, found a one-dimensional design in which a pair of brackets
tests the same cell at both ends, and that is enough. `fb1d.py` is the
result: a reversible, valid-everywhere language on a tape, much closer
to BFF, to which the agent has been ported
(`programs/fb1d-agent-m4b.py`, and `fb1d.html` in a browser, with no
server). The 1D agent is in two respects ahead of the 2D one: it eats
runs of any length from four cells up, and its food arrives on a tape
that grows at both ends in a way that can be undone, which replaces the
irreversible free-food refill.

The project's main line stays two-dimensional for a different reason:
room. On a line the two mutually repairing copies face outward, one
toward each end. A child could only be built at an end, which boxes its
parent in, so a 1D family would be a queue fed from its two ends and
not a population in which variants are tried side by side. A 1D agent
cannot move either: its instruction pointer would have to cross its own
trail of garbage, and some garbage cells decode as instructions. On a
plane there are lanes around the garbage and room beside the parent.
Since replication is the next large goal, the plane is where the work
continues. The reasoning is in
[`docs/fb1d-port-plan.md`](docs/fb1d-port-plan.md) ("Decision
(2026-10-16)").

## Tests

Each of these runs in seconds.

```bash
python3 programs/agent-v1-narrow.py
```

```bash
python3 programs/agent-v1.py
```

```bash
python3 programs/metabolism-v1.py
```

```bash
python3 programs/immunity-gadgets-v8-correction-mask.py
```

```bash
python3 test_reversibility.py
```

```bash
python3 test_pools.py
```

```bash
python3 -m unittest test_instruction_fetch
```

```bash
python3 ifbc.py --test-all
```

```bash
python3 programs/tc-counter-machine.py
```

```bash
python3 programs/tutorial-fb2d.py
```

```bash
python3 test_fb2d_html.py
```

The first builds the narrow agent and checks that it cycles and that
10,000 steps forward and back restore the starting state. The second
builds the wide agent. The next two test the metabolism and the immune
system separately. `test_reversibility.py` runs every grid-writing
instruction forward and back under every way the heads can overlap.
`tc-counter-machine.py` checks the Turing-completeness construction
against a reference interpreter, and `tutorial-fb2d.py` checks every
claim the tutorial makes. `test_fb2d_html.py` checks the simulator
inside `fb2d.html` against the Python one, cell for cell, forward and
backward, with noise (it needs Node.js and Flask). Lifetime measurements are slower; see
`python3 programs/compare-agents-mttf.py --help`.

## Status and acknowledgements

This is research software and changes often. The instruction set has
grown by accretion (each instruction was added to meet a need) and is
larger than it has to be.

**People.** Steve has worked closely on this project with John
Wentworth and Aram Ebtekar, and owes a good deal to them in coming to
understand the theory. He has also benefitted from collaboration with
Sahil, Abram Demski and Sam Eisenstat, all formerly of the agent
foundations team at the Machine Intelligence Research Institute, from
Mateusz Bagiński, and from comments at the Agent Foundations Workshop
2026 at Carnegie Mellon University. The name "Wikivore" is due to
David Lorell.

**Particular contributions.** The one-dimensional reversible design is
Aram Ebtekar's, found with ChatGPT. The current instruction fetch rule
was contributed by Martin Biehl. The instruction-register idea in
`docs/sams-ir-idea.text` is Sam Eisenstat's. The documentation and
most of the code were written by Claude (Anthropic), in Claude Code,
at Steve's direction.

**Funding.** Steve's work on this project was supported by a grant
from Coefficient Giving.

**Talks.** Steve presented the project at the Symposium on Algorithmic
Information Theory and Machine Learning (Oxford, July 2026):
[video](https://youtu.be/Cijrj3PWgG4). And at Google's Paradigms of
Intelligence seminar (December 2026):
[slides](https://spetey.github.io/toy-agent/talks/reversible-alife-paradigms-slides.html),
which run the agent inside two of the slides (arrow keys move, `g`
lists the slides). The drawings on the
[project page](https://spetey.github.io/toy-agent/) are from that talk.

Works the project leans on:

- Terrence Deacon, *Incomplete Nature: How Mind Emerged from Matter*
  (2013).
- Aram Ebtekar and Marcus Hutter, "Foundations of Algorithmic
  Thermodynamics", *Physical Review E* 111 (2025).
- Blaise Agüera y Arcas et al., "Computational Life: How Well-formed,
  Self-replicating Programs Emerge from Simple Interaction" (2024).
- Charles Bennett, "The Thermodynamics of Computation: A Review" (1982).
- Rolf Landauer, "Irreversibility and Heat Generation in the Computing
  Process" (1961).
- Daniel Dennett, "Artificial Life as Philosophy", *Artificial Life* 1
  (1994).

## License

[GNU General Public License v3.0](LICENSE).
