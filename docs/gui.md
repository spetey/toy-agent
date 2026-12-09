# Using the simulator

*Written by Claude, working with Steve.*

There are two ways to run fb2d: a browser GUI, which is the best way to
watch the agent, and a command-line REPL.

## Browser GUI

The GUI needs Flask.

```bash
pip install flask
```

```bash
python3 fb2d_server.py
```

Open <http://localhost:5001>. To run a second instance, give another
port: `python3 fb2d_server.py 5002`.

### Watching the agent

1. Choose **agent-v1-narrow-w46** in the file dropdown (or
   **agent-v1-w89** for the wide agent).
2. Click **Food** to turn on the free-food switch.
3. Click **Noise**. Set the rate (flips per million rounds; 200 to 300
   is lively) and a seed.
4. Press Space to play. Increase **Batch** to run many rounds per
   frame.

For the immune system alone, without metabolism, load
**immunity-gadgets-v8-correction-mask-w88** and click **Waste** in
place of **Food**.

To see ordinary programs, load **factorial** or **fibonacci**. To learn
the language from scratch, load the six **tutorial-** files in order
and follow [tutorial-fb2d.md](tutorial-fb2d.md). The two **tc-rcm-**
files are counter machines compiled to mirrors, from
[turing-completeness.md](turing-completeness.md).

### What the colors mean

| Marking | Meaning |
|---------|---------|
| Red and orange arrows | The instruction pointers and their directions |
| Cyan, green outlines | `H0`, `H1` |
| Purple outline | `CL` |
| Blue outline | `IX`, the interoceptor |
| Gold outline | `EX`, the exteroceptor |
| Yellow cell | One flipped bit (nonzero syndrome, correctable) |
| Red cell | Two flipped bits (detected, not correctable from the cell alone) |
| Green cell | Nonzero data on a fuel row: food or garbage |
| `o` | Filler no-op |
| `~` | Boundary marker |
| `.` | Zero |

Hover over a cell to see its payload, its syndrome status, and the
instruction it decodes to.

### Controls

| Control | Key | What it does |
|---------|-----|--------------|
| Step forward, back | → ← | One round each way |
| Step by batch | Shift + → ← | The batch size each way |
| Play, pause | Space | Run forward; Shift + Space, or the ◀ Play button, runs backward |
| Reset | `r` | Return to round 0 |
| Noise | `n` | Toggle noise; rate, bit type (any, parity, data), and seed are beside it |
| Waste | `g` | Toggle waste cleanup: dirty working cells are swapped for zeros from an outside pool |
| Food | | Toggle free food: the fuel row is refilled when food runs low |
| Fit | `f` | Fit the grid to the window |
| Zoom | `+` `-`, scroll wheel | Zoom; drag to pan |
| Follow | | Keep the instruction pointer in view (center, edge, off) |
| Edit | `e` | Edit mode |
| Help | `?` | Show the shortcut list |

Everything is reversible, including noise, waste cleanup, and food
delivery: stepping back undoes them.

**Snapshot** saves the starting file, the settings, and the round
number. **Load Snap** replays from round 0 to restore the state, so a
snapshot of a long run takes a while to load.

### Editing

In edit mode, click a cell to choose an instruction from a picker, or
type a raw 16-bit value. Drag to select a region; then copy, cut,
paste (Ctrl or Cmd with C, X, V), or delete. Right-click a cell to attach a note. Shift-drag to
label a region. **+ IP** and **- IP** add and remove instruction
pointers, and clicking an IP's label in the status bar shows or hides
its heads.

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

The REPL has no noise or food. Those live in the GUI server and in the
test scripts under `programs/`.

## The one-dimensional workbenches

`fb1d.html` and `fb1d8.html` are single files with their own
interpreters. Open them directly in a browser; no server is needed.
`fb1d.html` includes the 1D agent as its "agent" example, and
[tutorial-fb1d.md](tutorial-fb1d.md) is a guided introduction that uses
its "blank" tape.
