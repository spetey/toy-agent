// fb1d8 primordial soup: Agüera y Arcas et al.'s "Computational Life"
// protocol on the reversible 1D language fb1d8, with a zero reservoir
// and a zero-partner replicator detector.  Authored by Claude,
// 2026-12-05.  Design: docs/fb1d-soup-feasibility.md sections 5 and 7;
// results: docs/fb1d-soup-results.md.
//
// Two protocols:
//   cubff       the authors' protocol, reproduced bit for bit from
//               external/cubff/common_language.h: SplitMix64 soup init,
//               seeded Fisher-Yates pairing per epoch, per-byte uniform
//               replacement mutation, heads and pc reset to 0 for every
//               interaction and discarded after it, run ends when pc
//               leaves the 128-cell tape or after 8192 steps.  With
//               --lang fb1d8_noheads in cubff (cubff/fb1d8_noheads.cu)
//               the logs agree to the byte (see --save-init).
//   reversible  the same pairing and the same noise stream, but every
//               program carries its own heads (a, b) and program
//               counter q; the first program of a pair supplies them
//               and keeps them; p counts on past the tape end as an
//               idle counter modulo 128 + 8192, so a halted program
//               idles for the rest of the interaction and resumes from
//               0 after the same number of idle steps next time; noise
//               is XOR with the random byte cubff would have written.
//               Every interaction is a bijection on (tape pair, heads),
//               every epoch a bijection on the soup; --reverse-check
//               runs epochs forward and back and compares.
//
// Build:  programs/soup/build.sh         (needs brotli from Homebrew)
// Run:    programs/soup/fb1d8_soup --help
#include <brotli/encode.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

#include "fb1d8_core.h"

// BFF (cubff's bff_noheads) for the control runs: overwrite copy,
// asymmetric brackets, an unmatched bracket ends the run.  Mirrors
// Bff::EvaluateOne and Bff::Evaluate in external/cubff/bff.inc.h.
namespace bff {
using fb1d8::kN;
inline int RunHalting(uint8_t *t, int cap, int *ops = nullptr) {
  int h0 = 0, h1 = 0, pc = 0, n = 0, nops = 0;
  for (; n < cap;) {
    h0 &= kN - 1; h1 &= kN - 1;
    bool op = true;
    switch (t[pc]) {
      case '<': h0--; break;
      case '>': h0++; break;
      case '{': h1--; break;
      case '}': h1++; break;
      case '+': t[h0]++; break;
      case '-': t[h0]--; break;
      case '.': t[h1] = t[h0]; break;
      case ',': t[h0] = t[h1]; break;
      case '[':
        if (t[h0] == 0) {
          int d = 1; pc++;
          for (; pc < kN && d > 0; pc++) { if (t[pc] == ']') d--; if (t[pc] == '[') d++; }
          pc--;
          if (d != 0) pc = kN;
        }
        break;
      case ']':
        if (t[h0] != 0) {
          int d = 1; pc--;
          for (; pc >= 0 && d > 0; pc--) { if (t[pc] == ']') d++; if (t[pc] == '[') d--; }
          pc++;
          if (d != 0) pc = -1;
        }
        break;
      default: op = false;
    }
    if (op) nops++;
    n++;
    if (pc < 0) break;
    pc++;
    if (pc >= kN) break;
  }
  if (ops) *ops = nops;
  return n;
}
}  // namespace bff

using fb1d8::kN;
constexpr int kTape = 64;
constexpr int kSteps = 8192;
constexpr int kM = kN + kSteps;  // modulus of the reversible p counter

// ------------------------------------------------------------ cubff RNG
static inline uint64_t SplitMix64(uint64_t seed) {
  uint64_t z = seed + 0x9e3779b97f4a7c15ULL;
  z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
  z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
  return z ^ (z >> 31);
}

struct Params {
  std::string protocol = "cubff";
  std::string lang = "fb1d8";       // fb1d8 or bff (bff: cubff protocol only)
  size_t num = 65536;
  size_t epochs = 1024;
  size_t seed = 0;
  double mutation = 1.0 / (256 * 16);
  double zero_frac = 0.0;
  std::string zero_mode = "programs";
  std::string seed_program;
  size_t seed_count = 0;
  std::string log;
  size_t interval = 64;
  size_t dense = 0;       // also log every epoch for the first `dense` epochs
  bool detect = true;
  std::string save_init, save_final, checkpoint_dir;
  size_t checkpoint_interval = 0;
  size_t threads = 0;
  size_t reverse_check = 0;
  bool selftest = false;
  bool quiet = false;
  bool dump_top = false;
};

struct Heads { uint8_t a = 0, b = 0; uint16_t q = 0; };

