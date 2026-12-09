#!/usr/bin/env python3
"""Check the C++ fb1d8 core (fb1d8_soup --selftest-dump) against fb1d8.py:
the same seeded random states stepped 300 times must agree exactly."""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
from fb1d8 import FB1D8

n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
out = subprocess.run([os.path.join(HERE, 'fb1d8_soup'), '--selftest-dump', str(n)],
                     capture_output=True, text=True, check=True).stdout
bad = 0
for line in out.strip().split('\n'):
    t0, a, b, p, t1, a1, b1, p1 = line.split()
    m = FB1D8(128)
    m.tape = list(bytes.fromhex(t0)); m.a, m.b, m.p = int(a), int(b), int(p); m._mt = None
    for _ in range(300):
        m.step()
    if bytes(m.tape).hex() != t1 or (m.a, m.b, m.p) != (int(a1), int(b1), int(p1)):
        bad += 1
print(f"{n} random states x 300 steps: {bad} mismatches between C++ core and fb1d8.py")
sys.exit(1 if bad else 0)
