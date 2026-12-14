# Codex review log

Reviewer: Codex (read-only, static; its execution tool was
unavailable). Verdict: no confirmed shortest-path bug; meet
distance, row wrap, unreachable, switch/switch-back all checked
clean. It called the entry a genuine top-technique attempt
(bipartite bitboard bidirectional BFS + corridor hybrid).
Decisions per finding, measured on Python 3.13.18 with the local
bench batches (~250k cells each, median of interleaved rounds):

- F1 CRLF / missing final LF parsing — REJECTED. The input
  contract guarantees LF endings: "Every line ends with LF, the
  last one included, and there are no blank lines and no other
  spaces." Normalizing would add cost on every run for input
  forms that cannot occur.
- F2 first `.in` from `os.listdir` — ACCEPTED (cheap determinism).
  The contract puts a single file in `/input`, so behavior is
  unchanged there; the pick is now `min(...)` over `.in` entries
  instead of listdir order.
- F3 corridor pays board setup + 48 bitboard layers before the
  walk restart — ACCEPTED as an early probe, after measurement.
  Lowering the switch thresholds alone (24/48 → 6/12) gained only
  ~3% on serpentine and switch ≤ 8 regressed practice +20–36%
  (false corridors paying conversion). A first probe that built
  the walking grid up front regressed nearly every batch (grid
  build + restart). The shipped probe runs on raw bytes for
  mazes ≥ 10,000 cells, abandons as soon as a frontier exceeds
  2 cells, and confirms a corridor at 32 layers, which then
  walks board-free (board built only if the frontier later
  explodes, resuming from the walking state). Interleaved A/B,
  probe off vs on: practice −6.1%, serpentine −3.6%,
  pocket −85.6% (boxed exit finishes inside the probe),
  worst regression braided +2.9%, all other batches within
  ±2.4%. Fuzz re-run after adoption: 4,000 small + 241 large,
  all match the naive reference.
- F4 corridor compression for perfect mazes — REJECTED for this
  round. Measured headroom is real on paper (90.0% of open cells
  in the perfect batch have degree 2), but building the
  compressed graph scans every open cell in Python, and walking
  alone already loses to the bitboard on that batch (26.6 ms vs
  24.6 ms). A weighted junction search is a new solver with its
  own termination proof; not a safe fix-round change.
- F5 bounded preliminary cell BFS for short-path rooms —
  REJECTED as a separate mechanism. Walking alone beats the
  entry on rooms (1.48 ms vs 2.00 ms) but 3 of 17 mazes explode
  past the walking frontier and would pay conversion back to
  bitboards; the grid-building preliminary version measured
  3.23 ms on rooms and regressed other batches. The F3 probe
  covers the boxed-exit/short-corridor part of this idea;
  rooms itself moved +2.4% in the A/B, inside the noise band
  the adoption gate allowed (no batch worse than +5%).
