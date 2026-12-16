# Using the simulator

*Written by Claude, working with Steve.*

There are three ways to run fb2d: the browser page `fb2d.html`, which
is the best way to watch the agent; an older browser GUI served by a
small Python program; and a command-line REPL.

## The browser page: `fb2d.html`

Open <https://spetey.github.io/toy-agent/fb2d.html>, or open `fb2d.html` in a browser straight
from the folder you downloaded. It is one self-contained file with its own copy of the simulator,
written in JavaScript. There is nothing to install, it needs no
server, and it works offline. Nothing you do on it is sent anywhere.

### Watching the agent

The narrow Wikivore is loaded when the page opens. Press **Run the
demo** in the side panel. That turns on noise at 300 flips per million
rounds with seed 8 and starts playing; the Food cheat is already on.
With that seed the agent is still running after six million rounds.

The example menu at the top left has five groups:

| Group | What is in it |
|-------|---------------|
| The agent | The narrow Wikivore (the flagship) and the wide one |
| Parts of the agent | Repair only, which cannot eat and needs **Waste**; eating only |
| Tutorial | The six small programs of [tutorial-fb2d.md](tutorial-fb2d.md) |
| Turing completeness | Two counter machines from [turing-completeness.md](turing-completeness.md) |
| Small programs | Fibonacci and factorial |

The last two entries open a `.fb2d` file from your disk (you can also
drag one onto the page) and make a blank grid. Adding `?load=name` to
the page's address opens it on that example, for instance
`fb2d.html?load=tutorial-5-loop`.

### Agent view

The page opens in agent view, which describes the grid in the agent's
own terms. Press `V`, or the **Agent view** button, to switch it off
and see the bare grid.

On the grid:

| Marking | Meaning |
|---------|---------|
| Outlined, named bands | The organs of each copy: immune system, metabolism, stomach, and the row of food, zeros and waste |
| Red and orange arrow cells | The instruction pointers of copy A and copy B |
| Blue ring | A copy's eye: its interoceptor `IX`, on the partner cell it is checking |
| Yellow cell | Differs from the program as loaded in one bit |
| Red cell | Differs in two or more bits |
| Red ring, fading | Noise flipped a bit here a moment ago |
| Green ring, fading | A repair happened here a moment ago |
| Orange cells `A` to `D` on the bottom row | Food: runs of identical cells |
| Blue `0` on the bottom row | Zeros ready to spend |
| Grey cells on the bottom row | Waste: zeros already spent |
| `o` | Filler no-op |
| `~` | Wall |

The heads of each instruction pointer are outlined in both views: `H0`
cyan, `H1` green, `CL` purple, `IX` blue, `EX` gold. The status line
under the toolbar gives their coordinates.

In agent view, damage is judged by comparing each cell with the
program as it was loaded, so the page can tell a repaired cell from a
miscorrected one. With agent view off, cells are coloured by their own
Hamming check instead: yellow for a correctable single-bit error, red
for a detected double error.

The side panel has one card for each copy. It says in words what the
copy is doing at this moment (examining a cell, taking the clean
shortcut, repairing, eating), shows gauges for zeros ready, food, waste
and the hunger countdown, and counts checks, sweeps, repairs and meals.
Below the cards are the state of the world (noise, cheats, whether
both copies are still running) and the **Events** list: every flip,
repair, meal and refill, with its round. Click an event to find its
cell. If a copy's instruction pointer leaves its body, the card says
so; that copy is broken.

The agent view is a commentary computed by the page from the outside,
by watching the grid. The agent itself has no access to it, and it
changes nothing about how the simulation runs. It is available for the
three examples whose layout the page knows (the two agents and the
repair-only pair). For other programs the panel shows a card for each
instruction pointer with its position and next instruction.

### The food row as a conveyor

A copy's food row is a ring of cells, as wide as the grid. EX walks
east along it, leaving waste behind, and the Food cheat turns that
waste back into food, which EX meets again one lap later. Drawn cell
for cell, EX goes round and round.

With **Conveyor** on (the default in agent view) the same ring is
drawn unrolled from the copy's newest waste cell. That cell keeps a
fixed place a quarter of the way along the row. Left of it is the
waste the copy has left behind, fading with age; right of it are the
zeros it can spend and then the food, in the order EX will come to
them. Each time the copy makes a cell of waste the row slides one
place west, and one cell of food comes in at the right. During a meal
EX walks out east to the food and back.

