"""Fewest moves for each 4x4 sliding puzzle in the input file.

Exact iterative-deepening A* (IDA*) with a transposition table.
The lower bound on the moves still needed is read four ways from
disjoint (additive) pattern-database tables and the largest reading
is used.  Two divisions of the fifteen tiles into three groups of
five are used,

    {1,2,5,6,9}  {3,4,7,8,12}   {10,11,13,14,15}
    {1,2,3,4,7}  {5,6,9,10,13}  {8,11,12,14,15}

and each division is also read on the transposed board (the
transpose fixes the blank's home corner, so it is a symmetry of
the puzzle and the same tables apply).  For one group, table.txt
holds, for every arrangement of the group's tiles, half the excess
of the group's pattern value over the group's Manhattan sum.  The
pattern value is the fewest moves of the group's own tiles that
brings them home, minimised over the blank's cell (in the pattern
the blank wanders through other tiles' cells for free).  Every
real move slides exactly one tile, so it is charged to exactly
one group of a division, and a division's three pattern values
added together never overshoot the true number of moves left.
Each reading is therefore admissible, the largest of them is too,
and IDA* raising its bound to the smallest f = g + bound that
overshot the previous round proves the first solution found is
the fewest moves.  The transposition table only prunes a board
already reached in the same round with no more moves made, whose
subtree was already searched with at least as much room.

Children are expanded in ascending f order, ties broken by cell,
and the input file is picked by sorted name, so every run of the
same input follows exactly the same search and writes exactly the
same output; nothing reads a clock or a random source.  Scoring a
slide uses a move table precomputed once from the delta tables,
packing each reading's table, slot and index change together.

Reads the one .in file in /input (or $MAKEFUN_INPUT_DIR) and writes
one answer per board, in order, to the matching .out file in
/output (or $MAKEFUN_OUTPUT_DIR).
"""

import base64
import lzma
import os
import sys

# Neighbours of each cell, excluding the cell the blank came from:
# NEIGH_EXCL[blank][prev + 1].
NEIGH = []
for _cell in range(16):
    _row, _col = divmod(_cell, 4)
    _ns = []
    if _row > 0:
        _ns.append(_cell - 4)
    if _row < 3:
        _ns.append(_cell + 4)
    if _col > 0:
        _ns.append(_cell - 1)
    if _col < 3:
        _ns.append(_cell + 1)
    NEIGH.append(tuple(_ns))
NEIGH_EXCL = tuple(
    tuple(tuple(nb for nb in NEIGH[blank] if nb != prev)
          for prev in range(-1, 16))
    for blank in range(16))
NEIGH_FLAT = tuple(NEIGH_EXCL[blank][prev + 1]
                   for blank in range(16) for prev in range(-1, 16))
SHIFT = tuple(4 * cell for cell in range(16))
TRANSPOSE = tuple((cell % 4) * 4 + cell // 4 for cell in range(16))

DIVISIONS = (
    ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15)),
    ((1, 2, 3, 4, 7), (5, 6, 9, 10, 13), (8, 11, 12, 14, 15)),
)


def _transpose_tile(tile):
    row, col = divmod(tile - 1, 4)
    return col * 4 + row + 1


# TILE_SLOT[tile] = (group, shift) of the tile in each of the four
# readings: division 0, division 0 transposed, division 1,
# division 1 transposed.  In a transposed reading the packed cell
# value is TRANSPOSE[cell] and the slot is that of the transposed
# tile.
_slot = []
for _groups in DIVISIONS:
    _group_of = [0] * 16
    _shift_of = [0] * 16
    for _gi, _group in enumerate(_groups):
        for _i, _tile in enumerate(_group):
            _group_of[_tile] = _gi
            _shift_of[_tile] = 4 * _i
    _slot.append(tuple((_group_of[t], _shift_of[t]) for t in range(16)))
    _slot.append(tuple((_group_of[_transpose_tile(t)],
                        _shift_of[_transpose_tile(t)]) if t else (0, 0)
                       for t in range(16)))
TILE_SLOT = tuple(
    (_slot[0][t][0], _slot[0][t][1], _slot[1][t][0], _slot[1][t][1],
     _slot[2][t][0], _slot[2][t][1], _slot[3][t][0], _slot[3][t][1])
    for t in range(16))

