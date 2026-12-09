#!/bin/bash
# BFF with 1% seeded palindromic replicators ([{.>] + 54 A + ]>.{[), the
# engine's bff language (bit-identical to cubff's bff_noheads), for the
# comparison with the seeded fb1d8 runs: the replicator should take over.
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/results/bff"
for s in ${SEEDS:-0 1 2}; do
  "$HERE/fb1d8_soup" --lang bff --num 65536 --seed $s --epochs 1024 --interval 8 --dense 64 \
      --seed-program '[{.>]AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA]>.{[' --seed-count 655 --quiet --threads 4 --log "$OUT/bff_seeded_s$s.csv"
done
