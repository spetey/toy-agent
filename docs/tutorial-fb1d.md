# fb1d in eight small steps

*Written by Claude, 2026-12-09 (v1.1).*

fb1d is the one-dimensional sibling of fb2d: the same 16-bit cells and
the same rule that every step can be undone, on a tape instead of a
grid. It is the smaller language and the quicker one to learn. This page
teaches it by example, in the browser.

Every example below is checked by `python3 programs/tutorial-fb1d.py`.
The companion page for the two-dimensional language is
[tutorial-fb2d.md](tutorial-fb2d.md); the two can be read in either
order.

## Setting up

Open the file `fb1d.html` in a browser. No server or installation is
needed, but the file has to be on your computer: GitHub shows its
source text and does not run it. Download the repository (the green
**Code** button, then "Download ZIP"), or just that one file, and
double-click it.

Choose **blank** in the **example** list. Scroll down past the tape to
the panel **Your program (blank tape)**. It has a box for your program
and two fields that matter here:

| Field | Example | Meaning |
|---|---|---|
| code | `+++>++` | your program; it is placed at address 0 |
| data | `21=7,7,7` | put 7, 7, 7 in cells 21, 22, 23 |
| heads | `a=20 b=40` | where the two data heads start |

Press **build a fresh tape from these fields** after changing them. Then
**step ▶** runs one instruction, **◀ back** undoes one, and **run to p =**
runs to the end of your code. (Leave the **by** list next to those
buttons on "step"; "visit" and "pass" are for the agent examples.) The
status line shows the step count and where everything is.

The tape is a row of numbered cells. Your code sits in the first few.
The **IP** (instruction pointer, the red box) marks the cell about to be
executed. Each step does that cell's instruction and moves the IP one
cell to the right. Data lives further along the same tape, and two
**heads** called `a` and `b`, shown as coloured dots, point at it.

## 1. Arithmetic and moving

Code `+++>++`, data empty, heads `a=20`. Build, then step six times.

| Instruction | Meaning |
|---|---|
| `+` `-` | add, subtract one at the cell under `a` |
| `>` `<` | move `a` one cell right, left |

Cell 20 becomes 3; `a` moves to 21; cell 21 becomes 2. Press **◀ back**
six times and it is all undone.

Cells count from 0 to 2047 and wrap: with code `-` and nothing else,
cell 20 becomes 2047.

As in fb2d, there is no instruction that sets a cell to a given value.
"Set this to 5" cannot be undone, because it forgets what was there.

## 2. Copying is XOR

Code `.`, data `20=5`, heads `a=20 b=30`.

| Instruction | Meaning |
|---|---|
| `.` | XOR the cell under `a` into the cell under `b` |
| `,` | XOR the cell under `b` into the cell under `a` |
| `}` `{` | move `b` one cell right, left |

XOR combines two numbers bit by bit: each bit of the result is 1 where
the two inputs differ. Three facts about it are all you need.

- XOR into a zero is a copy. After one step, cell 30 holds 5.
- Doing it twice undoes it. With code `..`, cell 30 ends at 0 again.
- XOR into something that is not zero is a mixture, not a copy. With
  data `20=5 30=3`, cell 30 ends as 6 (binary 101 and 011 differ in two
  places, giving 110).

So the way to copy in a reversible language is to XOR into a cell you
know is zero. **Clean zeros are what copying is made from.** That one
fact is most of the economics of this project.

Try heads `a=20 b=20`. Nothing happens. XOR of a cell with itself would
always give zero, which would forget the value, so the language declares
that case a no-op. fb1d has three such **guards**; each exists to keep
some step undoable.

## 3. The bracket pair

Code `[>]`, data `21=7,7,7`, heads `a=20`. Press **run to p =**.

`a` walks right from cell 20, over the three 7s, and stops on cell 24,
the first zero. That took nine steps.

The rule for brackets is short, and it is the only unusual thing in the
language:

> At `[` **and** at `]`, look at the cell under `a`. If it is not zero,
> jump to the other bracket of the pair. Either way, carry on from the
> next cell.

Read as a loop, `[ body ]` therefore means:

- at `[`: skip the body unless the cell is **zero**;
- at `]`: go round again while the cell is **not zero**.

