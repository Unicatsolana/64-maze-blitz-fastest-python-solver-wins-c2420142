# Test results

Local machine, Python 3.13.18 (the grader runs Python 3.13).
Times are `solve()` on the input bytes in-process, median of 15
runs, unless stated otherwise. The flat baseline is a
unidirectional layer BFS over a flat padded grid, written in the
local bench script; it is not part of the entry.

## Public examples

For each of `ex1-brief`, `ex2-edges`, `p1-practice`: copy the kit's
`examples/input/<id>.in` into a temp input dir, run
`MAKEFUN_INPUT_DIR=<in> MAKEFUN_OUTPUT_DIR=<out> python3.13 -P -s main.py`,
compare `<out>/<id>.out` with `examples/reference/<id>.out` using
`cmp`. All three byte-exact, re-verified after the fix round
(probe + deterministic input pick). Running each twice gives
byte-identical output (determinism check, same `cmp`).

## Fuzz against a naive BFS

Naive reference: plain (row, col) BFS with a dict of distances.
Re-run in full after the fix round:

- 4,000 mazes, seed 20261214, sizes 2x2 to 24x24: random walls
  (p 0.1/0.3/0.45), open, serpentine, perfect/braided, unreachable
  pocket, rooms. All answers match.
- 241 mazes, seed 4242, sizes 50x50 to 120x120: random walls,
  serpentine, perfect/braided, rooms, open, pocket, plus one
  corridor-into-open-room maze that forces the walking search to
  switch back to bitboards. All answers match.

## Timing vs flat BFS baseline

Synthetic batches are about 250,000 cells each, matching the hidden
test cell cap. Practice is the kit's public practice test
(40 mazes, 215,446 input bytes).

| batch | entry ms | flat BFS ms | ratio |
| --- | ---: | ---: | ---: |
| practice | 5.07 | 66.22 | 13.1x |
| open 120x120 x17 | 3.71 | 116.12 | 31.3x |
| serpentine 117x117 x18 | 35.03 | 44.00 | 1.3x |
| perfect 119x119 x17 | 25.03 | 41.30 | 1.7x |
| braided 119x119 x17 | 3.23 | 47.44 | 14.7x |
| dense random 100x100 x25 | 2.23 | 11.53 | 5.2x |
| random 60x60 x64 | 3.26 | 62.66 | 19.2x |
| rooms 119x119 x17 | 1.97 | 1.30 | 0.7x |
| pocket 120x120 x17 | 0.17 | 159.38 | 928x |
| single braided 119x119 | 0.17 | 3.05 | 18.2x |

Serpentine and perfect batches are the slow cases for both methods:
answers run into the thousands, so any exact search touches most of
the corridor cells. Rooms in this synthetic batch have short answers
and the flat search stops early; the entry still finishes the batch
in about 2 ms. Pocket collapses because the boxed exit finishes
inside the raw-bytes probe, before any board setup.

`CODEX_LOG.md` records the review findings behind the probe and
the interleaved A/B numbers it was adopted on.

## Sizes

- `main.py`: 15,618 bytes
- repo total (main.py, README.md, LICENSE, .makefun/owner.json,
  TEST_RESULTS.md, CODEX_LOG.md): 25,220 bytes, under the 1 MiB cap
