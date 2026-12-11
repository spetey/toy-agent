# fb2d in seven small steps

*Written by Claude, 2026-12-10 (v1.2).*

A hands-on introduction to the language the Wikivore is written in. It
takes about half an hour, needs no background beyond having seen some
programming language once, and uses the browser page `fb2d.html`
throughout.

Each step has a tiny ready-made grid. You load it, press an arrow key,
and watch. Everything the text says will happen is checked against the
simulator by `python3 programs/tutorial-fb2d.py`, which is also the
script that builds the grids.

For the ideas behind the design, read [fb2d.md](fb2d.md) afterwards. For
the complete instruction list, see [isa.md](isa.md).

## Setting up

The simulator is a single web page, `fb2d.html`. Open it at
<https://spetey.github.io/toy-agent/fb2d.html>, or download the repository (the green **Code**
button, then "Download ZIP", or `git clone`) and open `fb2d.html` from
its folder in a browser. There is nothing to install.

The menu at the top left has a group called **Tutorial** with six
entries, numbered to match the steps below. (Each is also a file in
`programs/`, named `tutorial-1-walk.fb2d` and so on.) The keys you
need:

| Key | What it does |
|---|---|
| → | one step forward |
| ← | one step back |
| Space | play, pause |
| `r` | reset to the start |
| `f` | fit the grid to the window |
| `e` | edit mode on, off |

Hovering over a cell shows its position as (row, column) and its
**payload**, the number it holds. The page draws a zero as a dot and a
nonzero number as the number itself. A few numbers (7, 11, 13, 14 and
some larger ones) are also instructions, and a cell holding one of
those is drawn as the instruction unless a head is resting on it. When
in doubt, hover.

## 1. A walk

Choose **1 · A walk** from the menu.

```
     0 1 2 3 4 5 6 7 8 9
 0   . . . . . . . . . .
 1   → . . + + + . . . .
 2   . . . . . . . . . .
 3   . # . . . . . . . .         # = the cell H0 points at
```

The red arrow is the **instruction pointer**, the IP. It sits on a cell
and faces a direction. One step is: read the cell you are on, do what it
says, move one cell forward. That is the whole execution model.

Most cells here are empty, and an empty cell says "do nothing". Three
cells hold `+`, which means "add one to the cell under H0". **H0** is a
**head**: a marker, outlined in cyan, that points at a cell somewhere on
the grid. The IP says where the program is; the heads say where its data
is.

Press → four times. The IP walks east, reaches the first `+`, and the
cell under H0 turns green and shows 1. Two more steps: 3.

Keep going. At the right-hand edge the IP reappears on the left. The
grid is a **torus**: the right edge is glued to the left and the top to
the bottom. After ten steps the IP is back where it began, and it does
the same thing again: 6 after twenty steps.

Two things to notice.

- **There is no halt.** An fb2d program never stops. It can only go
  round.
- **You can go back.** Press ← twenty times. The payload returns to 0
  and the IP to its starting cell. There is no undo history behind this:
  the simulator looks at the cell *behind* the IP, sees which instruction
  was just done, and undoes it. Press ← five more times and you are
  *before* the start, with the payload at 2047, which is $0 - 1$ on a
  counter that wraps at 2048. The past of the starting state is as well
  defined as its future.

## 2. Mirrors

Choose **2 · Mirrors**.

```
     0 1 2 3 4 5 6 7 8 9
 1   . / → . + . . \ . .
 2   . . . . . . . . . .
 3   . . . . . . . . . .
 4   . \ . . . . . / . .
```

fb2d has no jumps. The IP only ever moves to the next cell. What it can
do is turn, and the instructions that turn it are **mirrors**, `/` and
`\`. Picture the IP as a beam of light and the mirror as drawn: an IP
going east into `\` is deflected south; going south into `/` it is
deflected west; and so on round.

Press Space. The IP runs round the rectangle for ever, one lap every 18
steps, and the `+` on the top side counts the laps in the cell under H0
(bottom right corner).

This is a loop, the only kind there is: a closed track of mirrors.

## 3. Heads and data

Choose **3 · Heads and data**. The code is one row:

```
 1   → . + + + E + + . W . .
 3   . . A B                      A = (3,2)   B = (3,3)