# MD_DELTA[tile << 8 | blank << 4 | cell]: change in the Manhattan
# sum when tile slides from cell into blank.
_MD = [[0] * 16 for _ in range(16)]
for _tile in range(1, 16):
    _home_row, _home_col = divmod(_tile - 1, 4)
    for _cell in range(16):
        _row, _col = divmod(_cell, 4)
        _MD[_tile][_cell] = (abs(_row - _home_row)
                             + abs(_col - _home_col))
MD_DELTA = []
for _tile in range(16):
    for _blank in range(16):
        for _cell in range(16):
            MD_DELTA.append(_MD[_tile][_blank] - _MD[_tile][_cell])
MD_DELTA = tuple(MD_DELTA)

_tables = None


def load_tables():
    """The six delta tables and the precomputed move table.

    MOVE[(blank * 16 + cell) * 16 + tile] packs everything scoring
    the slide of tile from cell into blank needs, so the search's
    inner loop does no slot, shift or delta arithmetic of its own:
    the four readings' table objects, their slots in the flat
    idx/d lists, the amount each reading's packed index changes,
    the Manhattan-sum change, and the mask that updates the packed
    board code.  Entries for slides that cannot happen stay None.
    """
    global _tables
    if _tables is None:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, 'table.txt'), 'rb') as fh:
            raw = lzma.decompress(base64.b85decode(fh.read().strip()))
        size = 16 ** 5
        tables = [raw[i * size:(i + 1) * size] for i in range(6)]
        tabs_a = tuple(tables[:3])
        tabs_b = tuple(tables[3:])
        tabs = (tabs_a, tabs_a, tabs_b, tabs_b)
        move = [None] * (16 * 16 * 16)
        for blank in range(16):
            for cell in NEIGH[blank]:
                diff = blank - cell
                tdiff = TRANSPOSE[blank] - TRANSPOSE[cell]
                for tile in range(1, 16):
                    slot = TILE_SLOT[tile]
                    move[(blank * 16 + cell) * 16 + tile] = (
                        tabs[0][slot[0]], slot[0], diff << slot[1],
                        tabs[1][slot[2]], 3 + slot[2], tdiff << slot[3],
                        tabs[2][slot[4]], 6 + slot[4], diff << slot[5],
                        tabs[3][slot[6]], 9 + slot[6], tdiff << slot[7],
                        MD_DELTA[(tile << 8) | (blank << 4) | cell],
                        (tile << SHIFT[blank]) ^ (tile << SHIFT[cell]))
        _tables = (tabs_a, tabs_b, tuple(move))
    return _tables


