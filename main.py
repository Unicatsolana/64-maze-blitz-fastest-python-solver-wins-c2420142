import os

# Translate maze bytes to ASCII bits: open cells -> '1', walls and the
# row-ending LF -> '0'. The LF becomes a guard bit at the end of each
# row, so a horizontal shift out of the last column lands on a guard
# bit (masked out by the open mask) instead of wrapping to the next row.
# Header digits and spaces pass through unchanged; headers are parsed
# from the original bytes, maze blocks are sliced from the translation.
_TABLE = bytes.maketrans(b".#SE\n", b"10110")
# Walking grid bytes: open -> 0, wall/LF -> 1 (marks 2..5 added later).
_WALK_TABLE = bytes.maketrans(b".#SE\n", b"\x00\x01\x00\x00\x01")

# Corridor mazes (serpentine/spiral) have frontiers of one or two
# cells and thousands of layers: expanding cell by cell beats a
# board-wide bigint layer. Wider frontiers favour the bitboard.
# After SWITCH_DIST layers, a maze whose frontiers are still tiny
# restarts as a walking search; a walking search whose frontier
# explodes switches back to the bitboard.
WALK_MIN_CELLS = 3000
SWITCH_DIST_EARLY = 24
SWITCH_DIST = 48
SWITCH_MAX_FRONTIER = 2
WALK_MAX_FRONTIER = 16
# Before building bitboards for a large maze, a raw-bytes probe runs
# up to PROBE_DIST bidirectional layers, abandoning as soon as a
# frontier exceeds SWITCH_MAX_FRONTIER. A frontier still that small
# at the cap confirms a corridor, which walks to the end board-free;
# anything wider falls through to the bitboard search, having wasted
# at most PROBE_DIST layers of two-cell frontiers.
PROBE_DIST = 32
PROBE_MIN_CELLS = 10000


def walk(data, start, end, width, s_off, e_off):
    """Bidirectional cell BFS. Returns (answer, None) when finished, or
    (None, state) when the frontier grew too wide for walking; state is
    (frontier_a, prev_a, frontier_b, prev_b, dist) with grid positions
    (block offset + width) for bitboard conversion."""
    block = data[start:end].translate(_WALK_TABLE)
    grid = bytearray(b"\x01" * width + block + b"\x01" * width)
    frontier_a = [s_off + width]
    frontier_b = [e_off + width]
    prev_a = []
    prev_b = []
    grid[s_off + width] = 2  # A, level 0 (even)
    grid[e_off + width] = 4  # B, level 0 (even)
    dist_a = 0
    dist_b = 0
    dist = 0
    w = width
    while True:
        # Expand A one level. Marks: A even/odd level = 2/3, B = 4/5.
        # A neighbour marked B is at B-distance dist_b (frontier mark)
        # or dist_b-1 (previous mark); older B cells cannot be first
        # contact. That distinguishes answer dist from dist-1.
        dist += 1
        mark = 3 - (dist_a & 1)  # level dist_a+1: odd -> 3, even -> 2
        other_frontier_mark = 4 + (dist_b & 1)
        nxt = []
        append = nxt.append
        for cell in frontier_a:
            nb = cell - 1
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif m >= 4:
                return (dist if m == other_frontier_mark else dist - 1), None
            nb = cell + 1
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif m >= 4:
                return (dist if m == other_frontier_mark else dist - 1), None
            nb = cell - w
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif m >= 4:
                return (dist if m == other_frontier_mark else dist - 1), None
            nb = cell + w
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif m >= 4:
                return (dist if m == other_frontier_mark else dist - 1), None
        if not nxt:
            return -1, None
        prev_a = frontier_a
        frontier_a = nxt
        dist_a += 1

        # Expand B one level, symmetric to A.
        dist += 1
        mark = 5 - (dist_b & 1)  # level dist_b+1: odd -> 5, even -> 4
        other_frontier_mark = 2 + (dist_a & 1)
        nxt = []
        append = nxt.append
        for cell in frontier_b:
            nb = cell - 1
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif 1 < m < 4:
                return (dist if m == other_frontier_mark else dist - 1), None
            nb = cell + 1
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif 1 < m < 4:
                return (dist if m == other_frontier_mark else dist - 1), None
            nb = cell - w
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif 1 < m < 4:
                return (dist if m == other_frontier_mark else dist - 1), None
            nb = cell + w
            m = grid[nb]
            if not m:
                grid[nb] = mark
                append(nb)
            elif 1 < m < 4:
                return (dist if m == other_frontier_mark else dist - 1), None
        if not nxt:
            return -1, None
        prev_b = frontier_b
        frontier_b = nxt
        dist_b += 1
        if len(frontier_a) > WALK_MAX_FRONTIER or \
                len(frontier_b) > WALK_MAX_FRONTIER:
            return None, (frontier_a, prev_a, frontier_b, prev_b, dist)


