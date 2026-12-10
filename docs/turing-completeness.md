# Turing completeness of fb2d and fb1d

*Written by Claude, 2026-12-09 (v1.1); the proofs are Claude's and are
checked by the test scripts named below, not by a human referee. This replaces
`tc_proof_sketch.md`, which is kept for its history and for its discussion
of the blank-background requirement.*

This page proves two things, in a form meant to be read by a person.

- **fb2d** can simulate every reversible two-counter machine, step for
  step, using eight of its instructions and without ever writing a cell.
  Reversible two-counter machines are known to be universal (Morita
  1996), so fb2d is Turing-complete.
- **fb1d** can simulate every Brainfuck program, at a cost of at most two
  fresh zero cells per loop test. Brainfuck is known to be universal
  (Böhm 1964), so fb1d is Turing-complete.

Each proof has three layers, and it is worth being clear about which is
which.

| Layer | fb2d | fb1d | Status |
|---|---|---|---|
| A known universal model | reversible two-counter machines | Brainfuck | cited, not reproved here |
| A translation into the language, with a proof that it is faithful | §2 | §3 | proved on this page |
| A compiler that carries out the translation, tested against a reference interpreter | `programs/tc-counter-machine.py` | `programs/tc-brainfuck-fb1d.py` | run it yourself |

Neither proof has been checked in a proof assistant. The tests are
evidence that the translation as *implemented* does what the proof says
the translation as *described* does; they are not a substitute for the
argument, and the argument is short enough to check by hand.

## 1. What is being claimed

Turing completeness is a claim about unbounded computation, and nothing
that fits in a finite box is Turing-complete. An fb2d torus with $R$ rows
and $C$ columns has finitely many states, and since every state has
exactly one successor and one predecessor, every run on it is a cycle.
The same is true of your laptop. So the claim has to be about the
language with the size limit removed:

- **Unbounded fb2d** is fb2d on the infinite grid $\mathbb{Z}\times\mathbb{Z}$
  instead of a torus. Nothing else changes: same cells, same instructions,
  same heads. A *finite pattern* is a grid in which all but finitely many
  cells are zero. A zero cell is a no-op.
- **Unbounded fb1d** is fb1d on the infinite tape $\mathbb{Z}$, in the same
  sense.

The torus is not left behind entirely. The instruction pointer and every
head move at most one cell per step, so a run of $T$ steps from a finite
pattern cannot tell the infinite grid from a torus that is more than $2T$
cells larger than the pattern in each direction. "Turing-complete on the
unbounded grid" therefore means, concretely: *every computation that
halts runs correctly on every sufficiently large torus*. For the
construction below "sufficiently large" is much milder than $2T$: the
torus only has to be wider than the largest number the computation
counts to.

One more convention. A reversible system on an infinite grid cannot stop,
because a state that stays put is its own predecessor, and then no other
state can lead to it. So "halting" needs a definition. Here it is: the instruction
pointer leaves the rectangle that holds the program and flies off in a
straight line through empty cells, for ever.

Cells are 16 bits and stay 16 bits. Neither proof needs big numbers in a
cell: in fb2d the unbounded quantities are positions of heads, and in
fb1d they are the lengths of the tapes.

## 2. fb2d

### 2.1 Counter machines

A **two-counter machine** has a finite set of states and two counters,
each holding a natural number $0, 1, 2, \dots$ It can add one to a
counter, subtract one, and ask whether a counter is zero. That is all.
Minsky showed in the 1960s that this is enough to compute anything a
Turing machine can: the two halves of a Turing tape can be packed into
numbers, and numbers can be packed together as $2^a 3^b 5^c\cdots$.