```

There are two heads in play now. **H0** (cyan) starts on cell A.
**H1** (green) is also on A and never moves.

| Instruction | Meaning |
|---|---|
| `+` | add one to the cell under H0 |
| `E` | move H0 one cell east |
| `.` | add the cell under H1 to the cell under H0 |
| `W` | move H0 one cell west |

Step through it and watch the two cells.

- `+ + +`: A becomes 3.
- `E`: H0 moves to B. Nothing changes value. Moving a head and changing
  a cell are different instructions.
- `+ +`: B becomes 2.
- `.`: B becomes $2 + 3 = 5$, because H1 is still on A.
- `W`: H0 goes home.

The project writes `H0` for where the head is and `[H0]` for the number
in the cell there, so `+` is `[H0]++` and `E` is `H0` moving east.

Notice what is missing: there is no instruction that says "put 5 in this
cell". Every instruction that changes a cell can be undone knowing only
the result, and "put 5 here" cannot, because it forgets what was there
before. `+` is undone by `-`, `.` by `,` (subtract), `E` by `W`.

## 4. A decision

Choose **4 · A decision**.

```
     0 1 2 3 4 5 6 7
 1   . . . / + + \ .
 2   → . . % - . & .
 4   . F . V                      F = flag, under CL    V = value, under H0
