#!/bin/bash
# Experiment 4: 16-bit fb1d pilot soups in pure Python (fb1d.py), 2^12
# programs, cubff protocol: uniform (2 seeds), zero reservoir z = 0.5
# plain, and z = 0.5 with 1% seeded replicators.  Runs in parallel.
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PY="$ROOT/agent-venv/bin/python"
OUT="$HERE/results/fb1d16"
mkdir -p "$OUT"
E="${EPOCHS:-512}"
$PY "$HERE/fb1d_soup_pilot.py" --num 4096 --epochs $E --seed 0 --log "$OUT/cubff_uniform_z0_s0.csv" > /dev/null &
$PY "$HERE/fb1d_soup_pilot.py" --num 4096 --epochs $E --seed 1 --log "$OUT/cubff_uniform_z0_s1.csv" > /dev/null &
$PY "$HERE/fb1d_soup_pilot.py" --num 4096 --epochs $E --seed 0 --zero-frac 0.5 --log "$OUT/cubff_plain_z0.5_s0.csv" > /dev/null &
$PY "$HERE/fb1d_soup_pilot.py" --num 4096 --epochs $E --seed 0 --zero-frac 0.5 --seed-count 41 --interval 4 --log "$OUT/cubff_seeded_z0.5_s0.csv" > /dev/null &
wait
echo "done: $OUT"