struct Soup {
  size_t num = 0;
  std::vector<uint8_t> bytes;   // num * 64
  std::vector<Heads> heads;     // num (reversible protocol only)
  uint8_t *prog(size_t i) { return bytes.data() + i * kTape; }
  const uint8_t *prog(size_t i) const { return bytes.data() + i * kTape; }
};

static uint32_t MutationProb(double p) {  // cubff: denominator 1 << 30
  return (uint32_t)std::llround(p * (1 << 30));
}

// ------------------------------------------------------------- threads
static size_t NumThreads(size_t requested) {
  if (requested) return requested;
  unsigned hc = std::thread::hardware_concurrency();
  return hc ? hc : 8;
}

static void ParallelFor(size_t n, size_t threads,
                        const std::function<void(size_t, size_t)> &fn) {
  if (threads <= 1 || n < 2 * threads) { fn(0, n); return; }
  std::vector<std::thread> pool;
  size_t chunk = (n + threads - 1) / threads;
  for (size_t t = 0; t < threads; t++) {
    size_t lo = t * chunk, hi = std::min(n, lo + chunk);
    if (lo >= hi) break;
    pool.emplace_back(fn, lo, hi);
  }
  for (auto &th : pool) th.join();
}

// ------------------------------------------------------- program text
// cubff notation: the ten op characters, '0' for a zero byte, 'A'..'I'
// for bytes 196..204, 'J'..'L' for bytes 241..243, any other printable
// character for its ASCII byte, and \xHH for a hex byte.
static std::vector<uint8_t> ParseProgram(const std::string &s) {
  std::vector<uint8_t> out;
  for (size_t i = 0; i < s.size(); i++) {
    char c = s[i];
    if (c == '0') out.push_back(0);
    else if (c >= 'A' && c <= 'I') out.push_back(196 + (c - 'A'));
    else if (c >= 'J' && c <= 'L') out.push_back(241 + (c - 'J'));
    else if (c == '\\' && i + 3 < s.size() && s[i + 1] == 'x') {
      out.push_back((uint8_t)strtol(s.substr(i + 2, 2).c_str(), nullptr, 16));
      i += 3;
    } else out.push_back((uint8_t)c);
  }
  return out;
}

static std::string ShowProgram(const uint8_t *p, int n = kTape) {
  std::string s;
  for (int i = 0; i < n; i++) {
    uint8_t c = p[i];
    if (c == 0) s += '0';
    else if (fb1d8::IsOp(c)) s += (char)c;
    else if (c >= 196 && c <= 204) s += (char)('A' + c - 196);
    else if (c >= 241 && c <= 243) s += (char)('J' + c - 241);
    else { char buf[8]; snprintf(buf, sizeof buf, "\\x%02x", c); s += buf; }
  }
  return s;
}

// ------------------------------------------------------- soup set-up
struct Rng {  // cubff's seed(x) = SplitMix64(SplitMix64(seed) ^ SplitMix64(x))
  uint64_t seed;
  uint64_t operator()(uint64_t x) const {
    return SplitMix64(SplitMix64(seed) ^ SplitMix64(x));
  }
};

static void SeededShuffle(std::vector<uint32_t> &s, const Rng &rng,
                          uint64_t epoch) {
  size_t len = s.size();
  for (size_t i = len; i-- > 0;) {
    size_t j = SplitMix64(rng(epoch * len + i)) % (i + 1);
    std::swap(s[i], s[j]);
  }
}

static void InitSoup(Soup &soup, const Params &P) {
  soup.num = P.num;
  soup.bytes.assign(P.num * kTape, 0);
  soup.heads.assign(P.num, Heads());
  Rng rng{P.seed};
  uint64_t seed0 = rng(0);
  for (size_t index = 0; index < P.num; index++)
    for (size_t i = 0; i < (size_t)kTape; i++)
      soup.prog(index)[i] =
          SplitMix64(kTape * P.num * seed0 + kTape * index + i) % 256;
  if (P.zero_frac > 0) {
    if (P.zero_mode == "programs") {
      std::vector<uint32_t> order(P.num);
      for (size_t i = 0; i < P.num; i++) order[i] = i;
      SeededShuffle(order, Rng{P.seed ^ 0x5eed0000}, 1);
      size_t nz = (size_t)std::llround(P.zero_frac * P.num);
      for (size_t k = 0; k < nz; k++) memset(soup.prog(order[k]), 0, kTape);
    } else if (P.zero_mode == "tail") {
      int nz = (int)std::llround(P.zero_frac * kTape);
      for (size_t i = 0; i < P.num; i++)
        memset(soup.prog(i) + kTape - nz, 0, nz);
    } else {
      fprintf(stderr, "unknown --zero-mode %s\n", P.zero_mode.c_str());
      exit(1);
    }
  }
  if (P.seed_count > 0) {
    std::vector<uint8_t> prog = ParseProgram(P.seed_program);
    if (prog.size() > (size_t)kTape) { fprintf(stderr, "seed program too long\n"); exit(1); }
    prog.resize(kTape, 196);  // pad with cubff's 'A' byte: a non-op, nonzero filler
    std::vector<uint32_t> order(P.num);
    for (size_t i = 0; i < P.num; i++) order[i] = i;
    SeededShuffle(order, Rng{P.seed ^ 0x5eed1111}, 1);
    for (size_t k = 0; k < P.seed_count && k < P.num; k++)
      memcpy(soup.prog(order[k]), prog.data(), kTape);
  }
}