Following Morita, write a machine as a list of **quadruples**
$[q, i, x, q']$, read "in state $q$, do $x$ to counter $i$ and go to
state $q'$":

| $x$ | Meaning |
|---|---|
| $Z$ | applies only if counter $i$ is zero; changes nothing |
| $P$ | applies only if counter $i$ is positive; changes nothing |
| $+$ | add one to counter $i$ |
| $-$ | subtract one from counter $i$; applies only if it is positive |
| $0$ | do nothing |

A **configuration** is a triple $(q, n_1, n_2)$: the state and the two
counter values. If some quadruple applies, the machine takes a step;
if none does, it has halted.

Two conditions on the list of quadruples:

- **Deterministic.** If two different quadruples *leave* the same state,
  they are a $Z$ and a $P$ on the same counter. (So at most one applies.)
- **Reversible.** If two different quadruples *enter* the same state,
  they are a $Z$ and a $P$ on the same counter. (So at most one can have
  just been applied: look at the counter to see which.)

A machine with both properties is a **reversible two-counter machine**.
Every configuration has at most one successor and at most one
predecessor.

**Example: move.** This machine turns $(n, 0)$ into $(0, n)$.

```
[start, 2, Z, loop ]     counter 2 must be empty on the way in
[loop,  1, Z, done ]     nothing left to move: finished
[loop,  1, P, take ]
[take,  1, -, give ]
[give,  2, +, again]
[again, 2, P, loop ]     on the way round, counter 2 is not empty
```

Two quadruples enter `loop`. One is a $Z$ on counter 2 and the other a
$P$ on counter 2, so the machine is reversible: arriving at `loop` with
counter 2 empty means you came from `start`, and with counter 2 positive
means you came round the loop. An ordinary flowchart would not bother
with the test at `start`, and would not be reversible.

> **Theorem A (Morita 1996, cited).** Reversible two-counter machines are
> universal: for every Turing machine there is a reversible two-counter
> machine that simulates it.

I have not reproved this and could not get the text of the paper while
writing this page, only its abstract and later summaries, so treat the
following as orientation, not as Morita's argument. An irreversible
machine forgets things at the places where two paths of its flowchart
join. Bennett's 1973 remedy is to write down, at each join, which path
was taken. A counter machine can keep such a record as a number in an
extra counter, and Minsky's prime-power packing then squeezes any number
of counters back into two. The price is time and the size of the
numbers, which is why nobody runs programs this way. For computability
it does not matter.

### 2.2 The idea

The simulation has to represent two things: the counters and the state.

**A counter is how far a head is from a wall.** Take an empty row of the
grid and put one wall cell `~` in it (the boundary cell, `0xFFFF`: not
zero, and a no-op if executed). Park the head CL in that row. Counter 1
is the number of cells CL is east of the wall. Adding one is the
instruction `>` (CL moves east) and subtracting one is `<`. Counter 1 is
zero exactly when CL is on the wall, which is exactly when the cell
under CL is not zero, which is exactly what the conditional mirror `&`
tests. Counter 2 is the same with the head EX in another row and the
instructions `]`, `[` and `(`.

```
row of counter 1:   ~ . . . C . . . . . .      counter 1 = 4
row of counter 2:   X . . . . . . . . . .      counter 2 = 0   (EX is on the wall)
```

**The state is where the instruction pointer is.** Each state of the
machine is a place on the grid, and each quadruple is a wire of mirrors
from one place to another. This is the part two dimensions make easy:
any diagram of states and arrows can be drawn on a plane with wires that
cross, and two wires crossing at an empty cell do not affect each other.

Nothing in this scheme writes to a cell. The grid is a fixed circuit
board, and the only things that move are the instruction pointer and two
heads.

### 2.3 The eight instructions

| Instruction | What it does | Used for |
|---|---|---|
| `/` | turns the IP: East↔North, South↔West | wires |
| `\` | turns the IP: East↔South, North↔West | wires |
| `&` | acts as `\` if the cell under CL is not zero, else nothing | "is counter 1 zero?" |
| `(` | acts as `\` if the cell under EX is not zero, else nothing | "is counter 2 zero?" |
| `>` `<` | CL moves one cell east / west | counter 1 up / down |
| `]` `[` | EX moves one cell east / west | counter 2 up / down |

fb2d has 62 instructions. The other 54, including all the arithmetic and
everything to do with error correction, are not needed for universality.

### 2.4 The construction

Let the machine have $n$ states, numbered $0,\dots,n-1$, and $m$
quadruples, numbered $0,\dots,m-1$. Call quadruple number $w$ **wire
$w$**. The pattern lives in a box of $2m+n$ rows and $2m+3n+1$ columns.

| Rows | Name | Who owns them |
|---|---|---|
| $0 \dots m-1$ | north rows | row $w$ belongs to wire $w$ |
| $m \dots m+n-1$ | state rows | row $m+j$ belongs to state $j$ |
| $m+n \dots 2m+n-1$ | south rows | row $m+n+w$ belongs to wire $w$ |

| Columns | Name | Who owns them |
|---|---|---|
| $0$ | wall column | the two walls, below the box |
| $1 \dots m$ | west columns | column $1+w$ belongs to wire $w$ |
| $m+1 \dots m+3n$ | state columns | columns $m+1+3j,\ +1,\ +2$ belong to state $j$ |
| $m+3n+1 \dots 2m+3n$ | east columns | column $m+3n+1+w$ belongs to wire $w$ |

Below the box come one empty row, the row of counter 1, and the row of
counter 2, each counter row with its wall in column 0 and nothing else.

**States.** State $j$ is three cells in a line, in its own row and its
own columns:

```
[merge] [op] [op2]
```

The IP will always arrive at `[merge]` and always leave it travelling
East, onto `[op]`. Say the simulation **is in state $j$** when the IP is
on state $j$'s `[op]` cell, travelling East.

What goes in the cells depends on the quadruples that leave the state
(by determinism: none, one shift, or one or two tests on a single
counter $i$) and on those that enter it (by reversibility: none, one, or
a $Z$ / $P$ pair on a single counter). Write $t_i$ for the test
instruction of counter $i$: `&` for counter 1, `(` for counter 2.

| Quadruples leaving the state | `[op]` | `[op2]` |
|---|---|---|
| none (a halting state) | empty | empty |
| $+$ on counter $i$ | `>` or `]` | empty |
| $0$ | empty | empty |
| $-$ on counter $i$ | $t_i$ | `<` or `[` |
| $Z$ and/or $P$ on counter $i$ | $t_i$ | empty |

| Quadruples entering the state | `[merge]` |
|---|---|
| none or one | empty |
| a $Z$ / $P$ pair on counter $i$ | $t_i$ |

A state has two exits. The **east exit** is straight on, out of the right
end of the three cells. The **south exit** is downward from `[op]`,
taken when the test instruction there acts as `\` and turns the IP from
East to South. A state has two entrances: the **west port** (arriving at
`[merge]` travelling East) and the **north port** (arriving at `[merge]`
travelling South).

**Wires.** Wire $w$ is the quadruple $[q, i, x, q']$. It starts at an
exit of $q$: the south exit if $x = Z$, the east exit otherwise. It ends
at a port of $q'$: the north port if $x = Z$ and $q'$ is entered by a
pair, the west port otherwise. Its route is always the same shape, a
loop out to the east, over the top, and back in:

1. From the east exit: East along $q$'s row to the wire's east column,
   where a `/` turns it North.
   From the south exit: South down the `[op]` column to the wire's south
   row, where a `\` turns it East; East along that row to the wire's east
   column, where a `/` turns it North.
2. North up its east column to its north row, where a `\` turns it West.
3. West along its north row.
   For the north port: as far as $q'$'s `[merge]` column, where a `/`
   turns it South, and then down that column to `[merge]`.
   For the west port: as far as the wire's west column, where a `/`
   turns it South; down that column to $q'$'s row, where a `\` turns it
   East; East along the row to `[merge]`.

Every wire uses three to five mirrors, and that is the whole pattern.

**Start.** To start the machine in configuration $(q, n_1, n_2)$, put the
IP on $q$'s `[op]` cell facing East, CL in counter 1's row at column
$n_1$, and EX in counter 2's row at column $n_2$. Call this fb2d state
$\varphi(q, n_1, n_2)$. The other three heads are never used and can be
anywhere.

### 2.5 The example, compiled

`python3 programs/tc-counter-machine.py --show move 3` prints the pattern
for the move machine, started with counter 1 at 3. Here it is with rulers
added. `C` marks CL; EX is on its wall (shown `X`), since counter 2 is 0.

```
              1111111111222222222233
    01234567890123456789012345678901
 0            /              \
 1    /                       \
 2     /                       \
 3      /                       \
 4       /                       \
 5        /                       \
 6          (                              start    [op] at column 8
 7        \   (&               /           loop     [merge] 10, [op] 11
 8    \                                    done     (all empty: halts)
 9     \             &<         /          take     guard 17, < at 18
10      \               ]        /         give
11       \                 (      /        again
12          \                /
13             \              /
14
 .
19  ~  C                                   counter 1 = 3
20  X                                      counter 2 = 0
```

Follow wire 0, `[start, 2, Z, loop]`. The IP starts on the `(` at row 6,
column 8, facing East. EX is on its wall, so `(` acts as `\`: the IP
turns South. It runs down column 8 to row 12 (wire 0's south row), where
`\` turns it East; along row 12 to column 25 (wire 0's east column),
where `/` turns it North; up column 25 to row 0 (wire 0's north row),
where `\` turns it West; along row 0 to column 10, which is `loop`'s
`[merge]` column, where `/` turns it South; down column 10 to the `(` at
row 7. EX is still on its wall, so this `(` acts as `\` again and turns
the IP from South to East, onto `loop`'s `[op]`. One machine step, 58
fb2d steps.

The other way into `loop` is wire 5, from `again`. It arrives along row 7
from the west, travelling East, at the same `(`. By then counter 2 is
positive, EX is off its wall, `(` does nothing, and the IP passes
straight through onto `[op]`. The single cell `(` joins the two paths,
and which way the IP came can be read off counter 2. That is the
reversibility condition on the machine, doing its job on the grid.

The whole run $(\textit{start},3,0)\to\dots\to(\textit{done},0,3)$ is 14
machine steps and 848 fb2d steps, and 17 more for the IP to leave the box
from `done`.

### 2.6 Proof that the simulation is faithful

> **Theorem B.** Let $M$ be a reversible two-counter machine and $G_M$
> the pattern of §2.4. For every configuration $c$ of $M$:
>
> 1. if $M$ steps from $c$ to $c'$, then unbounded fb2d started in
>    $\varphi(c)$ reaches $\varphi(c')$ after at most
>    $3(R + C)$ steps, where $R\times C$ is the size of the box, and
>    is not "in a state" at any moment in between;
> 2. if $M$ has halted in $c$, then fb2d started in $\varphi(c)$ leaves
>    the box and never executes a nonzero cell again.

The proof is four observations.

**(i) The grid never changes.** Every cell of $G_M$ is zero, a wall, or
one of the eight instructions of §2.3. Zero and wall are no-ops. Mirrors
change only the IP's direction; `>` `<` `]` `[` change only where a head
is. So whatever happens, no cell is ever written, and the pattern on the
grid at any later time is $G_M$.

**(ii) The heads read the counters correctly.** CL only ever moves east
or west, so it stays in counter 1's row, whose only nonzero cell is the
wall in column 0. Provided CL is never west of the wall, "the cell under
CL is nonzero" is the same as "counter 1 is zero". It never is west of
the wall: `<` appears only as the `[op2]` of a $-$ state, immediately
after a test that let the IP through only because the counter was
positive. The same goes for EX and counter 2.

**(iii) Each wire delivers the IP from its exit to its port.** A wire is
a sequence of straight runs joined by its own mirrors, and the mirror
turns in §2.4 are the ones in the table of §2.3. What has to be shown is
that each straight run passes over empty cells only. Each run is of one
of two kinds.

- *Along a row or column the wire owns* (its north row, south row, east
  column or west column). By construction the only nonzero cells there
  are that wire's own mirrors.
- *Along the row or column of the state it is leaving or entering.* A
  state's row holds, besides the state's three cells: in the east
  columns, a `/` for each wire leaving by the east exit, and there is at
  most one such wire (the shift, or the $P$); in the west columns, a `\`
  for each wire entering by the west port, and there is at most one (the
  only incoming wire, or the $P$ of a pair). A state's `[op]` column
  holds, below the state, a `\` for the $Z$ wire leaving it, at most one.
  A state's `[merge]` column holds, above the state, a `/` for the $Z$
  wire of an entering pair, at most one. So in each case the only
  nonzero cells on the run are the wire's own mirror at one end and the
  state itself at the other.

Since state $j$'s row and its three columns are used by no state and no
wire other than those listed, no wire ever passes over another state's
cells, so the IP is never on a foreign `[op]` on the way.

**(iv) Each state does what its quadruples say.** Start in
$\varphi(q, n_1, n_2)$: the IP is on $q$'s `[op]`, facing East. Go
through the table of §2.4.

- *No quadruple leaves $q$.* The cells are empty, no wire leaves by
  either exit, so nothing nonzero lies east of the IP in this row. It
  leaves the box and continues for ever. $M$ has halted too. (An IP that
  leaves the box southward crosses the two counter rows, in a column
  other than 0, where they are empty.)
- *A $+$ or a $0$.* The head moves east (or nothing happens), and the IP
  goes on to the east exit and into the wire. The counters now hold what
  $M$'s next configuration holds.
- *A $-$ on counter $i$.* If the counter is positive, the test does
  nothing, the next cell moves the head one cell west, and the IP goes on
  to the east exit. If the counter is zero, the test turns the IP South.
  No $Z$ wire leaves this state, so by (iii) nothing nonzero lies below:
  the IP leaves the box for good. $M$ has halted too, since $-$ does not
  apply to an empty counter.
- *Tests on counter $i$.* If the counter is zero the IP turns South, to
  the south exit, and into the $Z$ wire if there is one. If the counter
  is positive it goes straight on, to the east exit, and into the $P$
  wire if there is one. If the wire it needs does not exist, the IP
  leaves the box as above, and $M$ has halted because no quadruple
  applies.

In every case where $M$ steps, the IP is now in the wire of the
quadruple $M$ applied, with the counters already updated, and by (iii) it
arrives at the right port of the next state $q'$.

- *$q'$ is entered by at most one quadruple.* `[merge]` is empty and the
  wire used the west port, so the IP passes East onto `[op]`.
- *$q'$ is entered by a $Z$ / $P$ pair on counter $i$.* `[merge]` holds
  $t_i$. Tests do not change counters, so counter $i$ is still zero if
  the IP came by the $Z$ wire and still positive if it came by the $P$
  wire. The $Z$ wire uses the north port: the IP arrives facing South,
  the head is on the wall, $t_i$ acts as `\` and turns it East. The $P$
  wire uses the west port: the IP arrives facing East, the head is off
  the wall, $t_i$ does nothing. Either way the IP moves East onto `[op]`.

That is $\varphi$ of $M$'s next configuration. A wire has at most three
horizontal and three vertical runs, none longer than the box, which
gives the bound. $\blacksquare$

> **Corollary.** Unbounded fb2d is Turing-complete. (Theorems A and B.)

### 2.7 What this does and does not show

**It is a proof about a fragment.** Eight instructions suffice. The proof
says nothing about how one would sensibly program fb2d, and the Wikivore
is not built this way: it computes with cell values, not head positions.

**It uses no zeros up, in one sense, and needs infinitely many in
another.** A reversible machine leaves no garbage, so the simulation
never dirties a cell. But the counter rows have to be empty as far as
the heads will ever travel. If Theorem A is used to run an *irreversible*
computation, the record of what it forgot ends up in the counters, as
distance: forgetting is paid for in clean row. That is the same economy
the agent lives in, in its barest form.

**It needs a blank background.** On a grid of random cells the counter
rows are not empty and the wires are not clear. Every known reversible
universal system has this requirement; `tc_proof_sketch.md` §15 discusses
it, and it is the reason "valid everywhere" (every grid is a legal state)
is a weaker property than "computes everywhere".

**On a torus.** With $C$ columns the counter rows wrap, and the
simulation is exact as long as both counters stay below $C$. After
halting, the IP wraps round too and eventually re-enters the box; a
finite reversible system cannot do otherwise. The test harness stops at
the moment the IP leaves the box.

**It is slow.** Each machine step costs up to $3(R+C)$ fb2d steps, and
Theorem A's machines are exponentially slower than the Turing machines
they simulate. Universality is a statement about what can be computed,
not how fast.

**Running backward.** fb2d's `step_back` gives the unique predecessor of
any state, so stepping back from $\varphi(c')$ retraces the wire to
$\varphi(c)$: the simulation runs $M$ backward as faithfully as forward.

### 2.8 Checking it by machine

```bash
python3 programs/tc-counter-machine.py              # about 10 s
python3 programs/tc-counter-machine.py --show halve 9
```

The script contains the machine model with its two checks, a reference
interpreter, the compiler of §2.4, and tests that run compiled patterns
in the real simulator (`fb2d.py`) on a torus:

- four hand-written machines (move, double, halve with the remainder
  kept in the final state, times four) on inputs 0 to 12;
- 400 random reversible machines of 2 to 9 states, six starting
  configurations each: about 2,400 runs, 67,000 machine steps and 2.7
  million fb2d steps.

For every run it checks that the sequence of configurations the fb2d
pattern passes through equals the reference interpreter's, that fb2d
leaves the box exactly when the machine halts, that no grid cell changed,
and that stepping fb2d back the same number of steps restores the
starting state exactly.

To watch one, open `fb2d.html` and choose **Counter machine: double**
(counter 1 starts at 5) or **Counter machine: halve** (starts at 9)
from the Turing completeness group. They are the grids that
`python3 programs/tc-counter-machine.py --save` writes to `programs/`. The IP circulates through the mirrors while CL and EX
slide along the two rows at the bottom.

![The doubling machine in fb2d.html](img/tc-rcm-double.png)

*The doubling machine, 30 steps in. The IP (red) is climbing an east
column. CL (purple) is five cells from its wall: counter 1 is 5. EX
(gold) is on its wall: counter 2 is 0.*

## 3. fb1d

### 3.1 Why a different route

fb1d has no plane to draw wires on. Its only control structure is the
bracket pair, and brackets nest, so an fb1d program is a *structured*
program: loops inside loops, no arbitrary jumps. A counter machine's
diagram of states and arrows does not translate directly.

A language that is already structured does: Brainfuck. The interest of
the translation is what has to be added to make it reversible.

### 3.2 Brainfuck

A Brainfuck program acts on a tape of cells, each holding a number, with
one head. Leaving out input and output it has six instructions:

| Instruction | Meaning |
|---|---|
| `+` `-` | add / subtract one at the cell under the head |
| `>` `<` | move the head right / left |
| `[` $S$ `]` | while the cell under the head is not zero, do $S$ |

Here cells count modulo 2048, to match fb1d's 11-bit payloads, and the
tape is unbounded to the right.

> **Theorem C (Böhm 1964, cited).** Brainfuck with an unbounded tape is
> Turing-complete, even though each cell holds only finitely many values.

Böhm's language P′′ of 1964, often credited as the first structured
language shown to be universal, has a cyclic "next symbol" instruction over a finite alphabet,
a move, and a while-not-blank loop; it is Brainfuck without `-` and with
`+` and `<` fused. As with Theorem A, this is cited, not reproved.

The loop is where Brainfuck forgets. When `[S]` is finished the cell
under the head is zero, whether the body ran a thousand times or never.

### 3.3 fb1d's brackets

fb1d has two data heads, `a` and `b`, and four bracket pairs. Each pair
tests one head's cell, and tests it for the *same thing at both ends*,
which is what makes a jump undoable (see `fb1d8_notes.md`).

| Pair | At the opening bracket | At the closing bracket |
|---|---|---|
| `(` $X$ `)` | skip $X$ if the cell under `b` is not zero | go round again if the cell under `b` is not zero |
| `%` $X$ `&` | skip $X$ if the cell under `b` is zero | go round again if the cell under `b` is zero |
| `?` $X$ `!` | skip $X$ if the cell under `a` is zero | go round again if the cell under `a` is zero |

(The fourth pair, `[ ]`, is not needed.) The other instructions used are
`+ -` (add or subtract one under `a`), `< >` (move `a`), `P` (add one
under `b`) and `}` (move `b` right). Since fb1d v0.7 each instruction
pointer also carries a direction flag for `b`, which the instruction
`U` reverses; the flag starts at "right", the compiled programs never
contain `U`, and so `}` means "right" throughout.

### 3.4 The translation

Put the fb1d code in a block of the tape. The Brainfuck tape lies to its
*left*, running leftward: Brainfuck cell $k$ is the $(k+1)$-th cell left
of the code, and head `a` plays the Brainfuck head. To the right of the
code is the **history tape**, all zeros to begin with, with head `b` on
its first cell.

| Brainfuck | fb1d |
|---|---|
| `+` `-` | `+` `-` |
| `>` `<` | `<` `>` |
| `[` $S$ `]` | `?P!` `%` `}` `(` `}` $S'$ `?P!` `)` `P` `&` `}` |

where $S'$ is the translation of $S$. For example `[->+<]`, which adds
one cell into the next, becomes

```
?P!%}(}-<+>?P!)P&}
```

**History invariant.** The cell under `b` is zero, and so is every cell
to the right of it.

Three small facts, each read straight off the table in §3.3. Let $x$ be
the cell under `a`.

- **`?P!` copies the test.** If $x \neq 0$ nothing is skipped, `P` adds
  one under `b`, and `!` does not go round again. If $x = 0$, `?` skips
  to after `!`. Starting from a zero under `b`, the cell under `b`
  becomes 1 if $x\neq 0$ and stays 0 otherwise. Neither $x$ nor `a` is
  touched.
- **`%` $X$ `P&` is an if.** If the cell under `b` is zero, `%` skips
  everything up to and including `&`. If not, $X$ runs; provided $X$
  leaves `b` on a zero, `P` makes that cell 1 and so `&` does not go
  round again.
- **`(}` $Y$ `)` is a do-while.** Entered with a zero under `b`, it runs
  `}` $Y$ and then repeats for as long as $Y$ leaves a nonzero cell
  under `b`. The `}` at the top of each round steps `b` onto a fresh
  zero, so the invariant holds whenever $Y$ starts.

> **Theorem D.** Let $S$ be a Brainfuck program and $S'$ its translation.
> Start unbounded fb1d at the first cell of $S'$ with the data tape and
> `a` encoding a Brainfuck tape and head, and with the history invariant.
> If Brainfuck running $S$ halts, fb1d reaches the cell just after $S'$
> with the data tape and `a` encoding Brainfuck's result and the history
> invariant restored. If $S$ does not halt, fb1d never gets there.

*Proof,* by induction on how $S$ is built. Each of the three bracket
families is balanced within $S'$, so every bracket's partner lies inside
$S'$ whatever surrounds it. Single instructions are immediate, and a
sequence is one translation after another. For a loop `[S]`:

1. `?P!` puts 1 under `b` if $x \neq 0$ and leaves 0 otherwise.
2. If $x = 0$: `%` skips to after `&`. The final `}` moves `b` one cell
   right, onto a zero. The data is untouched, as in Brainfuck, where the
   loop does not run. The invariant holds.
3. If $x \neq 0$: the IP enters. `}` moves `b` onto a fresh zero, so `(`
   lets it in, and the do-while begins. Each round: `}` steps `b` onto a
   fresh zero; $S'$ runs, which by the induction hypothesis does to the
   data what $S$ does and restores the invariant; `?P!` records whether
   the cell now under `a` is nonzero; `)` goes round again if so. That
   is Brainfuck's loop exactly: one pass of $S$, then the test. If the
   Brainfuck loop never ends, neither does this.
4. When a round ends with zero under `a`, `)` lets the IP out with `b`
   on a zero. `P` makes it 1, `&` therefore lets the IP out, and the
   last `}` moves `b` onto a fresh zero. The invariant holds.
   $\blacksquare$

> **Corollary.** Unbounded fb1d is Turing-complete. (Theorems C and D.)

The guards of fb1d (a write to the executing cell is a no-op, and so on)
never come into play, because `a` stays on the data tape and `b` on the
history tape, and neither is in the code.

### 3.5 The history tape is the bill

After `[->+<]` has added 3 to a cell, the history tape reads

```
1 0 1 1 1
```

That is the record of the loop: entered (1), a separator, round again
(1), round again (1), and a third 1 where the final "stop" was recorded
as 0 and then overwritten to let the IP out. From it and the final data
the whole run can be retraced, which is why fb1d can step it backward.
Brainfuck threw that record away. fb1d cannot, so it uses at most two
fresh zeros per loop test, and a computation of $T$ tests needs up to
$2T$ of them.

This is Bennett's history tape and Landauer's principle in a dozen
symbols: on a reversible substrate, each forgotten decision costs a
clean cell. It is also why the two proofs on this page look so
different. The fb2d proof simulates a machine that was reversible to
begin with and pays nothing; the fb1d proof simulates one that is not
and pays as it goes. An fb1d program written reversibly from the start
(the counter and the `FOR` idiom in `fb1d8_notes.md`) leaves no history.

### 3.6 Checking it by machine

```bash
python3 programs/tc-brainfuck-fb1d.py               # a few seconds
python3 programs/tc-brainfuck-fb1d.py --show '[->+<]' 3,5
```

The script holds a reference Brainfuck interpreter, the translation of
§3.4, and tests that run the translated code in the real interpreter
(`fb1d.py`):

- eight named programs, among them multiplication, a triple-nested
  product, $2^{10}$ by repeated doubling, unbalanced scans (`[>]`,
  `[<]`), loops that never run, and one that relies on a cell wrapping
  from 0 to 2047;
- 1,500 random Brainfuck programs that halt, with loops nested up to
  three deep.

For every run it checks that the final data tape and head position equal
the reference interpreter's, that the history invariant holds at the end,
that no more than the stated number of history cells was used, and that
stepping back the same number of steps restores the starting tape and
heads exactly.

## 4. What is still open

- **The cited theorems.** Theorems A and C are taken from the literature.
  A fully self-contained account would include them.
- **A formal proof.** Neither Theorem B nor Theorem D has been written in
  a proof assistant. Both are small enough that this would be a
  reasonable exercise.
- **A garbage-free proof in one dimension.** The fb1d proof pays in
  zeros. Whether there is an equally short translation of *reversible*
  counter machines into fb1d, which would pay nothing, I do not know.
  The structured reversible program theorem of Yokoyama, Axelsen and
  Glück (2008) says that reversible flowcharts can be made structured
  using a program-counter variable, which suggests it can be done.
- **fb1d8.** The 8-bit teaching language has only the `[ ]` pair and one
  XOR in each direction, so §3 does not carry over as it stands.
  `fb1d8_notes.md` reports a translation of Brainfuck into its
  `+ - < > [ ]` subset; that one is not in the repository and is not
  re-verified here.
- **Without a blank background.** Both proofs assume all cells outside
  the program are zero. Whether any reversible system can compute
  universally on an arbitrary background is, as far as I know, open.
- **Noise.** These are proofs about the noise-free languages. What a
  self-repairing computer on this substrate can compute, and for how
  long, is the question the rest of the project is about.

## References

- C. H. Bennett (1973). Logical reversibility of computation. *IBM
  Journal of Research and Development* 17(6), 525–532.
- C. Böhm (1964). On a family of Turing machines and the related
  programming language. *ICC Bulletin* 3, 185–194.
- M. L. Minsky (1967). *Computation: Finite and Infinite Machines*.
  Prentice-Hall. (Two-counter machines: chapter 14.)
- K. Morita (1996). Universality of a reversible two-counter machine.
  *Theoretical Computer Science* 168(2), 303–320.
- K. Morita (2017). *Theory of Reversible Computing*. Springer. (Chapter
  9, reversible counter machines.)
- T. Yokoyama, H. B. Axelsen, R. Glück (2008). Reversible flowchart
  languages and the structured reversible program theorem. *ICALP 2008*,
  LNCS 5126.
