# The Wikivore: A Digital Deacon Autogen

## Instruction Fetch Rule (v1.17, raw opcode fetch)

Instruction fetch is `_PAYLOAD_TO_OPCODE[_CELL_TO_PAYLOAD_RAW[cell]]`:
read the 11 data bits of the cell as-is, then apply the [11,6,4] opcode
decoder. Both `step()` and `step_back()` use this rule, as do the CLI
and GUI instruction labels. The five parity bits never affect which
instruction executes. (v1.16 briefly ran a Hamming single-bit correction
on the instruction cell before the opcode decoder; v1.17, contributed by
Martin Biehl, removed it. See the Design Decisions Log for why it was
redundant.)

Cells are still 16 bits with Hamming(16,11) SECDED layout. The explicit
parity operations (`I`, `V`), parity-preserving arithmetic, and the
agent's repair program are unchanged. `R`, `L`, and `Y` still read their
rotation amount via `_CELL_TO_PAYLOAD[grid[CL]] & 15` (Hamming-decoded);
that is part of those instructions' operand semantics, not fetch.
See `docs/isa.md` for the exact read rules and
`python3 -m unittest -v test_instruction_fetch` for regression tests.

## Project Goal

Build a "toy agent" in a digital world that can resist its own degradation
by noise. The agent runs on **fb2d**, a reversible, Turing-complete,
valid-everywhere 2D programming language based on Google's BFF from the
Computational Life paper (itself based on Brainfuck).

The point of the reversible substrate is philosophical: on it, error
correction cannot erase information for free, so the agent must pay for
repairs with known-zero cells that it earns by compressing its
environment. That makes it a test case for Terrence Deacon's account of
agency as reciprocal self-maintenance against entropy. The human-facing
statement of this is the README and `docs/philosophy.md`; keep them in
step with any change to what the agent does or what the simulator
supplies for free (noise, food, waste removal).

## Key Properties

- **Reversible**: every state has a unique predecessor, inferred from state
  alone (no history needed). `step_back()` is purely deductive.
- **Valid everywhere**: every 16-bit cell value selects an opcode or NOP.
  Every grid configuration is a valid program state, even with invalid parity.
- **Turing-complete** on an unbounded grid: proved in
  `docs/turing-completeness.md` by compiling any reversible two-counter
  machine (Morita 1996, cited) to a static pattern of eight instructions
  (`/ \ & ( > < ] [`), counters being head distances from a `~` wall.
  Compiler and tests: `programs/tc-counter-machine.py`. fb1d is proved
  Turing-complete in the same document by compiling Brainfuck with a
  history tape under `b` (`programs/tc-brainfuck-fb1d.py`). Neither
  proof is formalized in a proof assistant. A fixed finite grid of
  16-bit cells has a finite state space; unbounded computation requires
  unbounded storage.

## Architecture

fb2d is a 2D reversible esoteric language where:
- Multiple instruction pointers (IPs) move on a toroidal grid, interleaved
  round-robin (IP0 steps, IP1 steps, IP0, ...). Each IP has independent
  heads (H0, H1, IX, CL, EX); the grid is shared.
