#!/bin/bash
# Experiments 2 and 3: fb1d8 soups at 2^16 programs with the engine
# (programs/soup/fb1d8_soup), both protocols.
#   uniform:  z = 0, 16384 epochs                       (expect: no transition)
#   plain:    zero reservoir z in {0.1 0.25 0.5 0.75}, 16384 epochs, no seed
#   seeded:   the same reservoirs plus 1% hand-built replicators
#             (0[}}>][.<{]<< padded with A), 1024 epochs   (positive control)
#   tail:     z = 0.5 as a zero tail in every program, plain and seeded
# Logs: results/fb1d8/<protocol>_<mode>_z<z>_s<seed>.csv
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$HERE/fb1d8_soup"
OUT="$HERE/results/fb1d8"
mkdir -p "$OUT"
NUM="${NUM:-65536}"
SEEDS="${SEEDS:-0 1 2}"
REP='0[}}>][.<{]<<'   # the sturdier variant: parks head a in the partner before the partner's code runs
run() {  # name, args...
  local name=$1; shift
  if [ -s "$OUT/$name.csv" ]; then echo "skip $name"; return; fi
  echo "== $name"; "$S" --num "$NUM" --quiet --log "$OUT/$name.csv" "$@"
}
for proto in cubff reversible; do
  for s in $SEEDS; do
    run "${proto}_uniform_z0_s${s}" --protocol $proto --seed $s --epochs 16384 --interval 64
  done
done
for proto in cubff reversible; do
  for z in 0.1 0.25 0.5 0.75; do
    for s in $SEEDS; do
      run "${proto}_seeded_z${z}_s${s}" --protocol $proto --seed $s --zero-frac $z \
          --seed-program "$REP" --seed-count 655 --epochs 1024 --interval 8 --dense 64
    done
  done
done
for proto in cubff reversible; do
  for z in 0.1 0.25 0.5 0.75; do
    for s in $SEEDS; do
      run "${proto}_plain_z${z}_s${s}" --protocol $proto --seed $s --zero-frac $z \
          --epochs 16384 --interval 64 --dense 64
    done
  done
done
for proto in cubff reversible; do
  run "${proto}_tailplain_z0.5_s0" --protocol $proto --seed 0 --zero-frac 0.5 --zero-mode tail \
      --epochs 16384 --interval 64 --dense 64
  run "${proto}_tailseeded_z0.5_s0" --protocol $proto --seed 0 --zero-frac 0.5 --zero-mode tail \
      --seed-program "$REP" --seed-count 655 --epochs 1024 --interval 8 --dense 64
done
echo "done: $OUT"