// cubff checkpoint format: reset_index, num_programs, epoch, soup bytes.
static void SaveCubff(const Soup &soup, const std::string &path, size_t epoch) {
  FILE *f = fopen(path.c_str(), "wb");
  if (!f) { perror(path.c_str()); exit(1); }
  size_t reset_index = 1, num = soup.num;
  fwrite(&reset_index, sizeof reset_index, 1, f);
  fwrite(&num, sizeof num, 1, f);
  fwrite(&epoch, sizeof epoch, 1, f);
  fwrite(soup.bytes.data(), 1, soup.bytes.size(), f);
  fclose(f);
}

// --------------------------------------------------------- the step
// Reversible protocol: p in [0, kM).  p < kN executes; p >= kN idles.
static inline void StepRev(uint8_t *t, int &a, int &b, int &p) {
  if (p < kN) { fb1d8::Exec(t, a, b, p); p++; }
  else { p++; if (p == kM) p = 0; }
}
static inline void StepRevBack(uint8_t *t, int &a, int &b, int &p) {
  if (p == 0) p = kM - 1;
  else if (p > kN) p--;
  else fb1d8::ExecBack(t, a, b, p);
}

// n steps of StepRev, skipping idle stretches arithmetically.
static inline void RunRev(uint8_t *t, int &a, int &b, int &p, int n,
                          uint64_t *steps = nullptr, uint64_t *ops = nullptr) {
  while (n > 0) {
    if (p < kN) {
      if (steps) (*steps)++;
      if (ops && fb1d8::IsOp(t[p])) (*ops)++;
      fb1d8::Exec(t, a, b, p); p++; n--;
    } else {
      int idle = kM - p;          // steps until p wraps to 0
      if (idle > n) { p += n; n = 0; }
      else { p = 0; n -= idle; }
    }
  }
}
static inline void RunRevBack(uint8_t *t, int &a, int &b, int &p, int n) {
  while (n > 0) {
    if (p >= 1 && p <= kN) { fb1d8::ExecBack(t, a, b, p); n--; }
    else {
      // p == 0 came from kM-1; p in (kN, kM) came from p-1: idle stretch
      // back to kN+1 (or to 0's predecessor chain) costs p - kN steps.
      if (p == 0) { p = kM - 1; n--; continue; }
      int idle = p - kN;          // steps back until p == kN
      if (idle > n) { p -= n; n = 0; }
      else { p = kN; n -= idle; }
    }
  }
}

// ----------------------------------------------------------- epochs
struct EpochStats { uint64_t steps = 0, ops = 0, runs = 0; };

static void RunEpoch(Soup &soup, const Params &P, const Rng &rng, size_t epoch,
                     const std::vector<uint32_t> &s, EpochStats &st,
                     size_t threads, bool backward = false) {
  size_t npairs = soup.num / 2;
  uint32_t mprob = MutationProb(P.mutation);
  bool rev = P.protocol == "reversible";
  std::atomic<uint64_t> steps{0}, ops{0};
  uint64_t eseed = rng(epoch);
  ParallelFor(npairs, threads, [&](size_t lo, size_t hi) {
    uint64_t lsteps = 0, lops = 0;
    uint8_t tape[kN];
    for (size_t k = lo; k < hi; k++) {
      uint32_t p1 = s[2 * k], p2 = s[2 * k + 1];
      memcpy(tape, soup.prog(p1), kTape);
      memcpy(tape + kTape, soup.prog(p2), kTape);
      auto noise = [&]() {
        for (size_t i = 0; i < (size_t)kN; i++) {
          uint64_t r = SplitMix64((soup.num * eseed + k) * kN + i);
          uint8_t repl = r & 0xFF;
          uint64_t prob = (r >> 8) & ((1ULL << 30) - 1);
          if (prob < mprob) { if (rev) tape[i] ^= repl; else tape[i] = repl; }
        }
      };
      if (!rev) {
        noise();
        int nops = 0;
        lsteps += P.lang == "bff" ? bff::RunHalting(tape, kSteps, &nops)
                                  : fb1d8::RunHalting(tape, kSteps, &nops);
        lops += nops;
      } else {
        Heads &h = soup.heads[p1];
        int a = h.a, b = h.b, p = h.q;
        if (!backward) {
          noise();
          RunRev(tape, a, b, p, kSteps, &lsteps, &lops);
        } else {
          RunRevBack(tape, a, b, p, kSteps);
          noise();
        }
        h.a = a; h.b = b; h.q = p;
      }
      memcpy(soup.prog(p1), tape, kTape);
      memcpy(soup.prog(p2), tape + kTape, kTape);
    }
    steps += lsteps; ops += lops;
  });
  st.steps += steps; st.ops += ops; st.runs += npairs;
}

