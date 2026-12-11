# Why a reversible agent? The philosophical motivation

*Written by Claude from Steve's notes, talk and paper drafts. The
argument is his. The wording is Claude's, and so are three of the
reservations near the end: on redundancy versus reciprocity, on the
noise-free executor, and on the arrow of time.*

This document explains what the Wikivore is for. The
[README](../README.md) has the short version; the mechanics are in
[agent.md](agent.md).

## The question

What is it for a physical system to have goals of its own?

The question matters practically. An AI that is a tool is dangerous
only through the choices of the people who use it. An AI that is an
agent, with ends of its own and the competence to pursue them against
obstacles, is a different kind of thing. To say which systems are
which, we need an account of what John Haugeland called "giving a
damn": what makes some outcomes matter *to* a system, as opposed to
mattering to its designers or observers.

One family of answers, running from Schrödinger through Maturana and
Varela, Kauffman, and most recently Terrence Deacon, says that the
root of goal-directedness is **self-maintenance against decay**. The
first thing that is good or bad *for* a system is whatever keeps it in
existence or ends it. This project takes that answer seriously enough
to try to build the simplest digital thing that fits it.

## Agency, organization, and entropy

The argument starts from three plain observations.

1. An agent is organized. A system in a maximally disordered state is
   not an agent of any kind.
2. Organization is low entropy. An organized state is one of
   relatively few among the many states its parts could be in.
3. We live in a world where total entropy does not decrease. So an
   organized system is always exposed to processes that would
   disorganize it.

It follows that an agent cannot just *sit* in its low-entropy state,
as a crystal does. It has to keep restoring that state, and restoring
order somewhere means exporting disorder somewhere else. To do that it
needs a supply of low entropy from its environment. Schrödinger put
this in *What Is Life?* by saying that an organism "feeds upon
negative entropy". The fundamentally scarce resource for an agent in a world
like ours is low entropy.

## Thermodynamic honesty

Digital systems have entropy too, in the senses defined by Shannon and
by Kolmogorov. Ebtekar and Hutter's "Foundations of Algorithmic
Thermodynamics" argues that the connection to physical entropy is
tight, not a loose analogy: thermodynamic entropy can be treated as a
kind of information-theoretic entropy.

Yet most artificial life ignores the constraint. Its substrates allow
*irreversible* operations, where the previous state cannot be recovered
from the current one. The simplest is erasing a bit. Setting a bit to 0
destroys the information of whether it was 0 or 1.

Erasure is at the heart of what living things do:

- **Error correction.** A repetition code corrects both `011` and
  `101` to `111`. Afterward nothing records which error occurred.
- **Reproduction.** Copying your code into a new location overwrites
  whatever was there.

Landauer showed that erasing one bit must dissipate at least
$kT \ln 2$ of energy. A substrate that lets its creatures erase for
free is supplying them with free energy without saying so. This is a
central complaint in Deacon's *Incomplete Nature*:

