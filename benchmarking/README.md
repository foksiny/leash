# Benchmarks — cross-language performance & memory

The measured 2.4.6 results (19 tasks, four languages, every optimization
level including Leash `Os`/`Oz`, 9 runs per cell) are published as a docs page:
**[docs/benchmarks.html](../docs/benchmarks.html)**. It contains the median
wall time, min/max/σ, CPU time, peak RSS, binary size, compile time and the
machine/toolchain details behind every number. This README is the
reproducibility notes and the per-task fairness reasoning.

## Run it yourself

```bash
# Default: Leash builds use the compiler's scoped arena (the native default).
rm -rf ~/.leash/ircache ~/.leash/shcache
python3 scripts/benchmark.py --langs leash c cpp rust --runs 9 \
    --json benchmarking/results_2.4.10.json

# Explicit GC builds instead:
LEASH_BENCH_GC=1 python3 scripts/benchmark.py --langs leash --runs 9

# Explicit arena (same code path as the default):
LEASH_BENCH_ARENA=1 python3 scripts/benchmark.py --langs leash --runs 9
```

`--json` files are git-ignored (`*.json`); regenerate them rather than
checking them in. Regenerate the docs page from a JSON file with:

```bash
python3 scripts/gen_benchmark_docs.py --json benchmarking/results_2.4.10.json \
    --out docs/benchmarks.html --version 2.4.6 --date 2026-11-30
``` The sources for every task are checked in under `tasks/`
so every cell can be audited. Language coverage is **not** uniform:

| Language | Tasks with source | Levels |
|---|---|---|
| Leash | all 19 | O0–O4 plus Os/Oz |
| C | `fib`, `pi`, `primes` | O0–O3 |
| C++ | 17 (all except `ai_mlp`, `allocstress`) | O0–O3 |
| Rust | 17 (all except `ai_mlp`, `allocstress`) | O0–O3 |

`ai_mlp` has a `.py` reference implementation, but Python is not part of
the harness. `allocstress` is Leash-only. A missing source shows as `—`
in the tables, not as a failure. GNU `time -v` is used for child peak RSS
and user+system CPU time; the harness prefers GCC for C/C++ (falls back to
Clang) and the Leash compiler always drives Clang because it emits LLVM IR.

## Methodology

- One single-shot compile per cell; nine executions of the resulting binary.
- Reported: median wall time (plus mean/min/max/σ in JSON), median CPU time,
  max peak RSS, median RSS, binary size. CPU time has 10&nbsp;ms resolution
  in GNU `time -v`; short tasks round to zero.
- Every child is capped at `LEASH_MEM_CAP_MB` MiB (default 1024). Where
  `systemd-run --user --scope` enforces `MemoryMax`, the cgroup kills the
  child; otherwise a 20&nbsp;ms `/proc/<pid>/status` VmRSS watchdog does.
  A capped run is reported as `ERR`, never as a pass. The same guard can be
  used for the test suite: `python3 scripts/mem_guard.py -- pytest tests/ -q`.
- Clear `~/.leash/shcache` **and** `~/.leash/ircache` before a measurement
  series; imports are not part of the IR-cache key, so an imported program
  can otherwise reuse stale IR. Never overlap compiles with runs — parallel
  compiles can corrupt the shared cache.
- For fair GC-vs-arena comparisons, interleave mode order across repetitions
  (GC, arena, arena, GC, …) so frequency/load drift does not favour one side.
  The harness does **not** compare outputs between modes: output parity is a
  test-suite contract (`tests/test_generated_differential.py`), not a
  benchmark harness gate. Record child CPU as well as wall time manually via
  `/usr/bin/time -v` if you need CPU-bound conclusions.
- Reclamation poisoning is on by default in arena builds
  (`LEASH_ARENA_POISON=0` disables the memset for final peak-speed runs once
  lifetimes are validated). Compare like-for-like configurations. See
  `docs/advanced.html` for the full safety model.

## Task results

All measured tables and the machine description live in
[`docs/benchmarks.html`](../docs/benchmarks.html). Highlight from the 2.4.6
run on the reference host (13th-gen i3-1305U, 6 vCPU, 7.5 GiB RAM):

- Leash O3/O4 add thin LTO plus recursive-call cloning. `fib` goes from
  ~261 ms at O1 to ~6.6 ms at O3/O4, while O3/O4 compile slower because the
  compiler retains the IR and performs the unroll.
- Not every task benefits from O3: `hash_lookup` is fastest at O2
  (9.4 ms vs 13.4 ms at O1), `fp_math` is fastest at O4 (8.3 ms vs 13.2 ms
  at O1), and `sort_string` is fastest at O2 (9.1 ms vs 12.9 ms at O1).
- RSS is essentially flat across O levels: the level controls work, not the
  live-set size.

## Fairness notes (per task)