In the example the cell under `a` is zero at the start, so the body `>`
is entered. Then `a` is on a 7, so `]` sends the IP round again, and
again, until `a` lands on a zero.

Try heads `a=21`. Now `a` starts on a 7, so `[` jumps straight to `]`
and the program is over in one step. Try `a=24`: the body runs exactly
once.

**Why both brackets ask the same question.** Step backward from just
after a `]`. Did the IP get there by falling through `]`, or by jumping
from `[`? If the cell under `a` is zero it fell through; if not it
jumped. The question has an answer because both brackets tested the same
cell for the same thing, and a jump does not change the cell. In
ordinary Brainfuck `[` jumps on zero and `]` on nonzero, and the
question has no answer, which is why Brainfuck cannot run backward.

The cost is that an fb1d loop is not "while x is not zero". It starts on
a zero, runs while it sees nonzero, and ends on a zero. Getting used to
that is most of learning the language.

## 4. A loop that copies

Code `[.>}]`, data `21=4,5,6`, heads `a=20 b=40`. Run it.

This is step 3's walk with a copy on every pass: `a` walks along the
source, `b` walks along a stretch of zeros, and `.` copies each cell
across. Cells 41 to 43 end as 4, 5, 6, and the source is untouched.

It works because the source is bracketed by zeros (cell 20 to start on,
cell 24 to stop on) and because the destination was clean.

## 5. If

Code `?P!`, data `20=9`, heads `a=20 b=30`.

| Instruction | Meaning |
|---|---|
| `?` … `!` | a bracket pair like `[ ]` with the test reversed: skip unless the cell under `a` is **not zero**; go round again while it is **zero** |
| `P` `Q` | add, subtract one at the cell under `b` |

Cell 20 is not zero, so `?` lets the IP in, `P` adds one to cell 30, and
`!` lets it out. With data empty, cell 20 is zero and `?` skips to the
end: cell 30 stays 0.

So `? X !` is "if the cell under `a` is not zero, do X", provided X
leaves that cell and `a` alone. In the same way `[ X ]` is "if it *is*
zero, do X": try `[P]` with and without `20=9`.

There are two more pairs, the same two tests applied to the cell under
`b` instead:

| Pair | Tests | Enters on | Repeats while |
|---|---|---|---|
| `[` `]` | cell under `a` | zero | not zero |
| `?` `!` | cell under `a` | not zero | zero |
| `(` `)` | cell under `b` | zero | not zero |
| `%` `&` | cell under `b` | not zero | zero |

A pair of one kind can sit inside a pair of another kind, or straddle
it; each kind is matched separately.

## 6. A loop that counts, and what it costs

Here is the job: cell 20 holds $x = 3$, cell 19 holds $y = 5$; add $x$
into $y$ by counting $x$ down.

Try the obvious thing first. Code `?-<+>!`, data `19=5,3`, heads
`a=20 b=40`. The body `-<+>` takes one from $x$ and gives one to $y$.
But it runs once and stops, leaving 6 and 2: `!` goes round again only
while the cell is zero. Use `[ ]` instead and the body is not entered at
all. No single pair gives "repeat while $x$ is not zero", and step 3
said why: such a loop forgets how many times it went round.

So write it down. Code:

```
(}-<+>?P!)
```

with the same data and heads. Run it: cells 19, 20 end as 8 and 0.

Read it from the inside out.

- `-<+>` is the body: $x$ down, $y$ up, `a` back on $x$.
- `?P!` is step 5's "if": it puts a 1 under `b` if $x$ is still not
  zero.
- `(` … `)` repeats while the cell under `b` is not zero, that is, while
  the note just written says "more to do".
- `}` at the top of each round moves `b` to a fresh cell for the next
  note.

Look at cells 40 onward afterwards: `0 1 1 0`. That is the **history**:
round again, round again, stop. The loop is reversible because the
history is still there to say how many rounds to undo. Press **◀ play
backward** and watch it be consumed.

The 3 that was in $x$ has not been destroyed. It has been moved, in a
different notation, to the history. And the history took up clean tape:
cells that were zero now hold notes, and `b` has moved on past them.
**A program that forgets has to pay, in clean cells, for each thing it
forgets.**

(This loop always does at least one round. The full "while" form, which
copes with $x = 0$, is `?P!%}(}-<+>?P!)P&}`; it is taken apart piece by
piece in [turing-completeness.md](turing-completeness.md) §3, where it
is the whole of the proof that fb1d can compute anything.)

