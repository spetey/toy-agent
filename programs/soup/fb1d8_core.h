// fb1d8 step semantics on a 128-cell tape, shared by the cubff language
// file (cubff/fb1d8_noheads.cu) and the soup engine (fb1d8_soup.cc).
// Authored by Claude, 2026-12-05.  Mirrors fb1d8.py exactly:
//
//   <  a -= 1          >  a += 1
//   {  b -= 1          }  b += 1
//   -  tape[a] -= 1    +  tape[a] += 1
//   .  tape[b] ^= tape[a]
//   ,  tape[a] ^= tape[b]
//   [  if tape[a] != 0: p = matching ]      (enter body only when zero)
//   ]  if tape[a] != 0: p = matching [      (repeat body while nonzero)
//   anything else: no-op
//
// Guards (bijectivity): a write whose target is tape[p] is a no-op; an
// XOR with a == b is a no-op; an unmatched bracket is a no-op.  Bracket
// matching is ordinary nesting over the linear tape 0..N-1, no wrap.
//
// Exec(t, a, b, p) executes t[p] and, for a taken jump, sets p to the
// partner bracket.  The caller then does p += 1 and decides what a p
// of N means (halt in cubff's protocol, wrap in fb1d8.py, idle in the
// reversible protocol).  ExecBack undoes one step given the landing
// position: it is purely deductive, as in fb1d8.py's step_back().
#ifndef FB1D8_CORE_H_
#define FB1D8_CORE_H_
#include <cstdint>

namespace fb1d8 {

constexpr int kN = 128;

inline int MatchFwd(const uint8_t *t, int p) {
  int d = 1;
  for (int i = p + 1; i < kN; i++) {
    if (t[i] == '[') d++;
    else if (t[i] == ']' && --d == 0) return i;
  }
  return -1;
}

inline int MatchBwd(const uint8_t *t, int p) {
  int d = 1;
  for (int i = p - 1; i >= 0; i--) {
    if (t[i] == ']') d++;
    else if (t[i] == '[' && --d == 0) return i;
  }
  return -1;
}

inline bool IsOp(uint8_t c) {
  switch (c) {
    case '<': case '>': case '{': case '}': case '-': case '+':
    case '.': case ',': case '[': case ']':
      return true;
    default:
      return false;
  }
}

// Executes t[p] (0 <= p < kN).  Heads are kept in 0..kN-1.  Returns
// true if the byte was an instruction (for cubff's op count).
inline bool Exec(uint8_t *t, int &a, int &b, int &p) {
  switch (t[p]) {
    case '<': a = (a + kN - 1) & (kN - 1); return true;
    case '>': a = (a + 1) & (kN - 1); return true;
    case '{': b = (b + kN - 1) & (kN - 1); return true;
    case '}': b = (b + 1) & (kN - 1); return true;
    case '-': if (a != p) t[a]--; return true;
    case '+': if (a != p) t[a]++; return true;
    case '.': if (a != b && b != p) t[b] ^= t[a]; return true;
    case ',': if (a != b && a != p) t[a] ^= t[b]; return true;
    case '[':
      if (t[a] != 0) { int m = MatchFwd(t, p); if (m >= 0) p = m; }
      return true;
    case ']':
      if (t[a] != 0) { int m = MatchBwd(t, p); if (m >= 0) p = m; }
      return true;
    default:
      return false;
  }
}

// Undoes one forward step that landed at p (1 <= p <= kN): finds the
// position r the op was executed at and inverts it; leaves p = r.
inline void ExecBack(uint8_t *t, int &a, int &b, int &p) {
  int r = p - 1;
  switch (t[r]) {
    case '<': a = (a + 1) & (kN - 1); break;
    case '>': a = (a + kN - 1) & (kN - 1); break;
    case '{': b = (b + 1) & (kN - 1); break;
    case '}': b = (b + kN - 1) & (kN - 1); break;
    case '-': if (a != r) t[a]++; break;
    case '+': if (a != r) t[a]--; break;
    case '.': if (a != b && b != r) t[b] ^= t[a]; break;
    case ',': if (a != b && a != r) t[a] ^= t[b]; break;
    case '[':
      // landed after a matched [ with t[a] != 0: came from its ] partner
      if (t[a] != 0) { int m = MatchFwd(t, r); if (m >= 0) r = m; }
      break;
    case ']':
      if (t[a] != 0) { int m = MatchBwd(t, r); if (m >= 0) r = m; }
      break;
    default:
      break;
  }
  p = r;
}

// cubff-style run: heads and p at 0, halt when p leaves the tape or
// after `cap` steps.  Returns the number of steps taken (including the
// halting step, as cubff counts).  *ops gets the instruction count.
inline int RunHalting(uint8_t *t, int cap, int *ops = nullptr) {
  int a = 0, b = 0, p = 0, n = 0, nops = 0;
  for (; n < cap; ) {
    if (Exec(t, a, b, p)) nops++;
    n++;
    p++;
    if (p >= kN) break;
  }
  if (ops) *ops = nops;
  return n;
}

}  // namespace fb1d8
#endif  // FB1D8_CORE_H_
