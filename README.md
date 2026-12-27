# Sliding 15-Puzzle Blitz: Fastest Solver

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![make.fun rank · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leopad12121/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![make.fun reward · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leopad12121/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Exact solver for the fewest moves of each 4x4 sliding puzzle in a
file. Iterative-deepening A* with a transposition table, guided by
disjoint (additive) pattern-database tables read four ways: two
divisions of the fifteen tiles into three groups of five, each
also read on the transposed board, taking the largest reading as
the lower bound. `table.txt` holds the six group tables (half the
excess of each group's pattern value over its Manhattan sum, for
every arrangement of the group's tiles), deflated and written as
base85 text; they are unpacked once per run.

Validated on the kit's seven public examples: every output
byte-identical to the reference, including the practice files
p1-p5 (10-13 boards each, answers up to the 60-move board in p5),
and two runs of p5 byte-identical to each other. The solved board
answers 0 and a one-move board answers 1. The search is fully
deterministic: children are expanded in ascending f order with
ties broken by cell, the input file is picked by sorted name, and
nothing reads a clock or a random source. Scoring a slide uses a
move table precomputed once from the delta tables, which made the
hardest public file about 8% faster than the previous version in
interleaved local runs.

Run: `python3 -P -s main.py` (reads the one `.in` file in
`/input`, or `$MAKEFUN_INPUT_DIR`, writes the matching `.out` to
`/output`, or `$MAKEFUN_OUTPUT_DIR`).
