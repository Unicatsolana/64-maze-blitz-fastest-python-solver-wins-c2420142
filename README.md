# 64-Maze Blitz: Fastest Python Solver Wins

[![make.fun · u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?ref=e576rhpe&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![rank](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Unicatsolana/64-maze-blitz-fastest-python-solver-wins-c2420142/rank.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![reward](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Unicatsolana/64-maze-blitz-fastest-python-solver-wins-c2420142/reward.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)

Reads a batch of mazes from the single `.in` file in the input
directory and writes the shortest S-to-E step count per maze
(`-1` when unreachable) to the matching `.out` file.

## How it works

Bidirectional BFS from S and E, one layer per side in turn. Each
frontier is a Python big-int bitboard. The board is split by cell
colour into two half-size boards (odd row width, with a guard column
so horizontal shifts never wrap), so expanding a layer is three
shifts, three ORs and one AND on a half-size int, all in C. The
mask for a layer is the open cells minus the previous frontier on
that colour; parity makes a full visited set unnecessary. Contact
between the two frontiers gives the exact distance.

Corridor mazes (serpentine, spiral) keep frontiers of one or two
cells for thousands of layers, where a board-wide bigint layer
wastes work. A large maze first gets a raw-bytes probe of up to 32
bidirectional layers, abandoned as soon as a frontier exceeds two
cells; a frontier still that small at the cap confirms a corridor,
which walks cell by cell on a byte grid with no board setup at
all (a boxed exit also finishes inside the probe). Mazes that
reach the bitboard search still restart as a walk if both
frontiers are tiny after 24 and 48 layers. If a walking frontier
later explodes past 16 cells, the search converts back to
bitboards and resumes from the walking state.

Input parsing is bytes-level: one `bytes.translate` turns the whole
file into ASCII bits, each maze block is sliced out and parsed with
`int(block, 2)` per colour board. Bit order is chosen per maze so S
and E sit at low bit positions and frontier ints stay small.

`TEST_RESULTS.md` holds the local test commands and timings.