// ---------------------------------------------------------- detector
// Program S with a zero partner, heads and p at 0, cubff halting rule:
//   1  exact: (S, S)          2  reversed: (S, reverse S)
//   0  neither.  All-zero programs are not counted.
static bool g_bff = false;  // language of the detector
static int DetectZeroPartner(const uint8_t *S) {
  uint8_t t[kN];
  memcpy(t, S, kTape);
  memset(t + kTape, 0, kTape);
  if (g_bff) bff::RunHalting(t, kSteps); else fb1d8::RunHalting(t, kSteps);
  if (memcmp(t, S, kTape) != 0) return 0;
  if (memcmp(t + kTape, S, kTape) == 0) return 1;
  bool rev = true;
  for (int i = 0; i < kTape && rev; i++) rev = t[kTape + i] == S[kTape - 1 - i];
  return rev ? 2 : 0;
}

// Same, but from the program's own carried heads under the reversible
// protocol's step rule (what would happen next epoch with a zero partner).
static int DetectOwnHeads(const uint8_t *S, Heads h) {
  uint8_t t[kN];
  memcpy(t, S, kTape);
  memset(t + kTape, 0, kTape);
  int a = h.a, b = h.b, p = h.q;
  RunRev(t, a, b, p, kSteps);
  if (memcmp(t, S, kTape) != 0) return 0;
  return memcmp(t + kTape, S, kTape) == 0 ? 1 : 0;
}

// S with a copy of itself: does one copy come back as zeros?
static bool DetectEraser(const uint8_t *S) {
  uint8_t t[kN], z[kTape] = {};
  memcpy(t, S, kTape);
  memcpy(t + kTape, S, kTape);
  if (g_bff) bff::RunHalting(t, kSteps); else fb1d8::RunHalting(t, kSteps);
  return (memcmp(t, S, kTape) == 0 && memcmp(t + kTape, z, kTape) == 0) ||
         (memcmp(t + kTape, S, kTape) == 0 && memcmp(t, z, kTape) == 0);
}

// ----------------------------------------------------------- metrics
struct Metrics {
  double h0 = 0, bpb = 0, higher = 0;
  double zero_bytes = 0, zero_progs = 0;
  size_t unique = 0, top_count = 0;
  std::string top;
  bool top_is_rep = false;
  size_t rep = 0, rep_rev = 0, rep_own = 0, eraser = 0;
  size_t nonzero_progs = 0;
};

static uint64_t HashProg(const uint8_t *p) {
  uint64_t h = 0xcbf29ce484222325ULL;
  for (int i = 0; i < kTape; i++) { h ^= p[i]; h *= 0x100000001b3ULL; }
  return h;
}

static Metrics Measure(const Soup &soup, const Params &P, size_t threads,
                       std::vector<uint8_t> &brotli_buf) {
  Metrics m;
  size_t counts[256] = {};
  for (uint8_t c : soup.bytes) counts[c]++;
  double n = soup.bytes.size();
  for (int i = 0; i < 256; i++)
    if (counts[i]) { double f = counts[i] / n; m.h0 -= f * std::log2(f); }
  m.zero_bytes = counts[0] / n;
  size_t bsize = brotli_buf.size();
  BrotliEncoderCompress(2, 24, BROTLI_MODE_GENERIC, soup.bytes.size(),
                        soup.bytes.data(), &bsize, brotli_buf.data());
  m.bpb = bsize * 8.0 / n;
  m.higher = m.h0 - m.bpb;

  std::vector<uint64_t> hashes(soup.num);
  uint8_t zero[kTape] = {};
  size_t zp = 0;
  for (size_t i = 0; i < soup.num; i++) {
    hashes[i] = HashProg(soup.prog(i));
    if (memcmp(soup.prog(i), zero, kTape) == 0) zp++;
  }
  m.zero_progs = (double)zp / soup.num;
  m.nonzero_progs = soup.num - zp;
  std::vector<uint32_t> order(soup.num);
  for (size_t i = 0; i < soup.num; i++) order[i] = i;
  std::sort(order.begin(), order.end(),
            [&](uint32_t x, uint32_t y) { return hashes[x] < hashes[y]; });
  size_t run = 0, best = 0, best_at = 0;
  for (size_t i = 0; i < soup.num; i++) {
    run = (i > 0 && hashes[order[i]] == hashes[order[i - 1]]) ? run + 1 : 1;
    if (run == 1) m.unique++;
    if (run > best && memcmp(soup.prog(order[i]), zero, kTape) != 0) {
      best = run; best_at = order[i];
    }
  }
  m.top_count = best;
  if (best) m.top = ShowProgram(soup.prog(best_at));

  if (P.detect) {
    std::atomic<size_t> rep{0}, rep_rev{0}, rep_own{0}, eraser{0};
    bool rev = P.protocol == "reversible";
    ParallelFor(soup.num, threads, [&](size_t lo, size_t hi) {
      size_t r = 0, rr = 0, ro = 0, er = 0;
      for (size_t i = lo; i < hi; i++) {
        const uint8_t *S = soup.prog(i);
        if (memcmp(S, zero, kTape) == 0) continue;
        int d = DetectZeroPartner(S);
        if (d == 1) { r++; if (DetectEraser(S)) er++; }
        else if (d == 2) rr++;
        if (rev && DetectOwnHeads(S, soup.heads[i])) ro++;
      }
      rep += r; rep_rev += rr; rep_own += ro; eraser += er;
    });
    m.rep = rep; m.rep_rev = rep_rev; m.rep_own = rep_own; m.eraser = eraser;
    if (best) m.top_is_rep = DetectZeroPartner(soup.prog(best_at)) == 1;
  }
  return m;
}