A loop does not have to leave a history. If the program is arranged so
that the tested cell is zero before the loop, nonzero during it and zero
after, nothing needs writing down. The `fib` example is built that way;
[fb1d8_notes.md](fb1d8_notes.md) describes the trick.

## 7. Names

The symbols are compact and hard to read. Every instruction also has a
name, and the workbench accepts either. Tick **show op names** to see
the tape in names. Step 6's loop is

```
b0[ b> a- a< a+ a> a1[ b+ ]a1 ]b0
```

| Symbol | Name | | Symbol | Name |
|---|---|---|---|---|
| `<` `>` | `a<` `a>` | | `{` `}` | `b<` `b>` |
| `-` `+` | `a-` `a+` | | `Q` `P` | `b-` `b+` |
| `.` | `b^=a` | | `,` | `a^=b` |
| `[` `]` | `a0[` `]a0` | | `(` `)` | `b0[` `]b0` |
| `?` `!` | `a1[` `]a1` | | `%` `&` | `b1[` `]b1` |

In a bracket's name the letter is the head it tests and the digit says
what gets the IP in and out: `a0[` lets it in on zero, `a1[` on nonzero.
Names must be separated by spaces, and `#` starts a comment.

## 8. Nothing can crash

Go back to step 1: code `+++>++`, heads `a=20`. Now damage the program
with the data field, which can also flip bits: `1^3` flips bit 3 of
cell 1, the second `+`.

- Data `1^3`. One payload bit is wrong. Run it: cells 20, 21 still end
  as 3 and 2. An instruction with one flipped bit is read as the
  instruction it was.
- Data `1^3^5`. Two bits wrong. Now cell 1 is read as "do nothing", and
  the result is 2 and 2.

Either way the program runs, forward and backward. Every pattern of bits
on the tape is a legal state. Five of each cell's sixteen bits are
parity checks that let a *program* find and fix a single flipped bit;
that is what the **immunity** example does to a neighbouring block of
code, and the **dual**, **agent**, **outward** and **anylength**
examples are two such programs repairing each other.

## Where to go next

- **The other examples** in the same page: `copy`, `counter` (a binary
  counter in 15 instructions that leaves no history), `fib`, `immunity`,
  `dual`, `agent`, `outward`, `anylength`. The last is the current 1D
  agent: two programs that repair each other and eat runs of identical
  cells on a tape that grows at both ends.
- **`fb1d8.html`**, the 8-bit teaching version with only `[ ]`, has
  worked examples with a hover inspector: Fibonacci, factorial.
- **Why the brackets are reversible**, at more length:
  [fb1d8_notes.md](fb1d8_notes.md).
- **The proof that this language can compute anything:**
  [turing-completeness.md](turing-completeness.md) §3.
- **The interoceptor.** A third head, `ix`, and four instructions
  (`m I V j`) read and repair a distant cell. They are how the 1D agent
  works; see [fb1d-port-plan.md](fb1d-port-plan.md).
- **Why the project's main line is nonetheless two-dimensional:** on a
  line a child can only be built at an end, which boxes in its parent.
  [roadmap.md](roadmap.md) says more.

## The instructions used here

| Instruction | Meaning | Undone by |
|---|---|---|
| `+` `-` | cell under `a` up, down by one | each other |
| `>` `<` | `a` right, left | each other |
| `}` `{` | `b` right, left | each other |
| `P` `Q` | cell under `b` up, down by one | each other |
| `.` | cell under `b` ^= cell under `a` | itself |
| `,` | cell under `a` ^= cell under `b` | itself |
| `[` `]` | jump to partner if cell under `a` ≠ 0 | themselves |
| `?` `!` | jump to partner if cell under `a` = 0 | themselves |
| `(` `)` | jump to partner if cell under `b` ≠ 0 | themselves |
| `%` `&` | jump to partner if cell under `b` = 0 | themselves |

That is 18 of fb1d's 25 instructions. Six of the others belong to the
interoceptor. The last, `U`, reverses the direction in which `}` and
`{` move `b` (so `}` means "left" until the next `U`); the agent uses
that setting so that two identical programs can face opposite ways.
Nothing in this tutorial uses it.