```

A third head appears: **CL** (purple), on the flag cell F at (4,1).
Conditional mirrors look at the cell under CL.

| Instruction | Meaning |
|---|---|
| `%` | a `/` mirror if `[CL]` is not zero; otherwise nothing |
| `&` | a `\` mirror if `[CL]` is not zero; otherwise nothing |

The flag starts at 1. Step: at `%` the IP is deflected north, takes the
upper path through `+ +`, comes down, and is deflected east again by
`&`. The value V goes from 10 to 12.

Now make the flag zero. Press `r` to reset, press `e` for edit mode,
click the flag cell at (4,1), type `0` in the **Payload** box of the
panel that pops up and press **Set**. Press `e` again to leave edit mode
and step. Both conditional mirrors now do nothing: the IP goes straight
along the lower path through `-`, and V goes from 10 to 9.

**Why the join is also a test.** It would be natural to end the upper
path with a plain `\`. But then a step back from the cell just after the
join would be ambiguous: did the IP come down from above or along from
the left? fb2d insists that every state have exactly one predecessor, so
the join has to be a conditional mirror that sorts the two arrivals
apart, by the same flag that split them. This is the first rule of
reversible programming: **wherever two paths merge, something must still
remember which one you took.**

It follows that neither path may change the flag. If the upper path set
it to zero, `&` would not turn the IP and it would fall out of the
bottom of the diagram.

## 5. A loop that ends

Choose **5 · A loop that ends**. This program adds $x$ into $y$ by counting $x$
down.

```
     0 1 2 3 4 5 6 7 8 9
 1   . . . / . . . . \ .
 2   → . . ( P + ; . % .
 4   . . x . . y . . c .          x = 3 under CL,  y = 4 under H0,  c = 0 under EX
```

![The loop in fb2d.html, after 12 steps](img/tutorial-fb2d-loop.png)

One more head: **EX** (gold), on the cell marked c.

| Instruction | Meaning |
|---|---|
| `;` | subtract one from the cell under CL |
| `P` | add one to the cell under EX |
| `(` | a `\` mirror if `[EX]` is not zero; otherwise nothing |

The body of the loop is `+ ;`: one more for $y$, one fewer for $x$. At
the right-hand end `%` asks whether $x$ is still nonzero; if so the IP
goes up, back along the top, and down into `(` for another round.

Press Space and watch, or step. After 33 steps the IP leaves to the
east, with $y = 7$ and $x = 0$.

Now the instructive part. Why are `(` and `P` there?

The cell `(` is a join: the IP arrives either from the left, the first
time, or from above, on every later round. By the rule of step 4,
something must tell those apart. `x` cannot: it is nonzero in both
cases. So the program keeps a **breadcrumb**: `P` adds one to c on every
round. On first arrival c is 0 and `(` lets the IP through; on every
later arrival c is not 0 and `(` turns the IP from south to east.

Look at c at the end. It holds 3. The program did not manage to
destroy the number 3 by counting $x$ down to zero. It moved it. This is
the second rule: **a reversible program cannot forget. It can only put
the information somewhere else.**

Press ← 33 times, or play backward with Shift+Space, and the loop
unwinds: $y$ back to 4, $x$ back to 3, the breadcrumb back to 0.

(Press `r` when you are done. If you let the IP go round the torus and
into the loop a second time, it finds a used breadcrumb and takes a
different route. Nothing breaks, but it is no longer the program you
were reading. Real programs move EX to a fresh cell first.)

## 6. Forgetting has a price

Choose **6 · Forgetting has a price**.

```
 1   → . . Z ] . . . . .
 3   . . v . . c . . . .          v = 7 under H0,   c = 0 under EX
```

Suppose you are finished with the 7 and want that cell back as a clean
zero. You cannot erase it; step 3 said why. What you can do is **swap it
with a zero you already have**.

| Instruction | Meaning |
|---|---|
| `Z` | swap the cell under H0 with the cell under EX |
| `]` | move EX one cell east |

Step through: `Z` exchanges them, so v is 0 and c is 7, and `]` moves EX
along to the next clean cell, ready for the next piece of rubbish.

The cell v is zero again, but only because c was zero to begin with.
The supply of zeros has gone down by one and the pile of garbage has
gone up by one. Every bit of forgetting is paid for with a known-zero
cell.

This is the fact the whole project is built around. The Wikivore repairs
itself, repair means forgetting where the errors were, and so repair
consumes zeros. It has to get new ones from somewhere, and the only
honest source is compressible structure in its environment. See
[philosophy.md](philosophy.md) for why that matters and
[agent.md](agent.md) for how the agent does it.

## 7. Nothing can crash

Choose **2 · Mirrors** again. You are going to damage it.

A cell is 16 bits. Eleven carry the payload and five are parity checks,
arranged as an error-correcting code. Hover over the mirror at (1,1):
its raw value is `0x390a`, which is 14602.

- Press `e`, click that mirror, type `14594` in the **Raw** box and
  press **Set**. That flips one payload bit. The cell turns yellow, the
  page's mark for "one bit wrong", but it still shows `/` and the
  racetrack still works. The instruction set is spaced out so that one
  flipped bit is read as the instruction it was.
- Now set it to `14626`. That is two payload bits wrong. The cell turns
  red, shows a bare number where the `/` was, and is read as "do
  nothing". Press Space: the IP runs straight
  through the broken corner, off the top of the grid, round the torus,
  and settles into some other orbit.

Nothing crashed. There is no such thing as an invalid program in fb2d:
**every pattern of bits on the grid is a state the world can be in**,
with a next state and a previous one. You can still step backward
through the wreckage.

That is the setting for the agent. Noise will flip bits in its code.
One flip is harmless for a while; two in the same cell start to change
what it does. The agent's job is to find and undo the single flips
before a second one lands, using the parity bits, at a cost in zeros.

## Where to go next

- **Watch the real thing.** Choose **Wikivore, narrow** at the top of
  the menu and press **Run the demo**. [gui.md](gui.md) explains the
  colors and controls; [agent.md](agent.md) explains what you are
  looking at.
- **See bigger programs.** Choose **Factorial** or **Fibonacci**. These were
  produced by a small compiler, `ifbc.py`, from a ten-line source in a
  conventional-looking language; [fb2d.md](fb2d.md) shows the source.
- **Write your own.** Choose **New blank grid…** at the bottom of the
  menu. In edit mode, click a cell to pick an instruction, and use the
  **IP**, **H0**, **H1**, **CL**, **EX** buttons to place the pointer and
  the heads.
- **The rest of the instruction set.** You have met 15 of the 62
  instructions. The others are more of the same (each head can move in
  four directions; there are swaps, XOR, bit rotations) plus the handful
  that read and repair a distant cell. [isa.md](isa.md) lists them all.
- **Why this is enough to compute anything.**
  [turing-completeness.md](turing-completeness.md) proves it using only
  mirrors, two conditional mirrors and four head moves.
- **The one-dimensional language.** [tutorial-fb1d.md](tutorial-fb1d.md)
  is the companion to this page.

## The fifteen instructions used here

| Instruction | Meaning | Undone by |
|---|---|---|
| `/` `\` | mirrors | themselves |
| `%` | `/` if `[CL]` ≠ 0 | itself |
| `&` | `\` if `[CL]` ≠ 0 | itself |
| `(` | `\` if `[EX]` ≠ 0 | itself |
| `+` `-` | `[H0]` up, down by one | each other |
| `.` `,` | add, subtract `[H1]` to/from `[H0]` | each other |
| `E` `W` | H0 east, west | each other |
| `;` | `[CL]` down by one | `:` |
| `P` | `[EX]` up by one | `Q` |
| `Z` | swap `[H0]` and `[EX]` | itself |
| `]` | EX east | `[` |