// ------------------------------------------------------- robustness
// A program against K random partners in both slots: how often it
// survives intact, and how often an exact (or reversed) copy of it
// appears in the partner's slot.
static void Robustness(const std::string &text, size_t K, bool bff_lang) {
  std::vector<uint8_t> S = ParseProgram(text);
  S.resize(kTape, 196);
  uint64_t x = 4242;
  size_t intact[2] = {}, exact[2] = {}, rev[2] = {}, untouched[2] = {};
  for (size_t k = 0; k < K; k++) {
    for (int slot = 0; slot < 2; slot++) {
      uint8_t t[kN], R[kTape];
      for (int i = 0; i < kTape; i++) { x = SplitMix64(x); R[i] = x & 0xFF; }
      memcpy(t + slot * kTape, S.data(), kTape);
      memcpy(t + (1 - slot) * kTape, R, kTape);
      if (bff_lang) bff::RunHalting(t, kSteps); else fb1d8::RunHalting(t, kSteps);
      const uint8_t *me = t + slot * kTape, *other = t + (1 - slot) * kTape;
      if (memcmp(me, S.data(), kTape) == 0) intact[slot]++;
      if (memcmp(other, S.data(), kTape) == 0) exact[slot]++;
      if (memcmp(other, R, kTape) == 0) untouched[slot]++;
      bool r = true;
      for (int i = 0; i < kTape && r; i++) r = other[i] == S[kTape - 1 - i];
      if (r) rev[slot]++;
    }
  }
  printf("%s vs %zu random partners (%s):\n", ShowProgram(S.data()).c_str(), K,
         bff_lang ? "bff" : "fb1d8");
  for (int slot = 0; slot < 2; slot++)
    printf("  slot %d: self intact %.3f, partner became exact copy %.3f, "
           "reversed copy %.3f, partner untouched %.3f\n", slot,
           (double)intact[slot] / K, (double)exact[slot] / K,
           (double)rev[slot] / K, (double)untouched[slot] / K);
}

// ---------------------------------------------------------------- search
// Every program whose first L bytes are over {ten ops, 0, A} and whose
// remaining bytes are A: which pass the zero-partner detector?  Prints
// each hit (exact copies only) and the count.
static void SearchReplicators(int L, size_t threads) {
  static const char alphabet[] = "<>{}-+.,[]0A";
  const int K = 12;
  uint64_t total = 1;
  for (int i = 0; i < L; i++) total *= K;
  std::atomic<uint64_t> hits{0}, mirror{0};
  std::vector<std::string> found[64];
  ParallelFor(total, threads, [&](size_t lo, size_t hi) {
    for (uint64_t n = lo; n < hi; n++) {
      std::string text;
      uint64_t m = n;
      for (int i = 0; i < L; i++) { text += alphabet[m % K]; m /= K; }
      std::vector<uint8_t> S = ParseProgram(text);
      S.resize(kTape, 196);
      int d = DetectZeroPartner(S.data());
      if (d == 1) { hits++; if (hits <= 40) printf("  %s\n", text.c_str()); }
      else if (d == 2) { mirror++; if (mirror <= 20) printf("  mirror %s\n", text.c_str()); }
    }
  });
  printf("L=%d: %llu prefixes, %llu exact replicators, %llu mirror copiers\n", L,
         (unsigned long long)total, (unsigned long long)hits.load(),
         (unsigned long long)mirror.load());
}

