# Documentation index

*The documents here were written by Claude, Anthropic's AI model,
working with Steve, whose project this is. Where they state the
philosophical argument they draw on his notes, talks and drafts.*

Start with the project [README](../README.md). Then:

## The main documents

| Document | Read it for |
|----------|-------------|
| [philosophy.md](philosophy.md) | Why the project exists: agency and entropy, thermodynamic honesty, Deacon's autogen, what the agent does and does not show |
| [agent.md](agent.md) | How the fb2d agent works: anatomy, the immune cycle, metabolism, hunger, the noise model, measured lifetimes |
| [tutorial-fb2d.md](tutorial-fb2d.md) | Learning fb2d by doing: seven tiny programs to load and step through in `fb2d.html` |
| [fb2d.md](fb2d.md) | The language: its four requirements, the execution model, cells and codes, what reversibility demands |
| [isa.md](isa.md) | The instruction set reference: every opcode with exact semantics, read rules, and guards. Also as [isa.html](isa.html) and [isa.pdf](isa.pdf) |
| [gui.md](gui.md) | Using the browser page `fb2d.html` (agent view, controls, colors, editing), the older server GUI, and the command-line REPL |
| [roadmap.md](roadmap.md) | Future goals and open problems |
| [journey.md](journey.md) | The history of the project in order |

## Theory

| Document | Read it for |
|----------|-------------|
| [theory-notes.md](theory-notes.md) | Microscopic reversibility and macroscopic information loss; Landauer; Poincaré recurrence |
| [turing-completeness.md](turing-completeness.md) | Proofs that fb2d and fb1d are Turing-complete: reversible counter machines as mirror circuits, and Brainfuck with a history tape |
| [tc_proof_sketch.md](tc_proof_sketch.md) | The earlier, unverified sketch (superseded), kept for its discussion of why a blank background is needed |
| [computational-life-notes.md](computational-life-notes.md) | Notes on Agüera y Arcas et al., "Computational Life", and how fb2d relates to BFF |

## Design notes

These record how particular pieces were worked out. They were written
at the time and some describe versions that have since been replaced.

| Document | Subject |
|----------|---------|
| [i-opcode-design.md](i-opcode-design.md) | The `I` (syndrome) and `V` (correction mask) instructions |
| [barrel-shifter-correction.md](barrel-shifter-correction.md) | Hamming correction built from rotations and XORs, before `V` existed |
| [nested-loops-notes.md](nested-loops-notes.md) | Reversible loops, breadcrumbs, and nesting |
| [interleaved-gadget-design.md](interleaved-gadget-design.md) | An alternative layout with the two copies interleaved row by row (not built) |
| [prefix-encoding-design.md](prefix-encoding-design.md) | Variable-length integers for unbounded arithmetic (explored, not adopted) |
| [fb2d-gui-notes.md](fb2d-gui-notes.md) | Early notes toward the browser GUI |
| [sams-ir-idea.text](sams-ir-idea.text) | Sam Eisenstat's instruction-register idea for reversibility in one dimension |

## The one-dimensional languages

| Document | Subject |
|----------|---------|
| [tutorial-fb1d.md](tutorial-fb1d.md) | Learning fb1d by doing: eight small examples to type into `fb1d.html` |
| [fb1d8_notes.md](fb1d8_notes.md) | fb1d8: a small 8-bit reversible, valid-everywhere language on a tape, and why it works |
| [fb1d-port-plan.md](fb1d-port-plan.md) | Porting the agent to one dimension: the 16-bit language, layout, milestones, open questions |
| [fb1d-m4-metabolism-design.md](fb1d-m4-metabolism-design.md) | Metabolism and hunger in the 1D agent, and eating runs of any length |
| [fb1d-soup-summary.md](fb1d-soup-summary.md) | The "Computational Life" soup on a reversible language, in four pages: the paper, what was expected, what was measured (no replicators). Also as [PDF](fb1d-soup-summary.pdf) |
| [fb1d-soup-results.md](fb1d-soup-results.md) | The full results: baseline, random soups, zero reservoirs, seeded replicators, the 16-bit pilot, what was not checked |
| [fb1d-soup-feasibility.md](fb1d-soup-feasibility.md) | The argument made before the experiment: a reversible copy needs zeros, and a reversible soup that starts random stays random |

## Older material

[old-docs/](old-docs/) holds references for earlier versions of the
language, kept for the record.

## For AI coding assistants

[`CLAUDE.md`](../CLAUDE.md) at the top of the repository is a dense
working reference: file-by-file notes, the instruction tables, layout
details, and a log of design decisions with the reasons for them.