Three things in this drawing are not cells of the grid. The faded
waste on the left has already been turned back into food by the cheat
(only the newest one or two waste cells still exist); that food is
drawn on the right, where the copy will meet it. A cell marked ⋯
stands for zeros that are left out so that the food beyond them fits
in the row. Dark empty places mean no waste yet (left) or no more
food (right, with the Food cheat off). Hovering says which is which.
The simulation is the same with Conveyor on or off, and in edit mode
the row is always drawn as it is.

Now and then a lone grey waste cell sits among the food on the right.
That is real: the cheat always spares one waste cell, the one in the
highest column, and after EX has wrapped past column 0 that is not the
newest one.

### Controls

| Control | Key | What it does |
|---------|-----|--------------|
| Timescale: step, check, sweep | `1` `2` `3` | How far the arrows go, and what Play counts in (see below) |
| ◀ ▶ | ← → | Back or forward by one unit of the timescale; with Shift, ten |
| Play, ◀ Play | Space, Shift + Space | Run forward or backward. The speed is in units of the timescale per second, 20 to begin with. The slider covers 1 to 200; the box beside it takes any typed speed (Enter applies it), or `max` |
| go to round (box beside the round counter) | `J` | Type a round number and press Enter to run there, forward or backward, at full speed. `204,000`, `204k` and `1.5M` all work. Space stops it |
| previous, next (on the Events list) | `,` and `.` | Run back to the previous event or forward to the next one. An event here is an eye about to step onto a damaged cell, a repair, a meal or a death. (For grids without the agent view's anatomy, a flip.) |
| an eye about to step onto a damaged cell: ◂ ▸ | `Shift` + `A`, `A` | Run until the round in which a copy's eye (IX) steps onto a damaged cell of its partner, and stop just before that step. The next step shows the eye arrive; the repair follows within that check |
| … onto a cell with two flips: ◂ ▸ | `Shift` + `D`, `D` | The same, for a cell with two or more flipped bits. In the Events list these visits, and the flips that caused them, are in red |
| a death: ◂ ▸ | `Shift` + `X`, `X` | Run until a copy dies, that is, until its instruction pointer leaves its body. Forward stops just after, backward just before. The search gives up after 50 million rounds; Space stops it |
| (after any of the jumps above) | | The timescale is set to step, so the arrows and Play then show what happens next one step at a time. Press `2` or `3` for checks or sweeps again |
| Hover box (bottom bar) | `H` | Turn the box of details that follows the pointer over the grid on or off. With it off you can point at cells while talking; the right of the bottom bar still names the cell under the pointer. "Run the demo" turns it off (for that visit only) |
| Reset | `R` | Return to round 0 |
| Noise | `N` | Toggle noise; rate (flips per million rounds), bit type (any, parity, data) and seed are beside it |
| Food | | Toggle free food: the food row is restocked when food runs low. Offered for copies that eat |
| Conveyor | `B` | Draw each food row as a conveyor (see below). On to begin with; only the drawing changes |
| Waste | `G` | Toggle waste cleanup: dirty working cells are swapped for zeros from an outside pool. Offered only for copies that cannot eat (the repair-only example) |
| Agent view: on / off | `V` | The commentary layer on or off |
| Fit, zoom | `F`, `+` `-`, scroll wheel | Fit the grid to the window, zoom; drag to pan |
| Follow | | Keep the instruction pointer in view (center, edge, off) |
| Edit | `E` | Edit mode |
| Help | `?` | Show the shortcut list |

The three timescales:

- A **step** is one round: every instruction pointer takes one step.
- A **check** is one cycle of the followed copy's program, ending when
  its pointer is back at the top. That is one partner cell examined:
  86 rounds in the narrow agent when the cell is clean, more when the
  cycle includes a repair or a meal. A repair or a meal can last many
  checks of the partner; while the followed copy is away on one, each
  check the partner finishes counts as the unit instead, so that
  neither eye moves more than one cell at a time.
- A **sweep** runs until the copy's eye is also back where it started:
  the whole partner examined. In the narrow agent that is about 660
  checks, some 60,000 rounds.

You do not have to know those numbers. The page finds the end of a
check or a sweep by watching the pointer, and the tooltip on each
timescale button gives the measured length once a few have gone by.
For programs that are not the agent, the middle button reads **lap**:
until the pointer is back at its starting cell and heading.

The red and green rings mark what has just happened: the last few
checks when the page is standing still, about a second and a half of
play when it is running, and never more than six at once. The world
bar offers only what can act on the loaded grid, so the tutorial
programs, which have no walls for noise to fall between, show no
world bar at all.

Everything is reversible, including noise, food delivery and waste
cleanup: stepping back undoes them, and the counts and the event list
run backward with the grid. Hover over a cell to see its value, its
Hamming check, and the instruction it selects.

Noise only falls on rows that lie between two wall rows, that is, on
the agents' code. A seed fixes the whole list of flips, so the same
seed gives the same run every time. Seeds matter: on the narrow agent
at 300 flips per million rounds, seed 8 runs past six million rounds
and seed 42 breaks near round 204,000.

### Saving

The **⋯** menu saves the current grid as a `.fb2d` file, which the
Python tools can also read. It also saves and loads a **snapshot**:
the starting grid, the settings, and the round number. Loading a
snapshot replays the run from round 0, noise included, so it restores
the state exactly.

### Editing

In edit mode, click a cell to choose an instruction from a picker, or
type a raw 16-bit value. Drag to select a region; then copy, cut,
paste (Ctrl or Cmd with C, X, V), or delete. The edit bar has buttons
to add and remove instruction pointers and to place a head by clicking
a cell. Outside edit mode too, right-click a cell to attach a note and
Shift-drag to label a region; clicking an IP's name in the status line
shows or hides its heads.

### How the page is kept honest

The page's simulator is a second implementation, so it is tested
against the Python one. `python3 test_fb2d_html.py` (it needs Node.js
and Flask) runs every grid in `programs/`, the agents under noise with
the cheats on, and a set of random grids, in both implementations,
forward and backward, and compares every cell and every head. Noise
uses the same random number generator as Python, so a seed gives the
same run in both. The example grids inside the page are copied from
`programs/` by `python3 embed_fb2d_examples.py`; run it again after
rebuilding a grid.

## The older server GUI

`fb2d_gui.html` is the page that `fb2d.html` grew out of. It draws the
same grid but leaves the simulating to the Python simulator, through a
small Flask server. It has no agent view, and its file menu lists
every grid in `programs/`, including the historical ones.

```bash
pip install flask
```

```bash
python3 fb2d_server.py
```

Open <http://localhost:5001>. To run a second instance, give another
port: `python3 fb2d_server.py 5002`. Load **agent-v1-narrow-w46**,
click **Food**, click **Noise**, and press Space. Its **Batch** box
sets how many rounds run per frame. In this GUI, yellow and red cells
are coloured by their own Hamming check, and nonzero cells on a food
row are green.

![The narrow agent in the older GUI](img/wikivore-narrow-gui.png)

## Command-line REPL

```bash
python3 fb2d.py
```

| Command | What it does |
|---------|--------------|
| `load <name>` | Load a grid from `programs/`, for example `load agent-v1-narrow-w46` |
| `show`, `vals`, `both` | Display the grid as instructions, as numbers, or both |
| `step [n]` or `s [n]` | Run `n` rounds forward (default 1) |
| `back [n]` or `b [n]` | Run `n` rounds backward |
| `run [n]`, `runback [n]` | The same with a default of 100 |
| `zero` | Run all the way back to round 0 |
| `ip`, `addip`, `rmip` | List, add, and remove instruction pointers |
| `h0`, `h1`, `cl`, `ix`, `ex` | Show or set a head of the active IP |
| `row <r> [c] <code>` | Write instructions along a row |
| `cell <r> <c> [v]` | Show or set one cell |
| `trace` | Print each step as it runs |
| `save <name>` | Save the current state |
| `help` | The full command list |

The REPL has no noise or food. Those live in the browser page, the GUI
server, and the test scripts under `programs/`.

## The one-dimensional workbenches

`fb1d.html` and `fb1d8.html` are single files with their own
interpreters, like `fb2d.html`. Open them directly in a browser.
`fb1d.html` includes the 1D agent as its "agent" example, and
[tutorial-fb1d.md](tutorial-fb1d.md) is a guided introduction that uses
its "blank" tape.