// ------------------------------------------------------------ selftest
static bool SelfTest() {
  bool ok = true;
  uint64_t x = 12345;
  auto rnd = [&]() { x = SplitMix64(x); return x; };
  const char ops[] = "<>{}-+.,[]";
  // 1. bracket matching equals fb1d8.py's stack matching
  {
    int bad = 0;
    for (int trial = 0; trial < 2000; trial++) {
      uint8_t t[kN];
      for (int i = 0; i < kN; i++) {
        uint64_t r = rnd();
        t[i] = (r % 3 == 0) ? '[' : (r % 3 == 1) ? ']' : (uint8_t)(r >> 8);
      }
      int stack[kN], sp = 0, mt[kN];
      for (int i = 0; i < kN; i++) mt[i] = -1;
      for (int i = 0; i < kN; i++) {
        if (t[i] == '[') stack[sp++] = i;
        else if (t[i] == ']' && sp) { int j = stack[--sp]; mt[i] = j; mt[j] = i; }
      }
      for (int i = 0; i < kN; i++) {
        if (t[i] == '[' && fb1d8::MatchFwd(t, i) != mt[i]) bad++;
        if (t[i] == ']' && fb1d8::MatchBwd(t, i) != mt[i]) bad++;
      }
    }
    printf("  bracket matching vs stack matching: %d mismatches\n", bad);
    ok &= bad == 0;
  }
  // 2. exact reversal of random self-modifying trajectories (wrapping p,
  //    as fb1d8.py) and of the reversible-protocol step with idling
  {
    int bad = 0, badrev = 0;
    for (int trial = 0; trial < 500; trial++) {
      uint8_t t[kN], t0[kN];
      for (int i = 0; i < kN; i++) {
        uint64_t r = rnd();
        t[i] = (r % 10 < 7) ? ops[(r >> 8) % 10] : (r % 10 == 7) ? 0 : (uint8_t)(r >> 16);
      }
      memcpy(t0, t, kN);
      int a = rnd() % kN, b = rnd() % kN, p = rnd() % kN, a0 = a, b0 = b, p0 = p;
      for (int i = 0; i < 2000; i++) { fb1d8::Exec(t, a, b, p); p = (p + 1) % kN; }
      for (int i = 0; i < 2000; i++) { if (p == 0) p = kN; fb1d8::ExecBack(t, a, b, p); }
      if (memcmp(t, t0, kN) || a != a0 || b != b0 || p != p0) bad++;
      memcpy(t, t0, kN); a = a0; b = b0; p = rnd() % kM; p0 = p;
      for (int i = 0; i < 3000; i++) StepRev(t, a, b, p);
      for (int i = 0; i < 3000; i++) StepRevBack(t, a, b, p);
      if (memcmp(t, t0, kN) || a != a0 || b != b0 || p != p0) badrev++;
    }
    printf("  500 random trajectories x 2000 steps: reversal failures %d "
           "(wrapping), %d (reversible-protocol step)\n", bad, badrev);
    ok &= bad == 0 && badrev == 0;
  }
  // 3. the hand-built replicators
  {
    const char *reps[] = {"0[}}>][.<{]", "0[}>][<][.>}]", "0[}}}}}>][<][.>}]"};
    for (const char *r : reps) {
      std::string s = r;
      while (s.size() < (size_t)kTape) s += 'A';
      std::vector<uint8_t> S = ParseProgram(s);
      int d = DetectZeroPartner(S.data());
      bool e = DetectEraser(S.data());
      printf("  %-20s zero-partner detector %d, eraser %d\n", r, d, (int)e);
      ok &= d == 1 && e;
    }
  }
  return ok;
}

// Dump for check_core.py: seeded random states, 300 wrapping steps.
static void SelfTestDump(int n) {
  uint64_t x = 777;
  auto rnd = [&]() { x = SplitMix64(x); return x; };
  const char ops[] = "<>{}-+.,[]";
  for (int trial = 0; trial < n; trial++) {
    uint8_t t[kN];
    for (int i = 0; i < kN; i++) {
      uint64_t r = rnd();
      t[i] = (r % 10 < 7) ? ops[(r >> 8) % 10] : (r % 10 == 7) ? 0 : (uint8_t)(r >> 16);
    }
    int a = rnd() % kN, b = rnd() % kN, p = rnd() % kN;
    for (int i = 0; i < kN; i++) printf("%02x", t[i]);
    printf(" %d %d %d ", a, b, p);
    for (int i = 0; i < 300; i++) { fb1d8::Exec(t, a, b, p); p = (p + 1) % kN; }
    for (int i = 0; i < kN; i++) printf("%02x", t[i]);
    printf(" %d %d %d\n", a, b, p);
  }
}