def solve(board, tabs_a, tabs_b, move):
    """Fewest moves that solve one board (list of 16 ints)."""
    blank = board.index(0)
    pos = [0] * 16
    code = 0
    for cell, tile in enumerate(board):
        pos[tile] = cell
        code |= tile << (4 * cell)
    # Flat per-reading state: reading r's three groups sit at slots
    # 3 * r .. 3 * r + 2 of idx (packed tile cells) and d (the delta
    # table's reading for that packed index).
    idx = [0] * 12
    md = 0
    for tile in range(1, 16):
        md += _MD[tile][pos[tile]]
        slot = TILE_SLOT[tile]
        idx[slot[0]] |= pos[tile] << slot[1]
        idx[3 + slot[2]] |= TRANSPOSE[pos[tile]] << slot[3]
        idx[6 + slot[4]] |= pos[tile] << slot[5]
        idx[9 + slot[6]] |= TRANSPOSE[pos[tile]] << slot[7]
    tabs = (tabs_a, tabs_a, tabs_b, tabs_b)
    d = [tabs[r][g][idx[3 * r + g]] for r in range(4) for g in range(3)]
    dsum = [d[3 * r] + d[3 * r + 1] + d[3 * r + 2] for r in range(4)]
    h0 = md + 2 * max(dsum)
    if h0 == 0:
        return 0
    tt = {}

    # dfs takes itself as its first argument so the recursive call
    # loads it as a fast local instead of a closure cell.
    def dfs(dfs, blank, prev, g, bound, md, ds0, ds1, ds2, ds3, code,
            NEIGH_FLAT=NEIGH_FLAT, SHIFT=SHIFT, MOVE=move,
            idx=idx, d=d, tt=tt, tt_get=tt.get):
        seen_g = tt_get(code)
        if seen_g is not None and seen_g <= g:
            return 999
        tt[code] = g
        best = 999
        ng = g + 1
        # Score every child first, then expand them in ascending f
        # order (ties by cell, so the order is fully deterministic).
        # The most promising child is searched first, which finds the
        # solution sooner in the final round and reaches transposed
        # boards at their smallest g sooner in every round.
        children = []
        append = children.append
        move_base = blank << 8
        for nb in NEIGH_FLAT[blank * 17 + prev + 1]:
            tile = (code >> SHIFT[nb]) & 15
            (tab0, off0, add0, tab1, off1, add1,
             tab2, off2, add2, tab3, off3, add3,
             md_delta, mask) = MOVE[move_base | (nb << 4) | tile]
            nmd = md + md_delta
            base = ng + nmd
            nidx0 = idx[off0] + add0
            nd0 = tab0[nidx0]
            nds0 = ds0 + nd0 - d[off0]
            max_ds = nds0
            nidx1 = idx[off1] + add1
            nd1 = tab1[nidx1]
            nds1 = ds1 + nd1 - d[off1]
            if nds1 > max_ds:
                max_ds = nds1
            nidx2 = idx[off2] + add2
            nd2 = tab2[nidx2]
            nds2 = ds2 + nd2 - d[off2]
            if nds2 > max_ds:
                max_ds = nds2
            nidx3 = idx[off3] + add3
            nd3 = tab3[nidx3]
            nds3 = ds3 + nd3 - d[off3]
            if nds3 > max_ds:
                max_ds = nds3
            f = base + max_ds + max_ds
            if f > bound:
                if f < best:
                    best = f
                continue
            if f == ng:
                # The child's bound is 0, so it is the solved board
                # and this round's bound already allows it.
                return -1
            append((f, nb, mask, off0, off1, off2, off3,
                    nidx0, nd0, nidx1, nd1, nidx2, nd2,
                    nidx3, nd3, nmd, nds0, nds1, nds2, nds3))
        if len(children) == 2:
            if children[0] > children[1]:
                children[0], children[1] = children[1], children[0]
        elif len(children) == 3:
            children.sort()
        for (f, nb, mask, off0, off1, off2, off3,
             nidx0, nd0, nidx1, nd1, nidx2, nd2,
             nidx3, nd3, nmd, nds0, nds1, nds2, nds3) in children:
            old0, od0 = idx[off0], d[off0]
            old1, od1 = idx[off1], d[off1]
            old2, od2 = idx[off2], d[off2]
            old3, od3 = idx[off3], d[off3]
            idx[off0], d[off0] = nidx0, nd0
            idx[off1], d[off1] = nidx1, nd1
            idx[off2], d[off2] = nidx2, nd2
            idx[off3], d[off3] = nidx3, nd3
            r = dfs(dfs, nb, blank, ng, bound, nmd, nds0, nds1, nds2,
                    nds3, code ^ mask)
            idx[off0], d[off0] = old0, od0
            idx[off1], d[off1] = old1, od1
            idx[off2], d[off2] = old2, od2
            idx[off3], d[off3] = old3, od3
            if r < 0:
                return r
            if r < best:
                best = r
        return best

    bound = h0
    while True:
        tt.clear()
        r = dfs(dfs, blank, -1, 0, bound, md,
                dsum[0], dsum[1], dsum[2], dsum[3], code)
        if r < 0:
            return bound
        bound = r


def main():
    sys.setrecursionlimit(10000)
    in_dir = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    name = sorted(n for n in os.listdir(in_dir) if n.endswith('.in'))[0]
    with open(os.path.join(in_dir, name), 'rb') as fh:
        nums = [int(x) for x in fh.read().split()]
    solved = list(range(1, 16)) + [0]
    boards = [nums[start:start + 16] for start in range(0, len(nums), 16)]
    if all(board == solved for board in boards):
        answers = ['0'] * len(boards)
    else:
        tabs_a, tabs_b, move = load_tables()
        answers = [str(solve(board, tabs_a, tabs_b, move))
                   for board in boards]
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + '.out'), 'w') as fh:
        fh.write('\n'.join(answers) + '\n')


if __name__ == '__main__':
    main()
