// fb1d8 as a cubff language: BFF made reversible (XOR copy, symmetric
// brackets, executing-byte guard, a == b guard, unmatched brackets as
// no-ops), on cubff's own soup protocol (heads reset to 0 at the start
// of each interaction and discarded at the end, run ends when pc leaves
// the tape, byte-replacement mutation).  Same ten instruction bytes as
// BFF, so cubff's parsing, printing and metrics apply unchanged.
// Authored by Claude for the toy-agent repo (docs/fb1d-soup-results.md),
// 2026-12-05; semantics from fb1d8.py / docs/fb1d8_notes.md.
//
// Build: copy next to bff.inc.h (programs/soup/build_cubff.sh does)
// and run `bin/main --lang fb1d8_noheads`.  The step function is the
// one in fb1d8_core.h, inlined here so the file stands alone.

#define BFF_CUSTOM_LOGIC
#include "bff.inc.h"

namespace {

const char *Bff::name() { return "fb1d8_noheads"; }

constexpr int kN = 2 * kSingleTapeSize;

__device__ int MatchFwd(const uint8_t *t, int p) {
  int d = 1;
  for (int i = p + 1; i < kN; i++) {
    if (t[i] == '[') d++;
    else if (t[i] == ']' && --d == 0) return i;
  }
  return -1;
}

__device__ int MatchBwd(const uint8_t *t, int p) {
  int d = 1;
  for (int i = p - 1; i >= 0; i--) {
    if (t[i] == ']') d++;
    else if (t[i] == '[' && --d == 0) return i;
  }
  return -1;
}

// Heads arrive masked to 0..kN-1 by Evaluate.  pc is advanced by the
// caller; a taken jump leaves pc on the partner bracket.
bool __device__ Bff::EvaluateOne(uint8_t *tape, int &head0, int &head1,
                                 int &pc) {
  switch (tape[pc]) {
    case '<': head0--; return true;
    case '>': head0++; return true;
    case '{': head1--; return true;
    case '}': head1++; return true;
    case '-': if (head0 != pc) tape[head0]--; return true;
    case '+': if (head0 != pc) tape[head0]++; return true;
    case '.':
      if (head0 != head1 && head1 != pc) tape[head1] ^= tape[head0];
      return true;
    case ',':
      if (head0 != head1 && head0 != pc) tape[head0] ^= tape[head1];
      return true;
    case '[':
      if (tape[head0] != 0) { int m = MatchFwd(tape, pc); if (m >= 0) pc = m; }
      return true;
    case ']':
      if (tape[head0] != 0) { int m = MatchBwd(tape, pc); if (m >= 0) pc = m; }
      return true;
    default:
      return false;
  }
}

}  // namespace