// ---------------------------------------------------------------- main
static void Usage() {
  fprintf(stderr,
    "fb1d8_soup [options]\n"
    "  --protocol cubff|reversible   (default cubff)\n"
    "  --lang fb1d8|bff   (default fb1d8; bff only with the cubff protocol)\n"
    "  --num N            programs (default 65536, even)\n"
    "  --epochs E         epochs to run (default 1024)\n"
    "  --seed S           (default 0)\n"
    "  --mutation P       per-byte rate per epoch (default 1/4096); 0 for none\n"
    "  --zero-frac Z      fraction of the soup that starts as zeros\n"
    "  --zero-mode M      programs (whole all-zero programs) or tail (a zero\n"
    "                     tail of Z*64 bytes in every program)\n"
    "  --seed-program T --seed-count K   put K copies of program T in the soup\n"
    "                     (cubff notation; padded to 64 bytes with 'A' = byte 196)\n"
    "  --log FILE         CSV log every --interval epochs (default 64)\n"
    "  --dense N          also log every one of the first N epochs\n"
    "  --no-detect        skip the replicator detector\n"
    "  --save-init FILE   write the initial soup in cubff's checkpoint format\n"
    "  --save-final FILE  write the final soup\n"
    "  --checkpoint-dir D --checkpoint-interval I\n"
    "  --threads T        (default: all cores)\n"
    "  --reverse-check E  reversible: run E epochs forward, E back, compare\n"
    "  --dump-top         print the most common program at each log line\n"
    "  --robustness PROG  run PROG against 20000 random partners in both slots\n"
    "  --search L         all L-byte prefixes over {ops, 0, A} + A filler through the detector\n"
    "  --selftest | --selftest-dump N | --quiet\n");
}