> ... while the field of A-Life has had an explosive and productive
> growth in the decades since [von Neumann's] death, little progress
> has been made toward implementing this idea in kinetic terms. The big
> difference is, of course, that the production of computer code is
> entirely parasitic on the physical work done by the computer
> mechanism. Issues of component synthesis, access to free energy and
> substrates, and translating the instructions into actions can thus be
> entirely bracketed from consideration.

Call a substrate **thermodynamically honest** if it does not hide this
cost. The cleanest way to be honest is to make the substrate
*reversible*: every state has exactly one possible predecessor, so no
information is ever destroyed. (Our own fundamental physics appears to
be like this.)

## What reversibility forces

On a reversible substrate, an operation that looks like erasure has to
be implemented as *moving* the unwanted information somewhere else.
Take erasing one bit. The map

$$0 \mapsto 0, \qquad 1 \mapsto 0$$

is not reversible, because two inputs give the same output. With a
second, "ancillary" bit that starts at 0, we can do this instead:

$$00 \mapsto 00, \qquad 10 \mapsto 01$$

The first bit is now reliably 0, and the information has moved into
the second bit. This is just a swap. But it only works if the second
bit really was 0 to begin with.

So a reversible agent needs a reserve of cells it can *trust* to be
zero. Each irreversible-looking act, such as a correction or a
conditional branch that must forget where it came from, spends some of
that reserve and leaves behind "garbage": cells holding information
the agent no longer wants. A reserve of known zeros plays the role of
free energy. It is the analog of the "fuel tape" in Bennett's analysis
of the thermodynamics of computation.

Where do new zeros come from? From **compression**. A string with
redundancy can be reversibly rewritten as a shorter description plus a
run of zeros. In the agent's simple case, a run of identical cells
`AAAAAAAA` becomes one `A` and seven zeros, by XORing a reference copy
into each of the others. (A value XORed with itself is zero, and XOR
is reversible as long as the reference is kept.) Incompressible data
yields nothing.

This means the agent's environment has an objective food value: roughly
the gap between its length and the length of its shortest description
(its Kolmogorov complexity). One might call it *free entropy*. Nothing
energy-like was stipulated. The only conserved quantity in the system
is information, and the need for fuel follows from that.

The metabolism is doing a kind of arbitrage between two pools. It
takes uncertainty out of a low-entropy pool (compressible food) and
puts it into a high-entropy pool (incompressible garbage), and it
keeps the difference as usable zeros. John Wentworth calls this
pattern a *generalized heat engine*. Here it runs on purely
informational resources.

## Deacon's autogen

Deacon's *Incomplete Nature* tries to say how end-directedness could
arise in a world of ordinary physical causes. He distinguishes three
levels of dynamics.

- **Thermodynamic** processes run toward equilibrium by themselves. A
  hot cup cools.
- **Self-organizing** ("morphodynamic") processes produce order while
  a flow of energy passes through them. Convection cells and
  snowflakes are examples. They are organized, but they do nothing to
  keep themselves going. When the flow stops, so do they.
- **Self-maintaining** ("teleodynamic") processes are organized so as
  to preserve the very conditions that make them possible.

His minimal example of the third kind is the **autogen**. It couples
two self-organizing chemical processes. One is a set of molecules that
catalyze each other's production. The other is the self-assembly of a
shell, like a virus capsid, from a by-product of the first. Each
supplies what the other lacks. Catalysis produces the shell material;
the shell keeps the catalysts together so they do not diffuse away. If
the shell is broken, the catalysts spill out, catalysis resumes where
raw materials are available, and new shells form around the catalysts.
The system repairs itself, and in repairing itself it may produce more
than one copy. For Deacon this is the first appearance of something
that can be *better or worse off*, and so the first appearance of
function and of ends.

Two points from Deacon guide this project.

1. What makes the autogen special is **reciprocal dependence**: each
   process produces the boundary conditions the other needs.
2. **Self-repair and reproduction are two sides of the same coin.**
   Both are the system reconstituting its own form.

## How the Wikivore maps onto this

The Wikivore has two functional parts.

- An **immune system** scans the agent's code for errors and corrects
  them. It consumes zeros.
- A **metabolism** goes into the environment, compresses food, and
  brings back zeros. It is code, and so needs the immune system to
  stay intact.

Each provides the precondition for the other, against an environment
that pushes entropy up:

| | Deacon's autogen | The Wikivore |
|---|---|---|
| What decays | Catalysts diffuse apart | Code is corrupted by bit flips |
| Process 1 | Reciprocal catalysis | Metabolism: compress food into zeros |
| Process 2 | Shell self-assembly | Immunity: error correction of the code |
| What 1 gives 2 | Shell material | Zeros to compute corrections with |
| What 2 gives 1 | Containment, so catalysis can continue | Intact code, so metabolism can continue |
| Resource | Chemical free energy, substrates | Compressible data |
| Waste | Heat, spent substrate | Garbage cells |
| Boundary | The shell | Marker cells tested by the immune scan |

The organization persists because of the work it performs, and the
work is performed because the organization would otherwise degrade.

The agent also bears out Deacon's second point without having been
designed to. To fix a cell with two flipped bits, the error-correcting
code is not enough, and the agent has to copy the cell from a second
instance of itself. That copying ability is most of what replication
requires. An agent with zeros to spare could keep spare copies of its
cells elsewhere, and enough spare cells make another agent.

## Lessons from building it

Dennett described artificial life as "the creation and testing of
elaborate thought experiments, kept honest by requirements that could
never be imposed on the naked mind of a human thinker acting alone."
Here are some things the requirements taught.

- **Reversibility constrains everything.** A loop cannot simply
  repeat. If the state after the third pass looked the same as after
  the second, the step back would be ambiguous. Every iteration must
  leave a breadcrumb, and every breadcrumb costs a zero.
- **Eating and excreting are not optional**, and they have to happen
  in different places. Much of the design effort went into managing
  which cells are known to be zero at which moments.
- **Redundancy has to go all the way down.** Error-correcting the
  cells was not enough: at first, one flipped bit could turn an
  instruction into a different one, and the whole repair routine must
  run correctly to fix a single cell. The instruction encoding needed
  its own redundancy, and then the organism needed a second copy.
- **A self needs a boundary.** Like a biological immune system, the
  agent's has to distinguish its own cells from everything else. That
  was not planned as a feature. It came up as a requirement. The
  boundary is made of ordinary cells, so it can be corrupted, and a
  corrupted boundary could in principle take in new material.
- **Too little noise can starve the agent as surely as too much.**
  In the first design the agent ate only after a repair. In a quiet
  environment it slowly spent its zeros on boundary checks and died
  without ever eating. Hence the hunger timer.
- **Macroscopic irreversibility comes back.** Every step is
  reversible, but if you describe the system at the level of "a gadget
  that fixes its errors" and ignore the garbage, information is lost
  at each correction and entropy increases. This matches the multibaker
  maps in Ebtekar and Hutter, where a deterministic system keeps all
  information in its microstate and still loses it from the
  macrostate. More on this in [theory-notes.md](theory-notes.md).

## Open questions, and where the analogy is strained

The claim made for the Wikivore is modest: it is a step toward the
reciprocal dependence Deacon describes, on a substrate that respects
the constraint he says artificial life ignores. Several things stand
between it and a real digital autogen.

- **Designed, not self-organized.** Deacon's autogen couples two
  processes that each arise spontaneously. The Wikivore's two parts
  are engineered mechanisms that would never form by themselves. The
  reciprocity is present; the spontaneity is absent. Whether
  self-maintaining organization can *emerge* on a reversible substrate
  is a separate and harder question.
- **Two kinds of reciprocity.** The agent is two copies, A and B, that
  repair each other. That is redundancy: two instances of the same
  thing. The dependence between metabolism and immunity is the one
  that resembles Deacon's, since those are different processes each
  supplying the other's precondition. The two should not be confused.
- **Parts of the agent are exempt.** Noise currently strikes only the
  code. The working cells, the fuel, and the instruction pointer and
  heads themselves are not exposed. The instruction pointer is like a
  frictionless particle that always moves forward and is never
  disturbed. So the agent still gets something for free from its
  "computer mechanism": a perfectly reliable executor.
- **The arrow of time is put in by hand.** The dynamics are
  reversible, but the world is always stepped forward, and noise and
  food come from outside. A closed, finite, reversible world must
  eventually return to its starting state (Poincaré recurrence), so
  lasting self-maintenance is only possible in a system open to a
  source of low entropy and a sink for high entropy. At present the
  source and the sink are simulator switches.
- **Is self-maintenance enough for goals?** Even a perfect digital
  autogen would leave open whether reciprocal self-maintenance is
  sufficient for something to matter to a system, or only necessary.
  The project does not settle that. It aims to make the question
  concrete enough to argue about.
- **What should be measured?** It would be good to treat the agent as
  a dissipative structure and measure its entropy production rate, and
  to have a number for how far it is from equilibrium.

## Related work

Other attempts to tie agency to thermodynamics include Kolchinsky and
Wolpert's account of semantic information as the information a system
needs in order to stay out of equilibrium, and Aguilera and
Barandiaran's "Thermina", a minimal model of autonomous agency in
stochastic thermodynamics. The language descends from the BFF of
Agüera y Arcas et al., whose "Computational Life" shows
self-replicators emerging spontaneously on an irreversible substrate.
The same experiment on a reversible language produced none, because a
reversible copy needs zeros and random programs spoil them first; the
README says more, and how the two projects relate.

## A talk

Steve presented this argument and the agent at the Symposium on
Algorithmic Information Theory and Machine Learning (Oxford, July
2026): [video](https://youtu.be/Cijrj3PWgG4).

## References

- Aguilera, M. and Barandiaran, X. E. (2024). Thermina: A minimal
  model of autonomous agency from the lens of stochastic
  thermodynamics. *ALIFE 2024*.
- Agüera y Arcas, B., et al. (2024). Computational life: How
  well-formed, self-replicating programs emerge from simple
  interaction. arXiv:2406.19108.
- Bennett, C. H. (1982). The thermodynamics of computation: a review.
  *International Journal of Theoretical Physics* 21(12): 905–940.
- Deacon, T. W. (2013). *Incomplete Nature: How Mind Emerged from
  Matter*. W. W. Norton.
- Dennett, D. C. (1994). Artificial life as philosophy. *Artificial
  Life* 1(3): 291–292.
- Ebtekar, A. and Hutter, M. (2025). Foundations of algorithmic
  thermodynamics. *Physical Review E* 111: 014118.
- Haugeland, J. (1979). Understanding natural language. *Journal of
  Philosophy* 76(11): 619–632.
- Kauffman, S. A. (2000). *Investigations*. Oxford University Press.
- Kolchinsky, A. and Wolpert, D. H. (2018). Semantic information,
  autonomous agency and non-equilibrium statistical physics.
  *Interface Focus* 8(6).
- Landauer, R. (1961). Irreversibility and heat generation in the
  computing process. *IBM Journal of Research and Development* 5(3):
  183–191.
- Maturana, H. R. and Varela, F. J. (1980). *Autopoiesis and
  Cognition*. D. Reidel.
- Schrödinger, E. (1944). *What Is Life?* Cambridge University Press.
- Wentworth, J. Generalized heat engine.
  <https://www.lesswrong.com/posts/uKWXktrR7KpbgZAs4/generalized-heat-engine>