- Mirrors (`/`, `\`) and conditional mirrors change IP direction
- Multiple heads (H0, H1, IX, CL, EX) per IP point into the grid for data access
- Code and data share the same surface (von Neumann architecture)

## Notation Convention

- `H0`, `H1`, `IX`, `CL`, `EX` = head *positions* (addresses)
- `[H0]`, `[H1]`, `[IX]`, `[CL]`, `[EX]` = *values* at those positions
- `H0++` = move head (e.g., East)
- `[H0]++` = increment cell value

## Files

### Core

- **`fb2d.py`** — The simulator. Interactive REPL with grid display,
  forward/reverse stepping, save/load. Run with `python3 fb2d.py`.
- **`fb2d.html`** — Standalone browser workbench for fb2d (2026-12-10;
  self-contained, open the file directly, no server; ★ the way to
  watch the agent). **Edited by hand**: there is no build step other
  than `embed_fb2d_examples.py` for the examples block. Three script
  blocks: `<script id="fb2d-examples">` (JSON: menu, grids, anatomy;
  rewritten in place by `embed_fb2d_examples.py`, never by hand),
  `<script id="fb2d-engine">` (DOM-free: tables, `Sim` with step and
  stepBack mirroring `fb2d.py`, `PyRandom` = Python's MT19937,
  `NoisePool`, `WastePool`, `World` (rounds, cheats, snapshots, and an
  `api(path, body)` that emulates `fb2d_server.py`'s endpoints), and
  `Watch`), and the GUI script (canvas, toolbar, side panel, edit
  mode; much of it lifted from `fb2d_gui.html`). If `fb2d.py`'s step
  semantics change, change the engine too and run `test_fb2d_html.py`.
  **Agent view** (the "abstraction layer", key `V`): for examples with
  an anatomy (the two agents and the v8 pair) the page outlines and
  names the organs, colours damage by comparison with the grid as
  loaded (yellow one bit, red two or more), draws the fuel row as food
  A-D / zeros / waste, and shows per copy what it is doing, gauges
  (zeros ready, food, waste, hunger countdown), counts (checks, sweeps,
  repairs, meals) and an event list. All of it comes from `Watch`,
  which observes from outside: a check = the IP back at its home cell
  and heading, a sweep = also IX on its home cell, a meal = the IP on
  the anatomy's meal cell, a repair = a `j` write whose result equals
  the pristine cell (otherwise a "bad write"), an escape = the IP in or
  beyond a wall row of its copy. Watch counts run backward with the
  world. Toolbar "Timescale" buttons step / check / sweep (keys 1 2 3;
  internally `unit` = round / check / sweep; "lap" without anatomy) set
  what the arrows and Play move by (a check unit also ends when another
  copy is home for the second time while the followed one is still
  away on a repair or meal: `atMark`, `r.seen`; going backward the run
  overshoots to the partner's previous visit and comes forward again,
  `r.cand`, so backward units stop exactly where forward ones do); "previous" / "next" on the Events
  list (`,` and `.`) run to the neighbouring flip, repair or meal.
  Rings (`drawRings`) cover the last 400 rounds when paused, 1.5 s of
  play when playing, at most 6. The world bar shows Food only for
  copies that eat, Waste only for copies that cannot, and is hidden for
  menu examples with no wall rows (`updateWorldBar`); a user's own grid
  gets all three. "Run the demo" sets the example's demo noise
  (narrow: 300 per 1M, seed 8, alive past 6M rounds; seed 42 breaks
  near round 204,000) and plays at 20 checks per second. Every example
  loads at 20 units of the timescale per second (`SPEED_DEFAULT`; Steve
  found faster defaults too fast). `speed` is the truth: the box
  `speedInput` takes any typed speed or `max`, the slider picks one of
  `SPEED_STOPS` (1 to 200). The `gotoRound` box (key `J`) runs to a
  typed round number in either direction (`goToRound`, a run with
  `rounds: true`). Event jumps (2026-12-15, `eventHit` / `stopsAt`):
  `Watch` pushes an `arrive` event when a copy first executes `I` with
  its eye on a damaged cell of its partner (once per visit; `bits` =
  flipped bits). The eye moves on the first step of a check, so a run
  to an `arrive` backs up to the round in which IX steps onto the
  cell: "an eye about to step onto a damaged cell" (`A`, `Shift+A`),
  "onto a cell with two flips" (`D`, `Shift+D`), and the Events list's
  previous / next (`,` `.`: arrive, repair, meal, death; flips only
  without anatomy). "a death" (`X`, `Shift+X`) runs to an `escape`
  event. `navSkip` keeps the next run from stopping at the same visit.
  A jump that finds its event sets the timescale to step (`r.hit` in
  `frame`; Steve asked for this). "Hover box" (bottom bar, key `H`,
  `setHover`) turns the pointer tooltip off for pointing during a
  talk; `cellInfo` in the bottom bar still names the cell. "Run the
  demo" turns it off without saving that to localStorage.
  Noise events carry `multi` (the cell then has two or more wrong
  bits). Seed 8: first double flip at round 453,766, eye about to
  reach it at 482,377. Seed 8: copy B dies at round 13,372,715
  (about 11 s of searching from the first double flip). Seed 42: copy A
  dies at round 203,841.
  **Conveyor** (2026-12-15, button and key `B`, on by default, for
  copies that eat, never in edit mode): `beltLayout` redraws each food
  row unrolled from the copy's newest waste cell (the "front"), which
  sits a quarter of the way along: waste to its left, then zeros, then
  food. It is a drawing only; the row is still a ring and the engine
  is unchanged except for `World.recycled` (per row, how many waste
  cells the Food cheat has turned into food), which says how many
  "ghost" waste slots to draw left of the front. Ghost slots, the fold
  (⋯, zeros left out so the food fits) and empty slots are not grid
  cells; `belts` maps a food row to its slot table, which the render
  loop and the hover tooltip both use. Details in `docs/gui.md`. On the bare grid, nonzero data cells are drawn as their
  payload number. `?load=name` opens an example.
- **`embed_fb2d_examples.py`** — Writes the examples block of
  `fb2d.html`: the grouped menu (`MENU`: 14 grids with labels,
  descriptions, demo noise settings), the grids from `programs/`, and
  the anatomy (organ rows, meal and hunger cells) computed from the
  agent builders' layout functions. Run it after rebuilding any grid
  in the menu; `--check` reports whether the page is up to date.
- **`test_fb2d_html.py`** — Checks `fb2d.html`'s engine (extracted and
  run in node) against the real Flask server through the same API
  calls: MT19937 vs `random.Random`, every `.fb2d` in `programs/`
  forward and back, the agents under noise with the cheats forward,
  back and forward again, settings changed mid-run, random grids,
  editing; plus the watcher (counts and events repeat exactly after a
  round trip, flips equal the noise pool's count, repairs restore
  pristine cells) and the examples block. Needs node and Flask.
  `python3 test_fb2d_html.py [--quick]` (~2 min, quick ~40 s).
- **`index.html`**, **`.nojekyll`** — Landing page for the GitHub Pages
  site (`spetey.github.io/toy-agent/`; Pages was turned on 2026-12-11,
  deploying from `main`, and the README, tutorials and gui.md link to
  the workbenches there). Self-contained, no
  scripts, styled like the workbench. It is a shorter, restyled README
  (hero, the argument in four cards, the loop diagram as inline SVG,
  main ideas, what is real and what is a cheat, the Computational Life
  table, links). Its run links are relative (`fb2d.html`, `fb1d.html`);
  its doc links are absolute to `github.com/.../blob/main/docs/`. **Keep
  it in step with `README.md`** whenever the README's claims or numbers
  change. `.nojekyll` (empty) makes Pages serve the files as they are;
  it must not exist without `index.html`, or the site root is a 404.
  The figures in "Why build this" (five steps: crystal / whirlpool /
  cell, Game of Life's three pasts, the paid-for repair, the Szilard
  tape, the fuel row, then the loop) and in "Computational Life" (two
  charts, XOR copy) are inline SVGs pasted from the talk slides
  (2026-12-17). They keep the slides' class names; the `.fig` rules
  recolour them to the workbench's convention (blue zeros, orange
  food, red errors and garbage). Each is one long line under a comment
  naming it.
- **`talks/reversible-alife-paradigms-slides.html`** — Steve's slides
  for Google's Paradigms of Intelligence seminar (2026-12-16), one
  self-contained page (keys in its header comment), linked from the
  landing page and the README. Its two demo slides load `../fb2d.html`
  with `?load=factorial` and `?load=agent-v1-narrow-w46`, so those
  example names and the page's place one folder below the workbench
  must stay. It calls the agent "the Logotroph". Steve's own copy
  lives outside the repository and points at the site's URL instead.
  The email address on the last slide is written by the page's script
  (element `mailto`) so the source does not hold it as one string;
  keep email addresses out of the repository's files in plain text.
- **`fb2d_server.py`**, **`fb2d_gui.html`** — The older server-backed
  GUI (Flask, port 5001). Same grid drawing, no agent view, lists
  every file in `programs/`. Kept working; `test_fb2d_html.py` uses the
  server as the reference.
- **`ifbc.py`** — Compiler from "intermediate fb" (ifb) to fb2d
  grid files. Supports variables, arithmetic, nested while loops, swap,
  zero, stream I/O. Run tests: `python3 ifbc.py --test-all`
- **`pools.py`** — Reversible virtual pools for waste cleanup and noise
  injection. WastePool provides infinite clean zeros (consumed via swap
  with dirty working-area cells). NoisePool provides deterministic,
  seed-based noise (rate-tunable flips per 1M rounds). Both are fully
  reversible for `step_back()`. Run tests: `python3 test_pools.py`
- **`fb1d.py`** — fb1d: the 16-bit Hamming extension of fb1d8 that
  hosts the 1D Wikivore (M1 to M4 of `docs/fb1d-port-plan.md` done).
  fb2d's cells and raw-payload fetch, heads a/b/ix/p per IP, ops
  `< > { } B A - + . , m I V j [ ] ( ) P Q ? ! % & U` (`( )` test tape[b]
  and `P Q` count on it, added in M2; `? !` and `% &` are the
  `a1[ ]a1` / `b1[ ]b1` families that enter on nonzero and repeat while
  zero, added in M4; `{ }` move b against / along the IP's `b_dir`
  flag and `U` flips it, added for M4c so two identical gadgets can
  face opposite ways), boundary cells as bracket-matching
  barriers, multi-IP, NoisePool noise over one address range or several
  equal-length blocks (`set_noise(..., blocks=[(lo, hi), ...])`, M3).
  The bracket match table is cached incrementally (sorted list of
  bracket and barrier addresses); edit the tape via `set_cell` / `flip`
  / `poke` or call `invalidate()`. Program text may also spell ops by
  readable names (`a< a>` `b< b>` `i< i>` `a- a+` `b- b+` `b^=a a^=b`
  `a^=i i^=a` `syn mask` `a0[ ]a0` `b0[ ]b0` `a1[ ]a1` `b1[ ]b1` `bflip`,
  space separated) with `#` comments; the cells are identical either
  way.  The fb1d op table is also in `docs/isa.md` ("fb1d: the 1D Subset").
  `Machine.insert` / `remove` splice cells in and out, moving the heads
  with their cells (the growing tape of M4c).
  REPL: `python3 fb1d.py` (`load immunity` for the M2 gadget, `load
  dual` for the M3 pair, `load agent` for the M4 agent, `load m4c` for
  the outward-facing pair, `load m4b` for the any-length-runs agent;
  `names` lists the names).
  Tests: `python3 fb1d.py --test [--long]`. Decisions and per-milestone
  model recommendations are in the port plan.
- **`programs/fb1d-agent-m4b.py`** — M4b: the M4c pair eating food
  runs of any length k ≥ 4 (★ current 1D flagship, 2026-11-26). Same
  layout, `b_dir`, growing tape and seam as M4c (imported from it), but
  M4's hunger lookahead, pass-end eat, unflag and dump moult are
  replaced by the per-consumption check of
  `docs/fb1d-m4-metabolism-design.md` ("Next: runs of any length"):
  before every move of `b` onto a fresh cell a check block tests
  whether that cell is food and, if so, eats the next run (walk to its
  first cell F, `r = v`, XOR the rest to zeros up to the next run's
  first cell M, restore M, back to F, `r = 0`, `b` to F+1, flag
  uncomputed by `(-)` from `b` standing on a zero, `P` makes F+1 the
  new `L = 1`). CHK2 (tests L+2, 29 ops) sits in M2's dirty block
  (`[ <IVj+ > CHK2 < }.,} > ]`, three copies), CHK (tests L+1, 27 ops)
  before the moult (`> CHK < }P`); 228 code cells per gadget (M4: 185),
  clean pass 8738 rounds. An eat leaves F = v and F+1 = 1 in the trail
  and nets k − 2 zeros, so k ≥ 4; 1-cell runs are fatal; no limit on
  corrections per pass other than food. Food: runs of random length
  4..12, values 189/250/380/639 with neighbouring runs different, no
  separators, a deterministic function of the distance from L0 via a
  32-bit LCG (`Food` class; the same sequence in `fb1d.html`), so
  growth stays reversible. `L = 1` at every pass start (`REST_L`);
  eats and corrections are counted when an IP fetches the first op of
  an eat / dirty block (`mark_ops`), which the MTTF harness and the
  workbench use. Tests (layout, clean passes with eats, an eat, runs of
  exactly 4 work and runs of 3 or 2 break on a correction's eat,
  growth with A's b wrapping past 0, every single-bit error, 20 and 60
  corrections in one pass with no zeros ahead, live partner cell, noise
  at 300 and 200 per 1M with growth, exact reversal across growth,
  starvation without growth): `python3 programs/fb1d-agent-m4b.py
  [--quick]`. MTTF: see the port plan, "M4b status".
- **`programs/fb1d-agent-m4c.py`** — M4c: the M4 agent on the
  opposite-facing pair (superseded by M4b, which imports its layout and
  growing tape). Layout
  `food <- zeros garbage L0 | sA gA rA | ~A~ ~B~ | sB gB rB | L0 garbage zeros -> food`:
  the same 185-cell program in both gadgets, A's stomach and fuel left
  of its code, A's `b` walking left (IP A built with `b_dir = -1`),
  both `ix` scanning the partner rightward as in M3. The tape grows
  with seeded food at both ends: heads wrap, so a `~` wall at the top
  of the tape is the seam where B's side ends and A's far cells begin
  (in reverse order); `grow(m, lay, i)` at an IP's pass start adds
  4K = 60 cells there when fewer than 3K = 45 lie ahead of that b,
  logged so `ungrow` / `step_back` shrink the tape exactly. No
  conveyor; the whole run is reversible. Tests (M4's list on the new
  layout plus growth with A's b wrapping past 0 and exact reversal
  across growth): `python3 programs/fb1d-agent-m4c.py [--quick]`.
  MTTF matches M4 seed for seed (port plan, "M4c status").
- **`programs/fb1d-agent-m4.py`** — M4: the M3 pair plus metabolism
  and hunger (both gadgets facing right, free-food conveyor; superseded
  by M4c but its program is what M4c runs). Stomach `[s g r]`; after `L` the
  fuel region holds zeros and then food in runs of K=15 identical cells
  (payloads 189/250/380/639). At every pass end the gadget looks d=15
  cells ahead of `b` and, if that cell is nonzero, eats one run: `b`
  walks to it, the run's value is copied into `r`, the run is XORed to
  zeros, the value is dumped into the moult cell (no extra fuel cell,
  no witness: the eat flag is uncomputed from `r`). One pass costs one
  zero, one correction two, one eat gives K. Free-food conveyor cheat
  (`free_food`): shifts the region so `b` is back at its first cell and
  refills the tail. Design: `docs/fb1d-m4-metabolism-design.md`. Tests
  (clean passes, an eat, every single-bit error, 7 vs 8 corrections in
  one pass, live partner cell, noise with free food at 200 and 300,
  exact reversal, starvation without the cheat):
  `python3 programs/fb1d-agent-m4.py [--quick]`.
- **`programs/fb1d-immunity-m3.py`** — M3: two M2 gadgets on two IPs
  correcting each other (immunity only). Each IP's `ix` scans
  the other's `~ code ~` block; the gadget code is M2's, unchanged.
  Layout `~ A ~ sA gA LA fuelA ~ B ~ sB gB LB fuelB`. Tests (clean
  lockstep passes, every single-bit error in both blocks, errors in
  both blocks at once, errors on the partner's executing cell mid-pass,
  300/1M noise over both blocks, exact reversal):
  `python3 programs/fb1d-immunity-m3.py [--quick]`.
- **`programs/fb1d-mttf.py`** — MTTF harness for the M4c agent
  (default, growing tape; `--no-grow --fuel 90` starves it), the M4b
  agent (`--agent m4b`, growing tape, eats and corrections counted at
  the blocks' first ops), the M4 agent (`--agent m4`, conveyor on;
  `--no-free-food` starves it) or the M3 pair (`--agent m3`), ported
  from `compare-agents-mttf.py`:
  invariant-based failure detection (ip/a/b/ix escaped, cycle timeout,
  stomach dirty, L wrong, ix not home, zero starved), first persistent
  code damage, and the "coincidence" diagnostic (a second flip on an
  already-flipped cell within two passes before the failure).
  `--fb2d-narrow` runs the fb2d narrow agent in the same pool for a
  side-by-side table; `--no-barriers` turns the wall rule off. Recorded
  runs: `programs/fb1d-mttf-results.csv` (M3 vs fb2d, 2026-10-12),
  `programs/fb1d-mttf-m4-food.csv` and `-nofood.csv` (M4, 2026-10-13),
  `programs/fb1d-mttf-m4c.csv` and `-m4c-nogrow.csv` (M4c, 2026-10-16),
  `programs/fb1d-mttf-m4b.csv` (M4b, 2026-11-26).
  Run: `python3 programs/fb1d-mttf.py --help`
- **`programs/fb1d-immunity-m2.py`** — M2: one fb1d gadget (106 cells)
  correcting a static partner block. fb2d layout: fixed stomach `[s g]`
  under a, b roaming on the last garbage cell like EX. `I` probe,
  `V`+`j` repair, clean/dirty merge via `( )` on b with fb2d's `P`
  trace on b's cell, reset by a 1-cell-per-pass moult. 2 garbage cells
  per correction. Tests
  (every single-bit error in the block, noise, exact reversal):
  `python3 programs/fb1d-immunity-m2.py [--quick]`.
- **`fb1d.html`** — Browser workbench for fb1d (self-contained, open
  the file directly). Own JS interpreter verified against `fb1d.py`,
  with several IPs as in `fb1d.py` (round-robin step, reverse-order
  back). Examples "immunity" (the M2 gadget, loaded by default),
  "dual" (the M3 pair on two IPs; the IP box picks which IP the status
  line, inspector, "one pass" and "next cell" follow, its heads filled
  and the other IP's hollow) and "agent" (M4: food cells orange, a
  "food" button for the free-food conveyor, which is not reversible so
  back stops at the last refill, and per-IP counts of passes, eats,
  corrections and refills in the status line) and "outward" (M4c: the
  pair facing away from each other on a tape that grows at both ends;
  a "grow" button, on by default, replaces "food"; growths are logged
  so back shrinks the tape again; the far end of A's side is drawn
  before address 0 with negative addresses). "fold runs" (Tape panel)
  folds each gadget's garbage trail into one "garbage" cell, the zeros
  ahead of b into one, and food beyond the next two runs run by run,
  so both gadgets, their heads and the growing ends fit on one screen
  and the code rows stay put. The status line shows an IP's b direction flag as "b walks
  left". Color-coded ops, red for
  nonzero syndrome, heads a/b/ix/IP, stomach cells labelled s/g/r, hover
  inspector with the raw bits (parity bits and a flipped bit marked),
  Hamming diagnosis and jump prediction, click a cell to
  edit or flip a bit, reversible noise (over both code blocks on the
  dual example). The transport bar under the tape (back, step, × n,
  play, play backward, speed) moves by a chosen unit: step, visit
  (until the followed IP's ix is on its next partner cell) or pass
  (until the IP is back at the top of its outer loop); keys 1/2/3
  pick the unit, arrows step by it. The cell under each IP's ix is
  boxed in teal. One column: Inspector (sticky at the bottom of the
  window while the tape is above), Program segments and Semantics
  are collapsible panels under the tape.
  The "blank" example is for writing your own programs: code, data
  (`20=5,6,7,8`, `40=300^6`, `0^1`) and heads (`a=20 b=30 ix=40`)
  fields build a fresh tape; the fields are remembered in the browser;
  `bdir=-1` in the heads field makes the IP's `}` move b left.
  Your own notes: shift-click selects a range; "label" names a cell (or
  t0 t1 ... along a range) and "mark range" names and colours a range,
  listed under Program Segments.  On the blank tape they are the labels
  (`20=s 30..33=t`) and marks (`0..4=ifz`) fields, which the buttons edit;
  on the other examples they are kept per example in the browser.
  "show op names" displays ops by their readable names on the tape, in
  the code box, Program Segments, status line and inspector.
- **`fb1d8.py`** — fb1d8 (formerly RBFF): the 8-bit didactic 1D
  reversible, valid-everywhere, Turing-complete BFF variant (XOR
  copying, symmetric bracket conditions, executing-byte guard).
  Interpreter + REPL + examples (copy, binary counter, add, fib,
  factorial) + garbage-free FOR loop macro. Refutes the 1D "wall" in
  `docs/old-docs/fb1d-v0-notes.md`; see `docs/fb1d8_notes.md`.
  REPL: `python3 fb1d8.py`. Tests: `python3 fb1d8.py --test`
- **`programs/soup/`** — M6, the reversible primordial soup (2026-12-05):
  Agüera y Arcas et al.'s "Computational Life" protocol on fb1d8, with
  a zero reservoir.  Results: `docs/fb1d-soup-results.md`; the map it
  follows: `docs/fb1d-soup-feasibility.md`.
  `fb1d8_core.h` is fb1d8's step (and deductive step-back) in C++,
  checked against `fb1d8.py` by `check_core.py`.  `fb1d8_soup.cc` is
  the engine (`build.sh`; needs Homebrew brotli): two protocols,
  `--protocol cubff` (the authors' protocol reproduced bit for bit:
  SplitMix64 init, seeded pairing, byte-replacement mutation, heads
  reset to 0, run ends when p leaves the pair) and `--protocol
  reversible` (per-program heads and an idle-counting p modulo
  128 + 8192, XOR noise from the same stream; every epoch is a
  bijection, `--reverse-check E` runs E epochs forward and back and
  compares); `--lang bff` runs cubff's BFF for the controls; the
  zero-partner replicator detector (program + 64 zeros -> two copies,
  plus mirror copies, own-heads copies and the eraser reaction
  S + S -> S + Z) runs at every log line; `--zero-frac z` (whole
  all-zero programs or `--zero-mode tail`), `--seed-program`
  (cubff notation, padded with `A`), `--robustness PROG` (a program
  against 20000 random partners in both slots), `--save-init`
  (cubff's checkpoint format, so cubff can `--load` the same soup).
  `cubff/fb1d8_noheads.cu` is fb1d8 as a cubff language; `build_cubff.sh`
  builds the authors' code (expected at `external/cubff`, git-ignored,
  no OpenMP on macOS) with it copied in.  `fb1d_soup_pilot.py` is the
  16-bit fb1d pilot on `fb1d.py`'s Machine (pure Python, 2^12 programs).
  Hand-built fb1d8 replicator: `0[}}>][.<{]` + nonzero filler (10 code
  bytes behind a leading zero; `<<` after the loop parks head a in the
  partner); it also runs unchanged in 16-bit fb1d.  Runs:
  `run_bff_baseline.sh`, `run_fb1d8_soups.sh`, `run_bff_seeded.sh`,
  `run_fb1d16_pilot.sh`; CSVs and PNGs in `results/`, plotted by
  `plot_results.py` (`agent-venv/bin/python`, which has numpy,
  matplotlib and brotli).
- **`fb1d8.html`** — Browser workbench for fb1d8 (self-contained, open the
  file directly, no server). Own JS interpreter + the same example
  programs and macros as fb1d8.py. Color-coded ops, hover inspector
  (value, op meaning, segment, bracket partner, jump prediction),
  click-to-edit cells, step/back/play in both directions, editable code.
- **`programs/agent-v1-narrow.py`** — Narrow self-fueling agent (★ current
  flagship, W=46): dual immunity gadget + metabolism + hunger timer
  (HUNGER_PERIOD=100). 38×46 = 1748 cells. Same v8 correction as the
  wide agent but packed into 6 code rows via custom boustrophedon.
  CODE_LEFT=4 frees col 3 as the hunger express lane. Probe ? at col 43,
  pre-syndrome ? at col 42. Build: `python3 programs/agent-v1-narrow.py`
- **`programs/agent-v1.py`** — Wide self-fueling agent (W=89): same
  architecture as narrow but wider grid (26×89 = 2314 cells) with
  HUNGER_PERIOD=300. ~3-4× longer MTTF under noise. Requires width ≥ 89
  (code_left=4 opens col 3 as vertical NOP lane).
  Build: `python3 programs/agent-v1.py [--width W]`
- **`programs/compare-agents-mttf.py`** — Empirical MTTF comparison of
  wide vs narrow agent-v1. Measures mean time to failure under noise,
  diagnosing opcode corruption vs zero starvation.
  Run: `python3 programs/compare-agents-mttf.py --help`
- **`programs/immunity-gadgets-v8-correction-mask.py`** — Correction-mask
  dual-gadget builder (v8, 147 ops, R+8 layout). Superseded by agent-v1
  for the full agent but still the reference for pure immunity testing.
  Run tests: `python3 programs/immunity-gadgets-v8-correction-mask.py`
- **`programs/metabolism-v1.py`** — Standalone metabolism loop tests
  (compression, walk-back, advance-to-fuel, ref swap, full cycle,
  reversibility). Run tests: `python3 programs/metabolism-v1.py`
- **`programs/metabolism-v1-manual.fb2d`** — Hand-built metabolism
  prototype with chained loops using `&` (CL-gated) and `)` (EX-gated)
  conditional re-entry gates. The design reference for agent-v1.
- **`programs/immunity-gadgets-v5-low-waste.py`** — Low-EX-waste
  dual-gadget builder (v5, 374 ops). Superseded by v8 but kept for
  reference. Run tests: `python3 programs/immunity-gadgets-v5-low-waste.py`
- **`programs/immunity-gadgets-v4-loop.py`** — Rewind-loop dual-gadget
  builder and test suite. Builds `immunity-gadgets-v4-loop-w99.fb2d`.
  R+7 layout with uniform top-down sweep. Superseded by v5 but kept
  for reference. Run tests: `python3 programs/immunity-gadgets-v4-loop.py`
- **`programs/immunity-gadgets-v3-bypass.py`** — Previous probe-bypass
  dual-gadget builder (ping-pong sweep). Superseded by v4 but kept for
  reference and comparison.
- **`programs/sweep-model.py`** — Analytical + Monte Carlo comparison of
  ping-pong vs rewind-loop sweep strategies. Computes worst-case gaps,
  MTTF, crossover points, gadget-size sensitivity.
  Run: `python3 programs/sweep-model.py`
- **`programs/`** — Example .fb2d state files and .ifb source files.
  `load`/`save` in fb2d.py defaults to this directory.

### Documentation

Human-facing docs, rewritten 2026-12 as the landing pages for the
project. `docs/README.md` is the index of everything under `docs/`.

- **`README.md`** — Landing page: what the Wikivore is, the
  philosophical argument in brief, the main ideas, how to run it, what
  is real and what is a cheat, future goals.
- **`docs/philosophy.md`** — The motivation at length: agency and
  entropy, thermodynamic honesty, Landauer, Deacon's autogen and how
  the agent maps onto it, lessons learned, where the analogy is
  strained, references.
- **`docs/agent.md`** — How the fb2d agent works, for a reader new to
  it: anatomy, three layers of redundancy, immune cycle, stomach and
  zero budget, metabolism, hunger, noise and the cheats, measured
  lifetimes, design history (v5 to agent-v1).
- **`docs/fb2d.md`** — The language for a newcomer: four requirements,
  execution model, heads, cells and the two codes, what reversibility
  demands (guards, breadcrumbs, uncomputation), TC status, ifb.
- **`docs/isa.md`** — The exact instruction set reference.
- **`docs/gui.md`** — Using `fb2d.html`, the older server GUI and the REPL (agent view, controls,
  colors, editing).
- **`docs/roadmap.md`** — Future goals and open problems.
- **`docs/journey.md`** — History of the project in order.

Design notes and theory:

- **`docs/turing-completeness.md`** — Human-readable proofs that fb2d
  and fb1d are Turing-complete (2026-12). fb2d: reversible two-counter
  machines as mirror circuits, no cell writes. fb1d: Brainfuck
  `[S]` -> `?P!%}(}S'?P!)P&}`, at most two history cells per loop test.
  Keep in step with `programs/tc-counter-machine.py` and
  `programs/tc-brainfuck-fb1d.py`.
- **`docs/tutorial-fb2d.md`**, **`docs/tutorial-fb1d.md`** — Beginner
  tutorials for the two languages. The fb2d one uses
  `programs/tutorial-N-*.fb2d`, built and checked by
  `programs/tutorial-fb2d.py`; the fb1d one uses the "blank" tape of
  `fb1d.html`, every example checked by `programs/tutorial-fb1d.py`.
  If an instruction's semantics change, rerun both scripts.
- **`docs/tc_proof_sketch.md`** — Superseded 2025-26 sketch (Fredkin
  dispatch blocks, 8-bit cells). Kept for §15 on the blank-background
  requirement.
- **`docs/nested-loops-notes.md`** — How nested loops work with monotonic
  EX consumption ("burning zeroes").
- **`docs/sams-ir-idea.text`** — Sam Eisenstat's instruction register idea
  for resolving ambiguity in the 1D predecessor.
- **`docs/theory-notes.md`** — Local vs global reversibility, Landauer's
  principle, Poincaré recurrence. Thermodynamic analogies for metabolism.
- **`docs/fb1d8_notes.md`** — fb1d8 (formerly RBFF): why symmetric
  bracket conditions give 1D reversibility with no history, verification
  summary, programming idioms (IF-ZERO, walk, garbage-free FOR), caveats
  (nonlocal jumps).
- **`docs/fb1d-soup-feasibility.md`** — M6 map (2026-11-25): in a
  reversible language a copy is XOR, so replicators need zero partners;
  a bijective epoch bounds the replicator fraction by the zero fraction.
- **`docs/fb1d-soup-summary.md`** / **`.pdf`** — Four-page summary of M6
  for Steve (2026-12-05): the Computational Life paper, the fb1d8
  replication attempt and its expectations, the results, with figures.
  PDF: `cd docs && pandoc fb1d-soup-summary.md --pdf-engine=weasyprint
  --css <css> -o fb1d-soup-summary.pdf` (pandoc and weasyprint from Homebrew).
- **`docs/fb1d-soup-results.md`** — M6 results (2026-12-05): BFF
  baseline in cubff, fb1d8 under both protocols from uniform soups and
  with zero reservoirs, seeded replicators against z, the 16-bit pilot;
  what the information argument predicted and what held.
- **`docs/fb1d-port-plan.md`** — Plan for porting the Wikivore to fb1d:
  the 16-bit language extension (16-bit Hamming cells, ix head with
  m/I/V/j, multi-IP), tape layout, gadget program sketch with the
  IF-NONZERO flag idiom, milestones M1–M5, risks.

### Historical

- **`old-files/1d-and-before/`** — Earlier 1D simulators and programs,
  including `fb1d-v0-extrail.py` (the April 2026 run-length-EX-trail
  simulator formerly named `fb1d.py`; notes in
  `docs/old-docs/fb1d-v0-notes.md`, with the refuted "reversibility
  wall" argument).
- **`old-files/2d-older/`** — Earlier 2D simulator iterations.
- **`old-files/ifbc-02.py`** — Previous compiler version.

## Minimal Working Example

**`programs/agent-v1-narrow-w46.fb2d`** (★ flagship) — Narrow self-fueling
agent with hunger timer: two mutually-correcting Hamming(16,11) gadgets
with XOR-based metabolism and periodic eating. Each gadget corrects the
other's code via `I` (pre-syndrome filter) and `V` (correction mask)
opcodes, and fuels itself by compressing duplicate runs on its EX row
into zeros. R+11 layout per gadget (38×46 grid, 1748 cells). The hunger
timer triggers metabolism every 100 bypass cycles, preventing zero
starvation at low noise rates.

```bash
open fb2d.html                  # no server; the narrow agent is loaded
# Press "Run the demo": noise 300 flips/1M, seed 8, Food cheat already on
# (older server GUI: python3 fb2d_server.py, http://localhost:5001,
#  load agent-v1-narrow-w46, click Food, enable noise)
```

Also available: **`programs/agent-v1-w89.fb2d`** (wide agent, W=89,
HUNGER_PERIOD=300, ~3-4× longer MTTF).

**How it works**: Each IP runs correction code (boustrophedon rows).
On a 1-bit error, it drops south into metabolism rows via col 2. On a
clean bypass (no error), a countdown in DSL_S2 is decremented; when it
hits zero, the IP takes the hunger detour (col 3 express lane) into
the same shared metabolism. EX walks east through fuel, XORing each
cell against a reference in H1. Matches become zeros; mismatches
trigger walk-back. The corridor resets the countdown from DSL_S1 and
returns the IP north to correction code for the next cycle.

**Free food cheat** (🍔 button): monitors the EX/fuel row. When the
longest contiguous stretch of food cells drops below 2× bite_size
(default 15), all garbage cells (non-food, non-zero) get replaced
with continuing food in the A/B/C/D rotation pattern, picking up
where the existing food left off. The last garbage cell is preserved
(EX may be sitting on it). Zeros are never touched.

**Immunity-only MWE**: `programs/immunity-gadgets-v8-correction-mask-w88.fb2d`
(v8, 147 ops per gadget, R+8 layout). Load with waste cleanup enabled.

Build agent: `python3 programs/agent-v1.py [--width W]`
Build v8: `python3 programs/immunity-gadgets-v8-correction-mask.py`

## ISA Summary (v1.15, 62 opcodes + NOP)

### Mirrors
| Op | Code | Meaning |
|----|------|---------|
| `/` | 1 | Unconditional / reflect |
| `\` | 2 | Unconditional \ reflect |
| `%` | 3 | / reflect if [CL] != 0 |
| `?` | 4 | / reflect if [CL] == 0 |
| `&` | 5 | \ reflect if [CL] != 0 |
| `!` | 6 | \ reflect if [CL] == 0 |

Mirror geometry: `/` maps E<->N, S<->W. `\` maps E<->S, N<->W.

### Head Movement
| Op | Code | Meaning |
|----|------|---------|
| `N/S/E/W` | 7-10 | H0 move North/South/East/West |
| `n/s/e/w` | 11-14 | H1 move North/South/East/West |
| `H/h/a/d` | 49-52 | IX move North/South/East/West |
| `^/v/>/< ` | 25-26,23-24 | CL move N/S/E/W |
| `{/}/]/[` | 32,31,29,30 | EX move N/S/E/W |

### Byte-Level Data
| Op | Code | Meaning |
|----|------|---------|
| `+` | 15 | [H0]++ |
| `-` | 16 | [H0]-- |
| `.` | 17 | [H0] += [H1] |
| `,` | 18 | [H0] -= [H1] |
| `X` | 19 | swap([H0], [H1]) |
| `F` | 20 | if [CL]!=0: swap([H0], [H1]) — Fredkin gate |
| `G` | 21 | swap(H1_register, [H0]) — indirect H1 |
| `T` | 22 | swap([CL], [H0]) — bridge |

### Bit-Level Data (v1.6 + v1.7)
| Op | Code | Meaning |
|----|------|---------|
| `x` | 39 | [H0] ^= [H1] — XOR, self-inverse |
| `r` | 40 | [H0] rotate right 1 bit — inverse: `l` |
| `l` | 41 | [H0] rotate left 1 bit — inverse: `r` |
| `f` | 42 | if [CL]&1: swap([H0], [H1]) — bit-0 Fredkin |
| `z` | 43 | swap(bit0 of [H0], bit0 of [H1]) |
| `R` | 44 | [H0] rotate right by (decoded_payload([CL])&15) bits — inverse: `L` |
| `L` | 45 | [H0] rotate left by (decoded_payload([CL])&15) bits — inverse: `R` |
| `Y` | 46 | [H0] ^= ror([H1], decoded_payload([CL])&15) — fused rotate-XOR, self-inverse |
| `:` | 47 | [CL]++ — inverse: `;` |
| `;` | 48 | [CL]-- — inverse: `:` |

Here `decoded_payload` means Hamming-decoded payload, as returned by
`cell_to_payload`; rotation data itself is a raw 16-bit value.

### EX (Exteroceptor) Ops
| Op | Code | Meaning |
|----|------|---------|
| `P` | 27 | [EX]++ — leave breadcrumb |
| `Q` | 28 | [EX]-- — erase breadcrumb |
| `(` | 34 | \ reflect if [EX] != 0 |
| `)` | 35 | \ reflect if [EX] == 0 |
| `$` | 37 | / reflect if [EX] != 0 |
| `#` | 36 | / reflect if [EX] == 0 |
| `K` | 33 | swap(CL_register, EX_register) |
| `Z` | 38 | swap([H0], [EX]) — byte-level EX swap |

### IX (Interoceptor) Ops (v1.9)
| Op | Code | Meaning |
|----|------|---------|
| `m` | 53 | [H0] ^= [IX] — raw 16-bit XOR (self-inverse, copy-in/uncompute) |
| `I` | 54 | [H0] ^= syndrome_5bit([IX]) — syndrome inspect (self-inverse) |
| `j` | 55 | [IX] ^= [H0] — write-back (raw 16-bit, self-inverse) |
| `V` | 56 | [H0] ^= (1 << syndrome_4bit([IX])) — correction mask (self-inverse) |

IX is a programmable interoceptor for cross-gadget correction.
In the dual-gadget architecture, each gadget's IX points at the
other gadget's code cells. The copy-down pattern: `m` copies a
remote codeword to a local EX cell, correction runs locally,
then `j` writes the correction mask back to the remote cell.

### IX Horizontal Momentum Ops (v1.10)
| Op | Code | Meaning |
|----|------|---------|
| `A` | 57 | Advance IX in `ix_dir` — inverse: `B` |
| `B` | 58 | Retreat IX opposite `ix_dir` — inverse: `A` |
| `U` | 59 | Flip `ix_dir` via XOR 2 (E↔W, N↔S) — self-inverse |

Per-IP field `ix_dir` (defaults to `DIR_E`). Enables serpentine
scanning: IX sweeps east, detects boundary via `m T ? T m` (local-only
test), retreats (`B`), advances vertically (`C`), flips direction (`U`).

### IX Vertical Momentum Ops (v1.12)
| Op | Code | Meaning |
|----|------|---------|
| `C` | 60 | Advance IX in `ix_vdir` — inverse: `D` |
| `D` | 61 | Retreat IX opposite `ix_vdir` — inverse: `C` |
| `O` | 62 | Flip `ix_vdir` via XOR 2 (N↔S, E↔W) — self-inverse |

Per-IP field `ix_vdir` (defaults to `DIR_S`). Used for vertical IX
movement in both sweep strategies. In v3 ping-pong: `C` advances IX
after horizontal boundary, `D O C` bounces at vertical boundaries.
In v4 rewind loop: `C` advances IX south from top boundary back into
the scan area after the rewind completes; `D` retreats IX during the
upward rewind loop. Boundary detection uses 0xFFFF cells (shown as
`~`), tested via `m T : ? ; T m` (`:` wraps payload 2047→0).

### Reversibility Pairs
- `+` / `-` are inverses
- `.` / `,` are inverses
- `m` is self-inverse (raw XOR)
- `r` / `l` are inverses
- `R` / `L` are inverses
- `:` / `;` are inverses
- `A` / `B` are inverses (IX horizontal momentum advance/retreat)
- `C` / `D` are inverses (IX vertical momentum advance/retreat)
- `H`/`h`, `a`/`d` are inverses (IX head movement)
- `N`/`S`, `E`/`W`, etc. are inverses (all head movement pairs)
- `X`, `F`, `G`, `T`, `K`, `Z`, `x`, `f`, `z`, `Y`, `I`, `j`, `V`, `U`, `O` are self-inverse

### Reversibility Invariants and NOP Guards (v1.13)

fb2d claims every state has a unique predecessor, inferred from state
alone (no history). `step_back()` is purely deductive: it looks behind
the IP to read the opcode, then undoes it. This works only if the grid
cell at the IP's previous position still contains the opcode that was
actually executed. Two classes of NOP guard protect this invariant:

**Head-overlap guards** (pre-v1.13): when two heads alias the same cell,
some operations become non-bijective (e.g., `[H0] ^= [H1]` with H0==H1
always gives 0, losing the original value). These are NOP when the
aliasing occurs:
- `x`, `.`, `,`, `Y`: NOP when H0 == H1
- `m`, `I`: NOP when H0 == IX
- `j`: NOP when IX == H0
- `F`: NOP when CL == H0 or CL == H1
- `f`: NOP when CL == H0 or CL == H1

**CL-overlap guards** (v1.14): ops that write [H0] using [CL] as a
parameter (rotation amount) are non-reversible when H0 == CL, because
the write changes the parameter that step_back would read. These are
NOP when H0 == CL:
- `R`, `L`: rotate [H0] by decoded_payload([CL])&15 — rotation changes the amount
- `Y`: [H0] ^= ror([H1], decoded_payload([CL])&15) — XOR changes the rotation amount

**IP-cell write guard** (v1.13): if a data op writes to the grid cell
the IP is currently sitting on, it changes the opcode that `step_back()`
will later read. step_back would then undo the wrong operation. Guard:
any grid write whose target address == the IP's flat position is NOP.
This applies to all data ops that modify grid cells (+, -, ., ,, X, F,
G, T, P, Q, Z, x, r, l, f, z, R, L, Y, :, ;, m, I, j, V). Head
movement ops and mirrors don't write to the grid, so they need no guard.

**G value guard** (v1.13): `G` (swap H1 register with grid[H0]) is NOP
when `grid[H0] >= grid_size`. Without this, the modulo clamp
`h1 % grid_size` loses information, making the swap irreversible.

**Why payload arithmetic is already bijective**: the Δp operations
(+, -, ., ,, :, ;, P, Q) work by extracting data bits directly from
fixed bit positions (DATA_MASK), NOT by guessing the nearest valid
codeword. The XOR flip pattern changes both the data bits and the
matching parity bits. Any error pattern in the parity bits is carried
through unchanged. This means `+` then `-` always restores the original
cell value — even on corrupted cells with multi-bit errors. Nearest-
codeword decoding is only used for opcode dispatch (which instruction
to execute), never for arithmetic.

**Fetch and operand decoding (v1.17)**: instruction selection and
Δp arithmetic use `_CELL_TO_PAYLOAD_RAW`. `_CELL_TO_PAYLOAD` retains
Hamming decoding for the R/L/Y rotation amounts and data inspection.
It computes the syndrome, flips the indicated bit in a temporary value
when syndrome≠0 and p_all=1, then extracts the payload. It does not
repair the stored cell. Three or more errors can lead to miscorrection.

The v1.16 fetch path also used `_CELL_TO_PAYLOAD` ("inline ECC").
v1.17 removed it. The set of valid opcode cells is a [16,6,4] code
(64 codewords, minimum distance 4), so no fetch-time decoder can do
better than correct-1/detect-2, and the [11,6,4] opcode decoder alone
already achieves that: a parity-bit flip never reaches it, a data-bit
flip is absorbed by the distance-1 neighborhood, and two data-bit flips
go to NOP. The inline stage could only differ on 3+ flips, where its
miscorrection adds a 4th flip: e.g. a three-bit corruption of `+` at
positions 0, 1, 6 gives raw payload 971 (still `+`), but Hamming
decoding gives 963 (NOP). Over all 3-bit patterns on all opcodes, the
inline stage produced a wrong opcode 10980 times vs 6344 for raw fetch.
Removing it makes opcode selection independent of parity; it is not a
claim of better survival for all noise patterns.

The explicit repair instructions still consume parity information:
`I` reads syndrome and overall parity, `V` constructs a correction mask,
and `j` writes the repair. These do not depend on automatic fetch decoding.

**Multi-IP reversibility**: `step_back_all()` undoes IPs in reverse
order (last IP first). This ensures each IP's undo sees the grid state
that existed immediately after that IP's forward step — because all
later IPs have already been undone. The ordering is correct; cross-IP
head interference does not break reversibility.

## ifb Language (intermediate fb)

A Janus-like imperative language that compiles to fb2d:

```
var x = 5           // variable declaration with initial value
var y = 0
x += 3              // add constant
x -= 1              // subtract constant
x += y              // add variable
x -= y              // subtract variable
swap x y            // byte swap
zero x              // zero a variable (via EX swap)
while x do          // loop while x != 0
    ...
end
// Stream I/O:
input 10 13 11      // declare input byte sequence
read x              // [H0] += [H1] from stream
advance             // move stream pointer east
output x            // write to EX trail, zero var
```

## Current Limitations / Open Problems

1. **Bounded cell values**: payload arithmetic is mod 2048 (11 data bits;
   mod 256 in the old 8-bit cells). Larger variables wrap. On a fixed
   grid this makes the system an LBA, not truly TC.

2. **Unbounded loops**: the EX breadcrumb (`P`) wraps at 2048 iterations,
   causing the loop entry check `(` to misfire. Nested loops mitigate this
   via monotonic EX advance, but single loops are still bounded.

3. **Carry arithmetic**: a spatial "carry corridor" pattern demonstrates
   unbounded increment using zero-terminated LE base-256 numbers
   (see `programs/carry-demo.py`). The IP walks through carry gadgets
   (`+ % E >` per digit); the zero terminator acts as a fresh digit on
   overflow. This is the path to true TC with 8-bit cells.

4. **ifb compiler nesting**: CompilerV2 handles nested while loops via
   single-code-row layout with corridor rows for each nesting level.
   Works for moderate depths but corridor space can be tight.

5. **Torus periodicity**: fb2d on a torus is always periodic — there is
   no halting condition. Loops must be designed so that re-sweeping
   already-corrected data is harmless. The Hamming gadget is a no-op on
   correct codewords (syndrome=0, no correction applied), but the dirty
   EX trail (PA, SYND cells) from previous passes must not pollute future
   passes' scratch space. This is the central design constraint for the
   self-correcting sweep architecture.

## Running Tests

```bash
# Narrow self-fueling agent + hunger timer (★ flagship):
python3 programs/agent-v1-narrow.py        # default W=46

# Wide self-fueling agent + hunger timer:
python3 programs/agent-v1.py [--width W]   # default W=89

# MTTF comparison (wide vs narrow, various noise rates):
python3 programs/compare-agents-mttf.py --help

# Metabolism standalone tests (compression loop, walk-back, full cycle):
python3 programs/metabolism-v1.py

# Correction-mask dual-gadget tests (v8, 147 ops, I+V opcodes):
python3 programs/immunity-gadgets-v8-correction-mask.py

# Pre-syndrome filter tests (v7, I opcode):
python3 programs/immunity-gadgets-v7-syndrome-inspect.py

# Low-EX-waste dual-gadget tests (v5, for comparison):
python3 programs/immunity-gadgets-v5-low-waste.py

# Previous rewind-loop dual-gadget tests (v4, for comparison):
python3 programs/immunity-gadgets-v4-loop.py

# Sweep strategy comparison (analytical + Monte Carlo):
python3 programs/sweep-model.py

# Previous probe-bypass tests (ping-pong sweep, for comparison):
python3 programs/immunity-gadgets-v3-bypass.py

# Compiler tests (11 tests including factorial, nested loops, stream I/O):
python3 ifbc.py --test-all

# Reversible pool tests (waste cleanup + noise injection):
python3 test_pools.py

# Turing-completeness constructions, each against a reference interpreter:
python3 programs/tc-counter-machine.py     # RCM(2) -> fb2d, ~10 s (--quick, --show NAME, --save)
python3 programs/tc-brainfuck-fb1d.py      # Brainfuck -> fb1d, ~3 s

# Tutorial examples (docs/tutorial-fb2d.md, docs/tutorial-fb1d.md):
python3 programs/tutorial-fb2d.py          # builds programs/tutorial-*.fb2d and checks them
python3 programs/tutorial-fb1d.py

# Carry arithmetic demo (10 tests including multi-byte carry):
python3 programs/carry-demo.py

# Exhaustive reversibility test (all opcodes × all head aliasings):
python3 test_reversibility.py

# fb1d (16-bit 1D language, Wikivore port host): fetch, exhaustive
# bijectivity, multi-IP noisy round trips, barriers, ix ops, examples:
python3 fb1d.py --test              # ~5 s
python3 fb1d.py --test --long       # + 2M-round noisy round trip (~15 s)

# fb1d M2 immunity gadget: all single-bit errors in the partner block,
# two errors per pass, 300/1M noise for 60 passes, exact reversal:
python3 programs/fb1d-immunity-m2.py          # ~14 s
python3 programs/fb1d-immunity-m2.py --quick  # ~5 s
open fb1d.html                                # browser workbench, loads the gadget

# fb1d M3 dual gadgets (two IPs, mutual correction): all single-bit
# errors in both blocks, simultaneous errors, live-partner cells, noise:
python3 programs/fb1d-immunity-m3.py          # ~40 s
python3 programs/fb1d-immunity-m3.py --quick  # ~9 s

# fb1d M4 agent (two gadgets, metabolism, hunger): clean passes, an eat,
# every single-bit error, 7 vs 8 corrections per pass, noise with free
# food, exact reversal, starvation without the cheat:
python3 programs/fb1d-agent-m4.py          # ~2.5 min
python3 programs/fb1d-agent-m4.py --quick  # ~40 s
open fb1d.html                             # workbench: example "agent", "food" button

# fb1d M4c agent (the pair facing outward, growing tape): M4's list on
# the new layout, growth with A's b wrapping past address 0, exact
# reversal across growth, starvation without growth:
python3 programs/fb1d-agent-m4c.py         # ~2 min
python3 programs/fb1d-agent-m4c.py --quick # ~40 s
open fb1d.html                             # workbench: example "outward", "grow" button

# fb1d M4b agent (food runs of any length >= 4, a check before every
# consumption): M4c's list plus runs of exactly 4 vs 3 vs 2, and 20 / 60
# corrections in one pass with no zeros ahead:
python3 programs/fb1d-agent-m4b.py         # ~4 min
python3 programs/fb1d-agent-m4b.py --quick # ~1 min
open fb1d.html                             # workbench: example "anylength", "grow" button

# fb1d MTTF curves: M4c with the growing tape (default), M4c starving,
# M4b, M4 with the conveyor, M3, and side by side with the fb2d narrow agent:
python3 programs/fb1d-mttf.py --rates 100,200,300 --seeds 10               # M4c, ~2 min on 9 cores
python3 programs/fb1d-mttf.py --rates 200 --seeds 10 --no-grow --fuel 90   # M4c starves
python3 programs/fb1d-mttf.py --agent m4b --rates 100,200,300 --seeds 10   # M4b, ~4 min
python3 programs/fb1d-mttf.py --agent m4 --rates 100,200,300 --seeds 10    # M4, conveyor
python3 programs/fb1d-mttf.py --agent m3 --rates 100,200,300 --seeds 10    # M3, ~1 min
python3 programs/fb1d-mttf.py --rates 100,200,300 --seeds 10 --fb2d-narrow # + fb2d, ~45 min

# M6 soup (fb1d8 engine, cubff, 16-bit pilot; see programs/soup/):
programs/soup/build.sh && programs/soup/fb1d8_soup --selftest   # core, reversal, replicators
python3 programs/soup/check_core.py                             # C++ core vs fb1d8.py
programs/soup/build_cubff.sh                                    # authors' code + fb1d8 language
programs/soup/fb1d8_soup --protocol reversible --num 4096 --epochs 40 --reverse-check 40 --quiet
programs/soup/run_bff_baseline.sh; programs/soup/run_fb1d8_soups.sh   # the experiments (~1-2 h)
agent-venv/bin/python programs/soup/plot_results.py             # PNGs + results/summary.md

# fb1d8 (8-bit 1D language, formerly RBFF): bijectivity + round-trips:
python3 fb1d8.py --test
python3 fb1d8.py                    # REPL: load fib, loop, s, b, src
open fb1d8.html                     # browser workbench (no server needed)

# Standalone browser workbench (no server) and its checks:
open fb2d.html
python3 test_fb2d_html.py           # JS engine vs fb2d.py via the server API (needs node, Flask), ~2 min
python3 test_fb2d_html.py --quick   # ~40 s
python3 embed_fb2d_examples.py      # re-embed the menu's grids after rebuilding any of them
python3 embed_fb2d_examples.py --check

# Older server-backed GUI:
python3 fb2d_server.py              # port 5001 (default)
python3 fb2d_server.py 5002         # run a second instance on a different port
```

## Self-Correcting Agent Architecture (Design Sketch)

The long-term goal: an agent on the torus that resists its own degradation
by noise. The architecture has several layers:

### Grid Layout (v8, per gadget, R+8 rows)

```
Row 0:        BOUNDARY ROW (0xFFFF cells, shown as ~ in GUI/REPL)
Row 1:        COPY-OVER ROW (2-bit error correction via partner cell)
Row 2:        CLEAN BYPASS ROW (pre-syndrome clean cell fast path)
Row 3:        RETURN ROW (NOP filler, rewind loop return path)
Row 4:        HANDLER ROW (NOP filler, boundary handlers going East)
Rows 5..R+4:  CODE ROWS (boustrophedon, correction gadget)
Row R+5:      BOUNDARY ROW (0xFFFF cells, shown as ~)
Row R+6:      STOMACH (working area: 9 fixed cells for H0, H1, CL)
Row R+7:      WASTE ROW (EX roams East, eats zeros, deposits waste)
```

Two gadgets (A and B) stacked vertically. Each IP runs its own gadget's
code; each IP's IX scans the other gadget's copy-over+bypass+return+
handler+code rows (R+4 scan rows). Boundary rows are 0xFFFF (payload
2047), shown as `~` in the GUI — not a valid opcode, testable via
`m T : ? ; T m` (`:` wraps payload 2047→0, `?` fires on zero payload).

The agent corrects single-bit errors via Hamming(16,11) SECDED and
2-bit errors via copy-over from the partner gadget's own cell.
Each correction consumes ~2 clean waste cells (PA, signal).

### Sweep Strategies: Rewind Loop vs Ping-Pong

Two vertical sweep strategies have been implemented and compared:

**v3 Ping-pong** (`/ D O ; X \` handler, R+6 layout): IX bounces
between top and bottom, reversing direction at each boundary. Simple
(6-op handler) but creates non-uniform coverage: boundary rows wait
up to (2S−1) sweeps between corrections while interior rows wait ≤S.

**v4 Rewind loop** (`/ D & B D A m T : % ; T m C ; \` handler, R+7
layout): on hitting the bottom boundary, IX loops back to the top
row-by-row, then resumes downward. Uniform coverage: every row visited
every S sweeps. Costs 13 extra ops and one additional row (return row).

Quantitative comparison (`programs/sweep-model.py`):
- Worst-case gap: v3 = 160K steps (2S−1=11 sweeps), v4 = 120K steps
  (S=7 sweeps). v4 is 33% better on worst case.
- MTTF (mean time to first uncorrectable error): v4 is ~14% longer,
  robust across all noise rates (1e-9 to 1e-6) and grid widths.
- The rewind overhead (86 steps) is <0.1% of cycle time.
- Crossover: v4 wins up to +105 extra ops; current overhead is +13.
- The advantage approaches 2× for deeper gadgets (more code rows).

The rewind loop is strictly better for resilience. The `&` re-entry
gate uses the `;` signal convention: first entry has [CL]=0 (& is NOP,
transparent), return row sets [CL]≠0 via `;` so `&` fires on re-entry.

### Fuel → Zeros → Corrections

- Clean zeros are the fundamental resource. They power EX-based computation.
- A "compressor" gadget converts compressible fuel into clean zeros.
- Those zeros are swapped into the EX row ahead of the correction gadget.
- A reservoir of pre-made zeros IS already-compressed fuel — same thing.
- The system is viable as long as zero production rate ≥ consumption rate.

### Bootstrapping: Mutual Correction

A single Hamming gadget (~253 ops) can't correct itself — if any of its
opcodes is corrupted, the whole correction is wrong. Solution: **multiple
gadgets correcting each other**.

- **Minimum viable**: 2 gadgets, A sweeps B's code, B sweeps A's code.
  Works if errors are sparse enough that both aren't corrupted at once.
- **Longer-term**: 3+ components (A→B→C→A), each correcting + compressing
  for the next. Each has its own IP + heads.
- **Multiple IPs**: each gadget runs on its own IP with independent heads,
  executing simultaneously on the shared grid. Required for real-time
  mutual correction.

### 16-Bit Cells

Cells are 16-bit with systematic Hamming(16,11) SECDED:
- 11 data bits (payload) at DATA_MASK=0xFEE8 positions
- 5 parity bits at positions 0, 1, 2, 4, 8
- IP extracts raw payload → nearest-codeword opcode decoding ([11,6,4] code);
  no Hamming decoding during instruction selection
- 63 opcodes use 63 of 64 codewords; the 64th (payload 1017) is NOP filler
- Bit-level ops (r, l, R, L, Y, z, x) act on full 16 bits — needed by
  the correction gadget to access parity bit positions.
- Arithmetic ops (+, -, ., ,, :, ;) preserve the Hamming invariant via
  Δp parity fixup. Bijective on all 65536 values, not just valid codewords.

### IX Interoceptor and Copy-Down Architecture (v1.9)

For mutual correction, each gadget needs to read/correct the other's
code. Problem: H0 shuttles between the EX row and the data row 6 times
per cycle in the existing gadget — this doesn't scale when the target
code is on distant rows in a boustrophedon layout.

Solution: **copy-down pattern** using the IX interoceptor.
- IX is a programmable head that each gadget steers through the other's
  code cells (eventually with adaptive boundary detection).
- `m` copies [IX] to a local EX-row cell (since it's zero).
- All correction logic runs locally on the EX row (H0, H1, CL, EX).
- `m` uncomputes the local copy (XOR again with unchanged remote zeroes it).
- `j` writes the correction mask back: [IX] ^= [H0].
- `V` enables boundary detection: swap [CL] ↔ [IX] to test remote cells
  with conditional mirrors.

This means only IX touches remote rows; all other heads stay local.

### Adaptive Sweep Boundaries (Future)

Instead of hardcoding which rows each gadget sweeps, detect agent
boundaries adaptively by testing for N consecutive NOPs. IX probes ahead,
`V` swaps the cell value into CL for testing with `?`/`%`, then `V`
restores. Nest N deep for "N consecutive NOPs = boundary."

Open problem: on a non-zero-background grid (where agents earn energy by
metabolizing compressible non-zero data), NOP detection can't just test
for zero. Need a range test: "is payload > 56?" (above all valid opcodes).
A dedicated opcode-validity test may be needed, or a subtraction-based
range check using existing ops. For now, hardcode sweep ranges.

### Development Roadmap

1. ~~Upgrade to 16-bit cells with systematic Hamming(16,11) SECDED.~~ ✓
2. ~~Build Hamming(16,11) correction gadget (sliding-window).~~ ✓
3. ~~Add IX interoceptor for cross-gadget correction.~~ ✓
4. ~~Two gadgets correcting each other with hardcoded layout,
   using copy-down pattern (m/M/j ops via IX).~~ ✓
5. ~~Add multiple IP support to the simulator.~~ ✓
   Interleaved round-robin: `step_all()` steps each IP in order.
   Per-IP state: ip_row, ip_col, ip_dir, h0, h1, ix, cl, ex.
   Grid is shared. REPL: `ip`, `addip`, `rmip` commands.
5b. ~~IX vertical momentum (C/D/O) for bounded scanning.~~ ✓
    Originally ping-pong (`/ D O ; X \`), now upgraded to top-down
    rewind loop (`/ D & B D A m T : % ; T m C ; \`) in v4. Uniform
    sweep frequency — every row visited every S sweeps, no 2× edge
    exposure. 0xFFFF boundary rows (shown as `~`) replace blank rows.
    Boundary test: `m T : ? ; T m` (`:` wraps payload 2047→0).
    See `programs/sweep-model.py` for quantitative comparison.
6. ~~Simulated noise: verify mutual correction under random bit flips.~~ ✓
   Deterministic noise via NoisePool (seed-based, rate in flips/1M rounds).
   d_min=4 opcode encoding ensures single data-bit flips → NOP (not wrong
   opcodes). Noise restricted to code+handler rows, columns 1–(W-2) to
   avoid boundary columns.
6b. ~~Reversible waste cleanup for unbounded correction.~~ ✓
    WastePool provides virtual infinite zeros. Working-area rows are
    cleaned every round by swapping dirty cells into the pool. Fully
    reversible: `step_back()` restores dirty values from the pool (LIFO).
    Replaces the old "infinite-zeros cheat" which destroyed breadcrumbs.
    Sweep length: ~864 cycles per full IX down-up sweep at W=99.
7. ~~G opcode modulo clamp: NOP when `grid[H0] >= grid_size`.~~ ✓
   Removes the lossy `h1 % grid_size` clamp. G is now NOP when the cell
   value is too large to be a valid flat index, preserving reversibility.
   Same guard in step_back. Only used by ifbc compiler, not immunity gadgets.
7b. ~~IP-cell write guard: data ops NOP when write target == IP cell.~~ ✓
   Same principle as existing head-overlap NOP guards (H0==H1 → NOP):
   writing to the IP's instruction cell destroys info needed by step_back.
   Guard added to all grid-writing ops in both step() and step_back().
   Not triggered in normal gadget operation (heads on stomach, IP on code
   rows), but prevents irreversibility during cascading failures.
   Note: Δp operations (+, -, ., ,, :, ;, P, Q) were confirmed to be
   already bijective on ALL 65536 cell values because `_CELL_TO_PAYLOAD_RAW`
   extracts raw data bits (not nearest-codeword payloads). The error
   syndrome is preserved through arithmetic — no fix was needed.
8. ~~Cross-gadget consultation for 2+-bit errors.~~ ✓
   v7 adds `I` opcode (syndrome inspect): tests syndrome([IX]) without
   full copy-in. Clean cells bypass everything — no m, no Phase A/B.
   v8 adds `V` opcode (correction mask): `[H0] ^= (1 << syndrome_4bit([IX]))`.
   Copy-over row handles 2-bit errors: when probe fires (p_all=0,
   syndrome≠0), IX round-trips to the gadget's OWN corresponding cell,
   copies via m, computes error mask, writes back via j. R+8 layout
   (one extra row vs v5). 147 ops (v8), down from 374 (v5).
   `programs/immunity-gadgets-v7-syndrome-inspect.py` (I opcode),
   `programs/immunity-gadgets-v8-correction-mask.py` (V opcode + copy-over).
9. ~~Probe-bypass parity skip for clean-cell fast path.~~ ✓
   Checks overall parity before full correction. Clean cells (syndrome=0)
   branch to a 28-op bypass row; dirty cells get full 358-op Hamming
   correction. 57% step savings (v4). Key discoveries:
   (a) `;` not `:` for signaling — `:` (0→1) invisible to DATA_MASK
   since bit 0 is a parity position. `;` (0→0xFFFF) sets all bits.
   (b) Bypass must undo Phase A+B's 15 `:` increments (15 `;` ops).
   (c) NOP filler payload 1017: 64th codeword of [11,6,4] code, both
   1-bit and 2-bit data-error safe (all decode to NOP). Payload 15 was
   unsafe (8/11 single-bit flips → real opcodes N/n/e/w).
   (d) `z` swaps bit0 of [H0] with [H1], not [EX] (ISA doc corrected).
9b. ~~Top-down rewind loop for uniform sweep frequency.~~ ✓
   `programs/immunity-gadgets-v4-loop.py`. Replaces v3's ping-pong
   bounce with a rewind loop: on hitting bottom boundary, IX loops
   row-by-row back to top, then resumes downward. R+7 layout adds
   return row. 16-op handler: `/ D & B D A m T : % ; T m C ; \`.
   `&` re-entry gate: first entry CL=0 (NOP), return row sets CL≠0
   via `;` so `&` fires on subsequent iterations. `C` at end advances
   IX from top boundary back into scan area.
   Effectiveness: 33% better worst-case gap, ~14% longer MTTF,
   robust across all noise rates and grid widths. See sweep-model.py.
9c. ~~Low-EX-waste )P conditional advance.~~ ✓
   `programs/immunity-gadgets-v5-low-waste.py`. Replaces CL-based `&`
   merge gates and `T Z ]` waste deposits with EX-based `)` merges
   and `P` dirty-marking. Invariant: EX sits on a dirty cell in
   neutral state. Handler/bypass paths include `]` to advance EX
   to clean cell; `)` fires on [EX]==0 (S→E merge); `P` re-dirts.
   Non-handler path: `)` NOP (EX dirty), `P` harmlessly increments.
   Key changes from v4: horizontal handler `/ ] ; T m B C U \`
   (9 ops, includes test undo), rewind handler 17 ops using `(`
   re-entry with P-based signaling (`/ D ] ( B D A m T : % ; T m
   C ] \`): return row does `; T m P` instead of `; T m ;` — no CL
   accumulation across iterations, CWL stays clean, no T Z ] deposit
   needed at exit. Main merge `(` at col 2 (\ if [EX]!=0): bypass
   arrives South with dirty EX (fires S→E), correction arrives East
   with clean EX from Phase G (NOP). Bypass does zero EX consumption
   (just uncomputes stomach — PA=0 for clean cells). Phase G `+Z]+Z]`
   deposits both EV and PA; `+` before each Z bumps payload by 1 to
   guarantee non-zero trail cells (no blanks). PA MUST be deposited:
   PA=1 residual (from bit-0 errors) causes false-positive correction
   on next cycle that actively corrupts via j [IX]^=1.
   374 ops, W=100, 58% clean-path savings. Zero EX consumption on
   non-boundary non-correction steps.
   **P-wrapping**: for the full gadget, not a concern — Phase G / bypass
   resets EX each cycle (max payload ~4). For standalone boundary
   scanners (manual-boundary-low-garbage): with 2 P per cycle (even
   step), payload stays odd → never hits 0. Adding a 3rd P (coprime
   step 3) would visit all values including 0. Width < 1024 is safe
   for horizontal boundary resets (even payload wraps after ~1023 steps).
10. ~~Metabolism/compression: replace infinite-zero reservoir with
    finite fuel.~~ ✓ Agent-v1 combines immunity + metabolism.
    XOR-of-identical-runs: EX walks east through fuel, XORs each cell
    against a reference in H1. Matches → zeros (fuel for correction).
    Mismatches → walk-back to last dirty cell. Conditional re-entry
    gates: `)` (EX-gated) for advance/walk-back, `&` (CL-gated) for
    compression loop. `:` accumulator tracks iterations; 2 zeros
    consumed per metabolism cycle (accumulator + old reference dump).
    R+11 layout per gadget (3 metabolism rows: return, main, corridor).
    GUI "free food" cheat auto-refills fuel when contiguous food
    stretch < 2× bite_size. `programs/agent-v1.py`.
11. Reversible noise injection (multibaker-map style): a stored iid
    string determines when to swap two random bits on the grid.
    Deterministic at micro-level (reversible), stochastic-looking at
    macro-level. Same mechanism could serve as reversible waste sink.
12. ~~Non-zero boundary cells: 0xFFFF as boundary marker.~~ ✓
    Payload 2047 (0xFFFF), shown as `~` in GUI/REPL. Not a valid opcode
    (decodes to NOP). Testable with `m T : ? ; T m` (`:` wraps payload
    2047→0, `?` fires on zero). Used in v4 rewind loop for IX boundary
    detection. Enables agents in non-zero soup where zero ≠ empty.
13. Adaptive sweep boundaries via IX + boundary cell probe.
14. Non-zero background: agents metabolize compressible data for energy.

## Design Decisions Log

- **x -> X rename (v1.6)**: byte-level swap promoted to uppercase `X`.
  Lowercase `x` now means XOR. This frees lowercase letters for bit ops.
- **Bit-level ops (v1.6)**: `x` (XOR), `r`/`l` (rotate), `f` (bit-0
  Fredkin), `z` (bit-0 H1 swap). Motivated by need for carry detection,
  LEB128 encoding, and future error correction.
- **GP = garbage pointer**: records "breadcrumbs" for reversibility.
  Loops use `( P ... %` pattern. Nested loops use monotonic GP advance.
- **Zero-terminated LE base-256**: the chosen multi-cell integer encoding.
  The zero terminator doubles as a growth digit on carry overflow.
- **H2 scan head (v1.9)**: programmable head for cross-gadget correction.
  Chosen over auto-boustrophedon head because: (a) on large grids, the
  scanning pattern should be in gadget code, not hardware; (b) agents need
  to detect boundaries adaptively, not assume a fixed sweep topology;
  (c) programmable H2 + `V` test bridge enables future boundary detection.
  Key insight: copy-down pattern (`m`/`j`) means only H2 touches
  remote rows, eliminating the H0 shuttle problem entirely.
- **Nearest-codeword payload decoding**: the d_min=4 opcode encoding
  ([11,6,4] linear code) is now used as an error-CORRECTING code, not
  just error-detecting. Each 11-bit payload within Hamming distance 1
  of a valid opcode codeword decodes to that opcode (not NOP). This
  means a single data-bit error in an opcode cell still executes the
  CORRECT opcode. Safety: 2-bit errors → NOP (guaranteed by d_min=4).
  Each opcode has a "neighborhood" of 12 payloads (1 center + 11
  single-bit neighbors). With the current 62 non-NOP opcodes, 744 of
  2048 payloads select non-NOP instructions and 1304 select NOP.
- **NOP filler = payload 1017**: the 64th (last unused) codeword of the
  [11,6,4] opcode code. As a true codeword, it has d_min=4 from all
  other codewords: all 1-bit AND 2-bit data errors still decode to NOP
  (0/55 two-bit pairs → real opcodes). Data-bit distance 8 from zero
  (robust edge detection). Previous choices were worse: payload 15
  (8/11 one-bit flips → real opcodes!), payload 1019 (1-bit safe but
  30/55 two-bit → real opcodes). Lesson: NOP filler must be a codeword
  of the opcode code, not just "in the correction ball."
- **`;` not `:` for merge-gate signaling**: `:` increments CL from 0 to
  1. Value 1 = bit 0 only. The `&` mirror tests `grid[CL] & DATA_MASK`,
  and bit 0 is a Hamming parity position NOT in DATA_MASK (0xFEE8). So
  `1 & 0xFEE8 = 0` and `&` never fires. `;` decrements 0→0xFFFF (all
  bits set), making `&` fire correctly.
- **Probe-bypass architecture**: check overall parity before expensive
  Hamming correction. Clean cells (95%+) take a short bypass path.
  The bypass must undo all CL increments from Phase A+B (15 `;` ops)
  plus one more `;` for merge-gate signaling. The "stomach" (working
  area) has 9 fixed cells; GP ("the mouth") roams the waste row.
- **0xFFFF boundary rows** (replacing blank rows): boundary rows use
  0xFFFF (payload 2047, shown as `~`). Tested via `m T : ? ; T m` —
  `:` wraps payload 2047→0, `?` fires on zero. Works in non-zero
  environments where zero cells are not reliably empty. Previous design
  used blank (zero) rows, which was fragile on non-zero backgrounds.
- **GP → EX, H2 → IX rename**: GP (garbage pointer) renamed to EX
  (exteroceptor) — the external-facing head that roams the environment.
  H2 (scan head) renamed to IX (interoceptor) — the internal-facing
  head that scans for and corrects errors. Both are two-character names
  matching H0, H1, CL convention. The biological metaphor: perception
  (EX) vs interoception (IX). Opcode chars unchanged.
- **Rewind loop vs ping-pong (v4)**: top-down rewind loop replaces
  ping-pong vertical bounce. Ping-pong's worst-case gap scales as
  (2S−1) sweeps (boundary rows wait nearly twice as long as interior).
  Rewind loop: every row has gap = S sweeps (uniform). Cost: 13 extra
  ops (373 vs 360), 1 extra scan row (return row), 28 more clean-path
  steps. Benefit: 33% shorter worst-case gap → ~14% longer MTTF.
  The `&` re-entry gate solved the first-vs-subsequent iteration
  problem: first entry has CL=0 so `&` is NOP; return row sets CL≠0.
  Crossover at +105 extra ops — well above current +13.
- **NOP guards for reversibility (v1.13)**: two new guard classes added.
  (1) IP-cell write guard: data ops that write to the IP's own
  instruction cell are NOP, preventing step_back from reading a modified
  opcode. Same principle as existing head-overlap guards. (2) G value
  guard: G is NOP when grid[H0] ≥ grid_size, removing the lossy modulo
  clamp. Also confirmed that Δp arithmetic (payload increment etc.) was
  already bijective on all 65536 cell values — it extracts raw data bits,
  not nearest-codeword payloads, so error patterns are preserved through
  arithmetic. The initial suspicion that Δp ops broke on corrupted cells
  was wrong.
- **CL-overlap NOP guards (v1.14)**: R, L, and Y use [CL] as a rotation
  parameter and write to [H0]. When H0==CL, the write changes the
  parameter that step_back reads, making the operation irreversible.
  Guard: R, L, Y are NOP when H0==CL. Discovered via snapshot-based
  round-trip testing at 262207 steps — the first step where head
  degradation caused H0 and CL to alias the same cell. Verified with
  2M-step round-trip (466 noise flips, 1588 cells changed, 0 diffs).
- **Inline ECC (v1.16, reverted in v1.17)**: v1.16 made
  `_CELL_TO_PAYLOAD` correct single-bit errors on read via the Hamming
  syndrome, and used it for instruction fetch. Motivation: the IP should
  read the "true" payload, not a corrupted one. Δp arithmetic kept a
  separate `_CELL_TO_PAYLOAD_RAW` table (uncorrected) for bijection.
  Empirical MTTF comparison (10 trials × 3 noise rates, 2M cap) showed
  no significant difference. v1.17 (Martin Biehl) removed the inline
  stage from forward and reverse fetch and from CLI/GUI labels, since
  the [11,6,4] opcode decoder already gives the same result on all
  1- and 2-bit errors (see "Instruction Fetch Rule" at the top). The
  instruction fetch is now independent of parity bits; the parity bits
  are a resource for the repair program (`I`, `V`, `j`), not for the
  physics of fetch. Rotation operands (`R`, `L`, `Y`) keep the decoded
  read. Regression tests: `test_instruction_fetch.py`.
- **Why fb2d stays the main line (2026-12)**: 2D was adopted because it
  seemed the only way to branch reversibly without a history. That was
  wrong: Aram Ebtekar, with ChatGPT, found the symmetric-bracket 1D
  design (fb1d8, then fb1d). Steve keeps fb2d as the main line anyway
  because it leaves room for replication (port plan, "Decision
  (2026-10-16)"): on a line a child can only be placed at an end, so a
  1D family is a queue and not a population; a 1D IP cannot cross its
  own garbage trail; fb2d has NOP lanes and room beside the parent. The
  fb2d gates are the fixed number of IPs and head capture. The
  "Computational Life" soup was run on fb1d8 (M6, 2026-12-05,
  `docs/fb1d-soup-results.md`): no replicators from random soups under
  either protocol, none with zero reservoirs of 10% to 75%, and 1%
  seeded hand-built replicators extinct within a few hundred epochs,
  while BFF in the authors' code transitions and its seeded replicators
  take over. Untested: a continuously fed reservoir, a sturdier
  replicator. The README's "Relation to Computational Life" states
  these results; keep it in step with the results doc. fb1d is for
  working out mechanisms.
- **Turing-completeness proofs (2026-12)**: the old sketch is replaced
  by `docs/turing-completeness.md`. The fb2d proof deliberately uses
  head positions, not cell values, as counters, so 16-bit cells and
  `P` wrap-around are irrelevant to it. It needs empty counter rows
  (the blank-background requirement) and a torus wider than the largest
  counter value.
