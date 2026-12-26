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
    """The six delta tables: three groups for each division."""
    global _tables
    if _tables is None:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, 'table.txt'), 'rb') as fh:
            raw = lzma.decompress(base64.b85decode(fh.read().strip()))
        size = 16 ** 5
        tables = [raw[i * size:(i + 1) * size] for i in range(6)]
        _tables = (tuple(tables[:3]), tuple(tables[3:]))
    return _tables


def solve(board, tabs_a, tabs_b):
    """Fewest moves that solve one board (list of 16 ints)."""
    board = list(board)
    blank = board.index(0)
    pos = [0] * 16
    code = 0
    for cell, tile in enumerate(board):
        pos[tile] = cell
        code |= tile << (4 * cell)
    idx = [[0, 0, 0] for _ in range(4)]
    md = 0
    for tile in range(1, 16):
        md += _MD[tile][pos[tile]]
        slot = TILE_SLOT[tile]
        idx[0][slot[0]] |= pos[tile] << slot[1]
        idx[1][slot[2]] |= TRANSPOSE[pos[tile]] << slot[3]
        idx[2][slot[4]] |= pos[tile] << slot[5]
        idx[3][slot[6]] |= TRANSPOSE[pos[tile]] << slot[7]
    tabs = (tabs_a, tabs_a, tabs_b, tabs_b)
    d = [[tabs[r][g][idx[r][g]] for g in range(3)] for r in range(4)]
    dsum = [d[r][0] + d[r][1] + d[r][2] for r in range(4)]
    h0 = md + 2 * max(dsum)
    if h0 == 0:
        return 0
    idx0, idx1, idx2, idx3 = idx
    d0, d1, d2, d3 = d
    tt = {}

    def dfs(blank, prev, g, h, bound, md, ds0, ds1, ds2, ds3, code,
            NEIGH_EXCL=NEIGH_EXCL, MD_DELTA=MD_DELTA, SHIFT=SHIFT,
            TRANSPOSE=TRANSPOSE, TILE_SLOT=TILE_SLOT, board=board,
            idx0=idx0, idx1=idx1, idx2=idx2, idx3=idx3,
            d0=d0, d1=d1, d2=d2, d3=d3,
            ta=tabs_a, tb=tabs_b, tt=tt):
        if tt.get(code, 999) <= g:
            return 999
        tt[code] = g
        if h == 0:
            return -1
        best = 999
        ng = g + 1
        for nb in NEIGH_EXCL[blank][prev + 1]:
            tile = board[nb]
            gi0, sh0, gi1, sh1, gi2, sh2, gi3, sh3 = TILE_SLOT[tile]
            diff = blank - nb
            tdiff = TRANSPOSE[blank] - TRANSPOSE[nb]
            nidx0 = idx0[gi0] + (diff << sh0)
            nd0 = ta[gi0][nidx0]
            nidx1 = idx1[gi1] + (tdiff << sh1)
            nd1 = ta[gi1][nidx1]
            nidx2 = idx2[gi2] + (diff << sh2)
            nd2 = tb[gi2][nidx2]
            nidx3 = idx3[gi3] + (tdiff << sh3)
            nd3 = tb[gi3][nidx3]
            nmd = md + MD_DELTA[(tile << 8) | (blank << 4) | nb]
            nds0 = ds0 + nd0 - d0[gi0]
            nds1 = ds1 + nd1 - d1[gi1]
            nds2 = ds2 + nd2 - d2[gi2]
            nds3 = ds3 + nd3 - d3[gi3]
            max_ds = nds0
            if nds1 > max_ds:
                max_ds = nds1
            if nds2 > max_ds:
                max_ds = nds2
            if nds3 > max_ds:
                max_ds = nds3
            nh = nmd + 2 * max_ds
            f = ng + nh
            if f > bound:
                if f < best:
                    best = f
                continue
            old0, od0 = idx0[gi0], d0[gi0]
            old1, od1 = idx1[gi1], d1[gi1]
            old2, od2 = idx2[gi2], d2[gi2]
            old3, od3 = idx3[gi3], d3[gi3]
            idx0[gi0], d0[gi0] = nidx0, nd0
            idx1[gi1], d1[gi1] = nidx1, nd1
            idx2[gi2], d2[gi2] = nidx2, nd2
            idx3[gi3], d3[gi3] = nidx3, nd3
            board[blank] = tile
            board[nb] = 0
            r = dfs(nb, blank, ng, nh, bound, nmd, nds0, nds1, nds2, nds3,
                    code ^ (tile << SHIFT[blank]) ^ (tile << SHIFT[nb]))
            board[nb] = tile
            board[blank] = 0
            idx0[gi0], d0[gi0] = old0, od0
            idx1[gi1], d1[gi1] = old1, od1
            idx2[gi2], d2[gi2] = old2, od2
            idx3[gi3], d3[gi3] = old3, od3
            if r < 0:
                return r
            if r < best:
                best = r
        return best

    bound = h0
    while True:
        tt.clear()
        r = dfs(blank, -1, 0, h0, bound, md,
                dsum[0], dsum[1], dsum[2], dsum[3], code)
        if r < 0:
            return bound
        bound = r


def main():
    sys.setrecursionlimit(10000)
    in_dir = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    name = [n for n in os.listdir(in_dir) if n.endswith('.in')][0]
    with open(os.path.join(in_dir, name), 'rb') as fh:
        nums = [int(x) for x in fh.read().split()]
    solved = list(range(1, 16)) + [0]
    boards = [nums[start:start + 16] for start in range(0, len(nums), 16)]
    if all(board == solved for board in boards):
        answers = ['0'] * len(boards)
    else:
        tabs_a, tabs_b = load_tables()
        answers = [str(solve(board, tabs_a, tabs_b)) for board in boards]
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + '.out'), 'w') as fh:
        fh.write('\n'.join(answers) + '\n')


if __name__ == '__main__':
    main()
