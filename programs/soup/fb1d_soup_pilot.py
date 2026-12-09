#!/usr/bin/env python3
"""Pilot soup on the 16-bit fb1d (fb1d.py's own Machine), cubff's protocol
only, small scale (pure Python: ~0.7M steps/s).  Experiment 4 of
docs/fb1d-soup-results.md.

Protocol (as cubff / the fb1d8 engine): programs of 64 cells, seeded
pairing each epoch, pair tape of 128 cells, heads and p at 0, run until
p leaves the tape or 8192 steps, per-cell replacement mutation with a
uniform random 16-bit value at 1/4096 per epoch.  Barriers (0xFFFF
cells) empty the bracket stacks, as in fb1d.  Metrics over the tape's
little-endian bytes: byte entropy, brotli q2 bits per byte, their
difference; zero-cell fraction; unique programs; zero-partner
replicator detector (program + 64 zero cells -> two copies).

  agent-venv/bin/python programs/soup/fb1d_soup_pilot.py --num 4096 --epochs 512 --seed 0 \
      --log programs/soup/results/fb1d16/cubff_uniform_s0.csv
Options: --zero-frac Z (all-zero programs), --seed-count K (copies of the
fb1d translation of the fb1d8 replicator 0[}}>][.<{]<< with NOP fillers),
--selftest.
"""
import argparse, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import brotli
from fb1d import Machine, IP, assemble, NOP_FILLER, _CELL_TO_PAYLOAD_RAW
from collections import Counter
import math

N = 128; T = 64; CAP = 8192
REP_TEXT = '0 [}}>] [.<{] <<' + ' _' * 51   # 64 cells: the fb1d8 replicator, NOP filler


def run_pair(m, tape):
    """Run a 128-cell pair from heads 0; return steps."""
    m.tape = tape
    m.invalidate()
    ip = m.ips[0]
    ip.a = ip.b = ip.ix = ip.p = 0; ip.b_dir = 1
    n = 0
    while n < CAP:
        m.step_ip(0)
        n += 1
        if ip.p == 0:     # wrapped past 127: halted
            break
    return n


def detect(m, prog):
    tape = list(prog) + [0] * T
    run_pair(m, tape)
    return tape[:T] == list(prog) and tape[T:] == list(prog)


def metrics(m, soup, detect_reps=True):
    raw = bytearray()
    for prog in soup:
        for v in prog:
            raw += bytes((v & 255, v >> 8))
    counts = Counter(raw)
    n = len(raw)
    h0 = -sum(c / n * math.log2(c / n) for c in counts.values())
    bpb = len(brotli.compress(bytes(raw), quality=2, lgwin=24)) * 8 / n
    zeros = sum(v == 0 for prog in soup for v in prog) / (len(soup) * T)
    zprogs = sum(all(v == 0 for v in prog) for prog in soup) / len(soup)
    uniq = len(set(tuple(p) for p in soup))
    rep = 0
    if detect_reps:
        for prog in soup:
            if any(prog) and detect(m, prog):
                rep += 1
    nz = max(1, sum(any(p) for p in soup))
    return dict(h0=h0, bpb=bpb, higher=h0 - bpb, zero_cells=zeros, zero_progs=zprogs,
                unique=uniq, rep_frac=rep / nz)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--num', type=int, default=4096)
    ap.add_argument('--epochs', type=int, default=512)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--mutation', type=float, default=1 / 4096)
    ap.add_argument('--zero-frac', type=float, default=0.0)
    ap.add_argument('--seed-count', type=int, default=0)
    ap.add_argument('--interval', type=int, default=16)
    ap.add_argument('--log')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args()
    m = Machine(N)
    rep = assemble(REP_TEXT)
    assert len(rep) == T
    if args.selftest:
        print('fb1d replicator with zero partner ->', detect(m, rep))
        t = rep + rep; run_pair(m, t)
        print('fb1d replicator with its own copy -> (S, zeros):', t[:T] == rep and not any(t[T:]))
        return
    rng = random.Random(args.seed)
    soup = [[rng.randrange(65536) for _ in range(T)] for _ in range(args.num)]
    nz = round(args.zero_frac * args.num)
    order = list(range(args.num)); rng.shuffle(order)
    for i in order[:nz]:
        soup[i] = [0] * T
    rng.shuffle(order)
    for i in order[:args.seed_count]:
        soup[i] = list(rep)
    logf = open(args.log, 'w') if args.log else None
    cols = 'epoch,h0,brotli_bpb,higher_entropy,zero_cells_frac,zero_progs_frac,unique_progs,rep_frac,steps_per_run,elapsed_s'
    if logf: logf.write(cols + '\n')
    t0 = time.time(); steps = 0; runs = 0
    def report(epoch):
        nonlocal steps, runs
        mt = metrics(m, soup)
        spr = steps / runs if runs else 0
        line = (f"{epoch},{mt['h0']:.6f},{mt['bpb']:.6f},{mt['higher']:.6f},{mt['zero_cells']:.6f},"
                f"{mt['zero_progs']:.6f},{mt['unique']},{mt['rep_frac']:.6f},{spr:.3f},{time.time()-t0:.1f}")
        print(line, flush=True)
        if logf: logf.write(line + '\n'); logf.flush()
        steps = runs = 0
    for epoch in range(args.epochs):
        idx = list(range(args.num)); rng.shuffle(idx)
        for k in range(args.num // 2):
            p1, p2 = idx[2 * k], idx[2 * k + 1]
            tape = soup[p1] + soup[p2]
            if args.mutation > 0:
                for i in range(N):
                    if rng.random() < args.mutation:
                        tape[i] = rng.randrange(65536)
            steps += run_pair(m, tape); runs += 1
            soup[p1] = tape[:T]; soup[p2] = tape[T:]
        if epoch % args.interval == 0:
            report(epoch + 1)
    if args.epochs % args.interval != 1:
        report(args.epochs)


if __name__ == '__main__':
    main()