| Task | Leash | C++ | Rust | Allocation pattern |
|---|---|---|---|---|
| `ai_mlp` | two-layer MLP | — | — | Python reference only; no baseline in this harness |
| `alloc_churn_loop` | `vec<int>` + `tostring` per iteration | `vector<int>` + `to_string` | `Vec<i64>` + `format!` | Deliberately churn-y |
| `allocstress` | allocator stress | — | — | Leash-only source |
| `fib` | recursive calls | recursive calls | recursive calls | O3/O4 Leash clones the recursion for LTO inlining |
| `fp_math` | `pushb` | `vector<double> v(100000)` | `collect()` | All sized |
| `hash_lookup` | `h.push` | `unordered_map<string,int>` | `HashMap<String,i64>` | Unavoidable per-key allocations |
| `matrix_mul` | `pushb` | `vector<int> a(n*n)` | `vec![0i64; n*n]` | All sized; Rust payload is 64-bit |
| `matrix_transpose` | `pushb` | sized vectors | `vec!` | Transpose copy |
| `mem_copy` | `extendv` | `dst.reserve(src.size())` | `extend_from_slice` | All linear; Rust `i64` doubles data |
| `pi` | compute loop | compute loop | compute loop | Compute-bound, little allocation |
| `primes` | `vec<char>` (1 B/bool) | `vector<bool>` (1 bit/bool) | `vec![bool]` (1 B/bool) | C++ packs bits |
| `sort_int` | `pushb` | `v.reserve(n)` | `with_capacity(n)` | All reserved |
| `sort_string` | `pushb` + hand quicksort | `sort` (introsort) | `sort` (pdqsort) | Heap strings; sorters differ; Rust uses wrapping LCG so O0 matches |
| `string_concat` | `append` | `std::string` | `String` | All growing, no reserve (intentional) |
| `string_reverse` | `append` | `std::string` no reserve | `String` no reserve | Both grow; Leash can `append_char` |
| `string_search` | substring search | `std::string::find` | `str::find` | Same algorithm class |
| `struct_pack` | manual quicksort, `vec<Node>` | manual quicksort, `vector<Node>` | manual quicksort, `Vec<Node>` | Field offsets exercised under mutation |
| `vec_sort_float` | manual quicksort | manual quicksort | manual quicksort | Same pivot logic |
| `vec_stress` | `pushb` (no reserve API) | `v.reserve(200000)` | `Vec::with_capacity(200000)` | All pre-sized; Rust `i64` doubles bytes |

`std::vector` is 24 bytes (`start/finish/cap` in libstdc++); `LeashVec` is
32 bytes (`data/size/cap` plus `i32 elem_size`, `i8 scan`, padding). The
8-byte header difference is noise on 100 KB+ payloads. The material
differences are growth policy, allocator (16 KB slabs + 16-byte cell header
and size-class rounding versus `malloc` exact sizing) and GC/arena retention.

## Memory modes

Leash defaults to the scoped arena; `LEASH_BENCH_ARENA=1` makes that explicit
and produces the same build as the default. `LEASH_BENCH_GC=1` selects
`--gc` instead. Historical GC-vs-arena numbers (1.9.0 interleaved suite, 15
runs at O2) reported a 1.12× aggregate arena speedup and no RSS losses;
`alloc_churn_loop` and `allocstress` were 3–4× faster. Those numbers are
historical, environment-sensitive, and not part of the 2.4.6 dataset.

## Why O4 is `-O2` + LTO + native (not `-O1`)

Leash IR contains no `nuw`/`nsw` and no `fast`/`nnan`/`nsz`; LLVM adds `nsw`
itself at O1+. The current compiler (`compiler/driver.lsh`) assigns:

- O0 → `-O0`, O1 → `-O1`, O2 → `-O2`
- O3 → `-O2 -flto=thin -fno-plt` on native targets, plus recursive-call
  cloning at depth 4; runtime objects built at `-O3 -flto=thin`
- O4 → O3 plus `-march=native -mtune=native` and a deeper clone chain
  (depth 8); `-funroll-loops` only for FP-heavy IR (`fp_ops > 64`)
- cross targets use plain `-O2` (no LTO or unrolling)

Earlier releases (1.7.0 era) pinned O2/O3/O4 to `-O1` because clang's stock
`-O2` regressed call-heavy IR; the recursive-call clone chains now let LLVM
inline those functions, so the monotonic `-O2`-based scale is a win again.
The fib example is instructive: GCC C++ improves from O1 414 ms to O2
157 ms, Rust (also LLVM) regresses from O1 223 ms to O2 255 ms, and Leash
O2 (310 ms) is slower than O1 (261 ms) until O3/O4 cloning brings it to
~6.6 ms. Cross-target programs deliberately skip LTO/unrolling.

## Peak RSS methodology

Python `os.wait4` reports the child's `ru_maxrss`, floored at the
interpreter's high-water mark (~13 MB) because the child inherits it across
`fork` before `exec`. The harness instead uses GNU `time -v` (tiny C parent)
for the true child peak. RSS is flat across O0–O4 for every language; the
level is a run-time, not a memory, knob. Hello-world baselines measured on
the reference host were roughly C 1.3 MB / Leash 1.6 MB / Rust 1.9 MB /
C++ (iostream) 3.2 MB; task peaks are dominated by payload plus allocator
slack, not by the baseline.

## Historical notes

The 1.7.0 changelog entry describing O4 as `-O1 + LTO/native` is accurate
for that release only; it was superseded by the monotonic `-O2`-based scale
in later releases. Likewise the per-task O1/O2/O3 numbers previously quoted
in this README came from a 1.7.0-era `results_memory.json` and must not be
read as current measurements; use the 2.4.6 tables in
[`docs/benchmarks.html`](../docs/benchmarks.html).