int main(int argc, char **argv) {
  Params P;
  int dump_n = 0;
  std::string robust_prog;
  int search_L = 0;
  for (int i = 1; i < argc; i++) {
    std::string f = argv[i];
    auto next = [&]() -> std::string {
      if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", f.c_str()); exit(1); }
      return argv[++i];
    };
    if (f == "--protocol") P.protocol = next();
    else if (f == "--lang") P.lang = next();
    else if (f == "--num") P.num = std::stoul(next());
    else if (f == "--epochs") P.epochs = std::stoul(next());
    else if (f == "--seed") P.seed = std::stoul(next());
    else if (f == "--mutation") P.mutation = std::stod(next());
    else if (f == "--zero-frac") P.zero_frac = std::stod(next());
    else if (f == "--zero-mode") P.zero_mode = next();
    else if (f == "--seed-program") P.seed_program = next();
    else if (f == "--seed-count") P.seed_count = std::stoul(next());
    else if (f == "--log") P.log = next();
    else if (f == "--interval") P.interval = std::stoul(next());
    else if (f == "--dense") P.dense = std::stoul(next());
    else if (f == "--no-detect") P.detect = false;
    else if (f == "--save-init") P.save_init = next();
    else if (f == "--save-final") P.save_final = next();
    else if (f == "--checkpoint-dir") P.checkpoint_dir = next();
    else if (f == "--checkpoint-interval") P.checkpoint_interval = std::stoul(next());
    else if (f == "--threads") P.threads = std::stoul(next());
    else if (f == "--reverse-check") P.reverse_check = std::stoul(next());
    else if (f == "--dump-top") P.dump_top = true;
    else if (f == "--selftest") P.selftest = true;
    else if (f == "--selftest-dump") dump_n = std::stoi(next());
    else if (f == "--robustness") { robust_prog = next(); }
    else if (f == "--search") search_L = std::stoi(next());
    else if (f == "--quiet") P.quiet = true;
    else { Usage(); return 1; }
  }
  if (dump_n) { SelfTestDump(dump_n); return 0; }
  if (!robust_prog.empty()) { Robustness(robust_prog, 20000, P.lang == "bff"); return 0; }
  if (search_L) { g_bff = P.lang == "bff"; SearchReplicators(search_L, NumThreads(P.threads)); return 0; }
  if (P.selftest) {
    bool ok = SelfTest();
    printf(ok ? "SELFTEST OK\n" : "SELFTEST FAILED\n");
    return ok ? 0 : 1;
  }
  if (P.protocol != "cubff" && P.protocol != "reversible") { Usage(); return 1; }
  if (P.num % 2) { fprintf(stderr, "--num must be even\n"); return 1; }
  if (P.lang != "fb1d8" && P.lang != "bff") { Usage(); return 1; }
  if (P.lang == "bff" && P.protocol != "cubff") { fprintf(stderr, "bff is irreversible: --protocol cubff only\n"); return 1; }
  size_t threads = NumThreads(P.threads);
  g_bff = P.lang == "bff";

  Soup soup;
  InitSoup(soup, P);
  if (!P.save_init.empty()) SaveCubff(soup, P.save_init, 0);
  Soup initial;
  if (P.reverse_check) initial = soup;

  std::vector<uint8_t> brotli_buf(BrotliEncoderMaxCompressedSize(soup.bytes.size()));
  FILE *logf = nullptr;
  if (!P.log.empty()) {
    logf = fopen(P.log.c_str(), "w");
    if (!logf) { perror(P.log.c_str()); return 1; }
    fprintf(logf, "epoch,h0,brotli_bpb,higher_entropy,zero_bytes_frac,zero_progs_frac,"
                  "unique_progs,top_count,top_is_rep,rep_frac,rep_rev_frac,rep_own_frac,"
                  "eraser_frac,steps_per_run,ops_per_run,elapsed_s%s\n",
            P.dump_top ? ",top" : "");
  }
  Rng rng{P.seed};
  std::vector<uint32_t> s(soup.num);
  EpochStats st;
  auto t0 = std::chrono::steady_clock::now();
  auto report = [&](size_t epoch_label) {
    Metrics m = Measure(soup, P, threads, brotli_buf);
    double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    double spr = st.runs ? (double)st.steps / st.runs : 0;
    double opr = st.runs ? (double)st.ops / st.runs : 0;
    double nz = m.nonzero_progs ? (double)m.nonzero_progs : 1;
    if (!P.quiet)
      printf("epoch %6zu  H0 %.4f bpb %.4f higher %.4f  zeros %.4f/%.4f  uniq %zu top %zu%s"
             "  rep %.5f rev %.5f own %.5f eras %.5f  steps/run %.1f  %.1fs%s%s\n",
             epoch_label, m.h0, m.bpb, m.higher, m.zero_bytes, m.zero_progs, m.unique,
             m.top_count, m.top_is_rep ? "*" : "", m.rep / nz, m.rep_rev / nz,
             m.rep_own / nz, m.eraser / nz, spr, el,
             P.dump_top ? "  " : "", P.dump_top ? m.top.c_str() : "");
    if (logf) {
      fprintf(logf, "%zu,%.6f,%.6f,%.6f,%.6f,%.6f,%zu,%zu,%d,%.6f,%.6f,%.6f,%.6f,%.3f,%.3f,%.1f",
              epoch_label, m.h0, m.bpb, m.higher, m.zero_bytes, m.zero_progs, m.unique,
              m.top_count, (int)m.top_is_rep, m.rep / nz, m.rep_rev / nz, m.rep_own / nz,
              m.eraser / nz, spr, opr, el);
      if (P.dump_top) fprintf(logf, ",%s", m.top.c_str());
      fprintf(logf, "\n");
      fflush(logf);
    }
    st = EpochStats();
  };

  for (size_t epoch = 0; epoch < P.epochs; epoch++) {
    for (size_t i = 0; i < soup.num; i++) s[i] = i;
    SeededShuffle(s, rng, epoch);
    RunEpoch(soup, P, rng, epoch, s, st, threads);
    if (epoch % P.interval == 0 || epoch < P.dense) report(epoch + 1);  // cubff labels 1, 65, 129, ...
    if (!P.checkpoint_dir.empty() && P.checkpoint_interval &&
        (epoch + 1) % P.checkpoint_interval == 0) {
      char path[4096];
      snprintf(path, sizeof path, "%s/%010zu.dat", P.checkpoint_dir.c_str(), epoch + 1);
      SaveCubff(soup, path, epoch + 1);
    }
  }
  if (P.epochs % P.interval != 1) report(P.epochs);
  if (!P.save_final.empty()) SaveCubff(soup, P.save_final, P.epochs);

  if (P.reverse_check) {
    if (P.protocol != "reversible") { fprintf(stderr, "--reverse-check needs --protocol reversible\n"); return 1; }
    Soup fwd = soup;
    EpochStats st2;
    for (size_t epoch = P.epochs; epoch-- > 0;) {
      for (size_t i = 0; i < soup.num; i++) s[i] = i;
      SeededShuffle(s, rng, epoch);
      RunEpoch(soup, P, rng, epoch, s, st2, threads, /*backward=*/true);
    }
    bool same = soup.bytes == initial.bytes;
    size_t hd = 0;
    for (size_t i = 0; i < soup.num; i++)
      if (soup.heads[i].a != initial.heads[i].a || soup.heads[i].b != initial.heads[i].b ||
          soup.heads[i].q != initial.heads[i].q) hd++;
    size_t bd = 0;
    for (size_t i = 0; i < soup.bytes.size(); i++) bd += soup.bytes[i] != initial.bytes[i];
    size_t changed = 0;
    for (size_t i = 0; i < soup.bytes.size(); i++) changed += fwd.bytes[i] != initial.bytes[i];
    printf("reverse check over %zu epochs: %zu bytes differ, %zu heads differ "
           "(%zu bytes had changed forward) -> %s\n",
           P.epochs, bd, hd, changed, (same && hd == 0) ? "EXACT" : "MISMATCH");
    if (!(same && hd == 0)) return 2;
  }
  if (logf) fclose(logf);
  return 0;
}