def _board_bits(positions, width, padded_width, padded_len, board_len,
                reversed_bits):
    """Bitboard int on one colour board for walking grid positions
    (block offset + width, original layout). All positions share a
    colour, hence a board. Returns (bits, board)."""
    chars = bytearray(b"0" * board_len)
    board = 0
    for pos in positions:
        row, col = divmod(pos - width, width)
        off = row * padded_width + col
        idx = padded_len - 1 - off if reversed_bits else off
        board = idx & 1
        chars[idx // 2] = 49  # '1'; first char is the top bit
    return int(chars, 2), board


def _resume(state, width, padded_width, raw_padded_len, board_len,
            reversed_bits, opens):
    """Convert an exploded walking state to bitboard frontiers."""
    pos_a, prev_a, pos_b, prev_b, dist = state
    frontier_a, board_a = _board_bits(
        pos_a, width, padded_width, raw_padded_len, board_len,
        reversed_bits)
    frontier_b, board_b = _board_bits(
        pos_b, width, padded_width, raw_padded_len, board_len,
        reversed_bits)
    prev_bits_a, _ = _board_bits(
        prev_a, width, padded_width, raw_padded_len, board_len,
        reversed_bits)
    prev_bits_b, _ = _board_bits(
        prev_b, width, padded_width, raw_padded_len, board_len,
        reversed_bits)
    avail_a = [0, 0]
    avail_b = [0, 0]
    avail_a[board_a] = opens[board_a] ^ frontier_a
    avail_a[board_a ^ 1] = opens[board_a ^ 1] ^ prev_bits_a
    avail_b[board_b] = opens[board_b] ^ frontier_b
    avail_b[board_b ^ 1] = opens[board_b ^ 1] ^ prev_bits_b
    return frontier_a, board_a, frontier_b, board_b, avail_a, avail_b, dist


def _probe(data, start, end, width, s_off, e_off):
    """Raw-bytes bidirectional probe. Returns an answer int when the
    search finishes inside the probe, True for a confirmed corridor,
    or None to fall through to the bitboard search."""
    block_len = end - start
    seen_a = {s_off: 0}
    seen_b = {e_off: 0}
    frontier_a = [s_off]
    frontier_b = [e_off]
    dist_a = 0
    dist_b = 0
    while dist_a + dist_b < PROBE_DIST:
        dist_a += 1
        nxt = []
        for cell in frontier_a:
            for nb in (cell - 1, cell + 1, cell - width, cell + width):
                if 0 <= nb < block_len and nb not in seen_a:
                    byte = data[start + nb]
                    if byte != 35 and byte != 10:  # not '#' or LF
                        if nb in seen_b:
                            return dist_a + seen_b[nb]
                        seen_a[nb] = dist_a
                        nxt.append(nb)
        if not nxt:
            return -1
        if len(nxt) > SWITCH_MAX_FRONTIER:
            return None
        frontier_a = nxt
        dist_b += 1
        nxt = []
        for cell in frontier_b:
            for nb in (cell - 1, cell + 1, cell - width, cell + width):
                if 0 <= nb < block_len and nb not in seen_b:
                    byte = data[start + nb]
                    if byte != 35 and byte != 10:
                        if nb in seen_a:
                            return dist_b + seen_a[nb]
                        seen_b[nb] = dist_b
                        nxt.append(nb)
        if not nxt:
            return -1
        if len(nxt) > SWITCH_MAX_FRONTIER:
            return None
        frontier_b = nxt
    return True


def solve(data):
    bits_data = data.translate(_TABLE)
    pos = data.find(b"\n")
    total = int(data[:pos])
    pos += 1
    answers = []
    append = answers.append
    for _ in range(total):
        sp = data.find(b" ", pos)
        rows = int(data[pos:sp])
        nl = data.find(b"\n", sp)
        cols = int(data[sp + 1:nl])
        start = nl + 1
        width = cols + 1  # cells plus guard bit
        block_len = rows * width
        end = start + block_len
        s_off = data.find(b"S", start, end) - start
        e_off = data.find(b"E", start, end) - start
        pos = end

        pending_state = None
        if block_len >= PROBE_MIN_CELLS:
            probe = _probe(data, start, end, width, s_off, e_off)
            if probe is True:
                # Corridor confirmed; walk it out. The board is
                # built only if the frontier later explodes.
                walk_answer, pending_state = walk(
                    data, start, end, width, s_off, e_off)
                if pending_state is None:
                    append(walk_answer)
                    continue
            elif probe is not None:
                append(probe)
                continue

        # Bipartite bitboards: with an odd row width, cell colour is
        # the parity of its index in the block, so the even-index and
        # odd-index cells form two half-size boards. Pad the width by
        # one guard column when it is even.
        if width & 1:
            padded_width = width
            block = bits_data[start:end]
            s_pad = s_off
            e_pad = e_off
        else:
            padded_width = width + 1
            block = b"\n\n".join(data[start:end].split(b"\n")).translate(_TABLE)
            sr, sc = divmod(s_off, width)
            er, ec = divmod(e_off, width)
            s_pad = sr * padded_width + sc
            e_pad = er * padded_width + ec
        padded_len = rows * padded_width
        # Bit order: pick the orientation that puts S and E at lower
        # bit positions, so frontier ints stay smaller while expanding.
        reversed_bits = s_pad + e_pad < padded_len
        if reversed_bits:
            block = block[::-1]
            s_idx = padded_len - 1 - s_pad
            e_idx = padded_len - 1 - e_pad
        else:
            s_idx = s_pad
            e_idx = e_pad
        raw_padded_len = padded_len
        if padded_len & 1:
            block += b"0"  # equal board lengths; extra cell is a wall
            padded_len += 1
        opens = (int(block[::2], 2), int(block[1::2], 2))
        board_len = padded_len // 2

        frontier_a = 1 << (board_len - 1 - s_idx // 2)
        board_a = s_idx & 1
        frontier_b = 1 << (board_len - 1 - e_idx // 2)
        board_b = e_idx & 1
        avail_a = [opens[0], opens[1]]
        avail_b = [opens[0], opens[1]]
        dist = 0
        switched = False
        if pending_state is not None:
            frontier_a, board_a, frontier_b, board_b, avail_a, \
                avail_b, dist = _resume(
                    pending_state, width, padded_width, raw_padded_len,
                    board_len, reversed_bits, opens)
            switched = True
        small_early = False

        # Bidirectional BFS, one layer per side in turn. Expanding a
        # frontier from one colour board to the other is three shifts
        # and masks on a half-size big int (the fourth neighbour is
        # the identity term). avail_* is the open mask of a board
        # minus the side's previous frontier on that board: cells at
        # distance d+1 can only have been visited before at distance
        # d-1 (adjacent cells differ in distance by at most one and
        # parity flips each step), so masking out the previous
        # frontier is enough, with no full visited mask.
        # Meet detection only needs the other frontier, and only when
        # both frontiers sit on the same board: expanding in turn, the
        # first layer count a+b that reaches the true distance L lands
        # the new frontier on the other frontier; earlier contact
        # would give a path shorter than L. So contact means a+b.
        u = (padded_width + 1) // 2
        v = (padded_width - 1) // 2
        answer = -1
        while True:
            dist += 1
            f = frontier_a
            if board_a == 0:
                new = (f | (f << 1) | (f << u) | (f >> v)) & avail_a[1]
            else:
                new = (f | (f >> 1) | (f << v) | (f >> u)) & avail_a[0]
            if board_a != board_b and new & frontier_b:
                answer = dist
                break
            if not new:
                break
            avail_a[board_a] = opens[board_a] ^ f
            frontier_a = new
            board_a ^= 1

            dist += 1
            f = frontier_b
            if board_b == 0:
                new = (f | (f << 1) | (f << u) | (f >> v)) & avail_b[1]
            else:
                new = (f | (f >> 1) | (f << v) | (f >> u)) & avail_b[0]
            if board_b != board_a and new & frontier_a:
                answer = dist
                break
            if not new:
                break
            avail_b[board_b] = opens[board_b] ^ f
            frontier_b = new
            board_b ^= 1

            if dist == SWITCH_DIST_EARLY \
                    and block_len >= WALK_MIN_CELLS:
                small_early = frontier_a.bit_count() <= SWITCH_MAX_FRONTIER \
                    and frontier_b.bit_count() <= SWITCH_MAX_FRONTIER
            if dist == SWITCH_DIST and not switched and small_early \
                    and frontier_a.bit_count() <= SWITCH_MAX_FRONTIER \
                    and frontier_b.bit_count() <= SWITCH_MAX_FRONTIER:
                switched = True
                walk_answer, state = walk(data, start, end, width,
                                          s_off, e_off)
                if state is None:
                    answer = walk_answer
                    break
                # Walking frontier exploded; convert and resume here.
                frontier_a, board_a, frontier_b, board_b, avail_a, \
                    avail_b, dist = _resume(
                        state, width, padded_width, raw_padded_len,
                        board_len, reversed_bits, opens)
        append(answer)
    return answers


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    # The contract puts a single .in file in /input; min() keeps the
    # pick deterministic if that ever changes.
    name = min((entry for entry in os.listdir(in_dir)
                if entry.endswith(".in")), default=None)
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()
    answers = solve(data)
    out = "\n".join(map(str, answers)) + "\n"
    with open(os.path.join(out_dir, name[:-3] + ".out"), "w") as fh:
        fh.write(out)


main()
