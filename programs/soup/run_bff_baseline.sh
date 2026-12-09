#!/bin/bash
# Experiment 1: BFF baseline in cubff (bff_noheads, the paper's language
# and protocol) at 2^16 programs, several seeds in parallel, each run
# single-threaded.  Stops a run once brotli bits per byte fall below 3
# (deep in a transition) or at 16384 epochs.
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
OUT="$HERE/results/bff"
mkdir -p "$OUT"
SEEDS="${SEEDS:-0 1 2 3 4 5 6 7}"
NUM="${NUM:-65536}"
EPOCHS="${EPOCHS:-16384}"
for s in $SEEDS; do
  "$ROOT/external/cubff/bin/main" --lang bff_noheads --num "$NUM" --seed "$s" \
      --max_epochs "$EPOCHS" --stopping_bpb 3 --disable_output \
      --log "$OUT/bff_noheads_n${NUM}_s${s}.csv" > "$OUT/bff_noheads_n${NUM}_s${s}.out" 2>&1 &
done
wait
echo "done: $OUT"
