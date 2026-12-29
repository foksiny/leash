---
name: leash
description: Write, debug, organize, optimize, and verify code in the Leash programming language (.lsh). Use whenever creating, editing, compiling, benchmarking, or reviewing Leash files, projects (config.lshc), or bindings, or when learning Leash syntax and diagnostics via `leash guide`.
---

# Leash Programming Language Skill (v2.5.0)

Use this skill when writing or reviewing Leash (`.lsh`) code (targeting Leash **2.5.0**). Leash is a strongly typed, self-hosted language that compiles to native code via LLVM (and optionally JVM). The default native memory model is a **scoped bump arena** with a strict compile-time lifetime audit (`--gc` opts into mark-and-sweep; `--autofree` and `-ngc` are also supported).

## 1. Learn and Verify Directly from the Compiler

Always ask the installed compiler when unsure about syntax, types, or flags:

```bash
leash guide --list           # list built-in guide topics
leash guide <topic|search>   # start, types, functions, control, strings, collections, structs, errors, cli
leash check file.lsh         # fast static type-check + arena lifetime audit (no binary emitted)
leash check file.lsh -agck   # aggressive safety audit (--aggresive-checker / -agck; flags go after the file)
leash run file.lsh           # compile and run (default: scoped arena, -O2)
leash compile file.lsh -O4 to out
leash help compile           # verify supported flags
```

Read compiler diagnostics closely — errors include `why:`, `help:`, `example:`, and Levenshtein `"Did you mean '...'?"` suggestions. Fix the **first** error reported before chasing later ones.

## 2. Core Syntax (Do Not Guess C/Rust/Python Syntax)

- **Functions:** `fnc name(x int, y string) : int { return x; }` (note: `name type` or `name: type` both parse; prefer the repo's dominant style and stick to one).
- **Variables:**
  - Typed: `x: int = 10;`
  - Inferred: `x := 10;`
  - Immutable: `limit: imut int = 100;` (prevents accidental reassignment; `imut` modifies the type).
  - Semicolons are optional at line ends, but required inside `for` headers and struct fields.
- **Control flow:** `if cond { } also cond2 { } else { }`, `unless cond { } alsou cond2 { }`, `while cond { }`, `for i: int = 0; i < n; i = i + 1 { }`, `loop { stop; }`, `foreach i, v in<vector> xs { }`, `switch x { case 1: { } default: { } }`. Use `stop` (break) and `skip` or `continue`.
- **Types:** `int`, `uint`, `float`, `bool`, `char`, `string`, `void`, sized `int<8>`..`int<512>` / `uint<8>`..`uint<512>`, `vec<T>` (dynamic array), `hash<K, V>`, `matrix<T>`, fixed `T[N]`, `future<T>`, `*T`. Prefix any type with `!` (e.g., `!int`, `!string`, `!Point`) — or use `nonil<&T>`, `nonil<*T>`, or `nonil<pointer<T>>` for smart/raw pointers — to make it **non-nil** (forbids `nil` at both compile time and runtime); types without `!`/`nonil<...>` may hold `nil`.
- **Custom types:**
  - Struct (value): `def Point : struct { x: int; y: int; }`
  - Class (reference): `def Counter : class { pub n: int = 0; pub fnc inc() : void { this.n = this.n + 1; } }`
  - Enum: `def Color : enum { RED, GREEN, BLUE }` (access with `Color::RED`).
  - Union: `def Val : union { i: int; s: string; }` (box with `tounion(Val, x)`).
  - Restricted literal type: `def Status : type "ok", "error", nil;`
  - Type alias: `def Id : type int<64>;`
  - Generic template: `def T : template;` then `def Box : class<T> { pub v: T; }` or `fnc id<T>(x T) : T { return x; }`.
- **Strings & chars:**
  - Double quotes interpolate `{expr}` (escape literal braces as `\{` / `\}` — critical for regexes and JSON!).
  - Single quotes are `char` literals (`'a'`, `'\n'`, `'{'`).
  - Use `s.bsize` for O(1) UTF-8 byte length; `s.size` is character count.
- **Modules & projects:** `use module::Item;` or `use module::*;` (with optional `alias`). Run `leash init`, `leash build`, `leash run` with `config.lshc`, and pass extra module directories with `-oi <dir>` / `--other-imports <dir>`.
- **Error handling:** `error MyErr;` + `throw MyErr("msg");` inside `works { ... } otherwise { ... }`. Cleanup with `defer ...;`.
- **Concurrency:** `worker fnc job(arg int) : void { ... }` + `spawn job(42);` (check `thisworker.interrupted`); `async fnc fetch() : int { ... }` + `await fetch()`; `shared` (one writer, many readers) and `fusion` (atomic multi-writer).

## 3. Organization & Readability

1. **One responsibility per file and function.** Put data definitions (`def ... : struct/class/enum`) near the top, pure helpers in the middle, `main()` last.
2. **Use `imut` by default** for bindings that shouldn't change, and declare restricted literal types (`def Mode : type "read", "write";`) for small finite states instead of magic strings.
3. **Keep functions short and flat.** Prefer early `return;` guards over deeply nested `if`/`else` blocks.
4. **Match parameter and return types explicitly** on public functions so callers (and the LSP) get clear signatures and type errors surface at the boundary.
5. **Structure multi-file projects** with `config.lshc`, a `src/` or module layout imported via `use`, and focused test files verified by `leash check`.

## 4. Safety Best Practices

- **Never bypass checks by default.** Avoid `unsafe` and `nogc` unless wrapping a measured, proven-safe low-level boundary (e.g., `@from` C FFI). Keep `unsafe` blocks as small as possible.
- **Use `scast(TargetType, value)`** whenever converting between widths, signed/unsigned, float→int, or string→int where silent truncation, sign wrap, NaN, or malformed text would be a bug (`scast` aborts safely on lossy conversions).
- **Check bounds and emptiness before indexing or popping:** check `v.size > 0` before `v.popb()`/`v.popf()`, and ensure indices stay in `0..v.size-1` (negative indices wrap from `-v.size..-1`).
- **Guard division and modulo** (`if d != 0 { ... }`), and watch signed `MIN / -1` overflow on fixed-width signed ints.
- **Respect scoped arena lifetimes:**
  - Return values by value instead of storing addresses of frame-locals into outer/global slots.
  - Prefer owned values/containers over raw pointers across functions or `spawn`.
  - Only fall back to `--gc` if a subsystem truly requires cyclic or highly dynamic cross-frame raw-pointer ownership that the lifetime audit rejects.
- **Quote shell arguments** when calling `exec(...)` with any dynamic path or string — never interpolate untrusted text directly into a shell command.
- **Always check fallible builtins for `nil`:** `getint()`, `getfloat()`, `getstruct()`, `get()` (on EOF), `File.open()`, and `getenv()` return `nil` on error/invalid input instead of a silent `0` or `""`. Guard them immediately with `if val == nil { ... }` before arithmetic, indexing, or field access.
- **Use `!Type` for invariants that must never be `nil`** (e.g., `count: !int = 0;`, `name: !string = "Ada";`).
- **Run `leash check <file.lsh> -agck`** (`--aggresive-checker`) before shipping to catch unchecked fallible calls, unchecked `popb`/`popf`, unguarded divisions/indices, `toint`/`tofloat` casts, dynamic `exec()`, and `unsafe`/`nogc` functions.
- **Avoid `nil` reaching `show(...)` or member dereferences**; check `x != nil` before use.

## 5. Performance & Optimization Playbook

1. **Measure first, optimize hot loops second.**
   - Use `-O2` (default) during normal builds, `-O3` for LTO + recursive-call unrolling, `-O4` for native tuning (`-march=native -mtune=native` + `nounwind` + no unwind tables), `-Os`/`-Oz` for smallest binaries (~25–28% smaller than baseline).
2. **Use `s.bsize` (O(1)) instead of `strlen`/character scanning** in byte loops and index bounds.
3. **Keep hot loops hoist-friendly (arena mode):**
   - Avoid user function calls, `&` address-taking, vector reassignment, or `clear()` inside inner numerical/array loops so the compiler can hoist vector container handles, `data`, and `size` into registers and LLVM can vectorize them.
   - Do not mix `pushb` into the same tight loop as read-heavy loops over another vector if you want `data`/`size` hoisted.
4. **Keep short-lived temporary allocations private to a loop body.** If a loop declares a temporary `vec`/`string` that is never referenced outside the loop, the arena can checkpoint and reclaim it every iteration, keeping peak RSS flat.
5. **Pre-size or batch container writes:** use `extendv`/`inserta` for bulk appends instead of element-by-element loops when copying slices/vectors.
6. **Avoid needless string concatenation in tight loops:** accumulate in a buffer or pass multiple arguments directly to `show(a, b, c)` (which avoids intermediate concatenated strings).
7. **Prefer POD structs in `vec<Struct>`:** structs without heap fields are stored inline in vector memory without pointer indirection.
8. **Use positive decimal literal divisors** where possible (e.g., `/ 2`, `% 1009`) — the compiler elides unreachable runtime division traps for provably safe positive constants.

## 6. Quick Workflow & Common Pitfalls

For non-trivial changes, run this loop:
1. Write/update `.lsh` file(s).
2. `leash check <file.lsh>` (fix errors/warnings, especially `E_ARENA_LIFETIME`).
3. `leash run <file.lsh>` and verify output/exit code.
4. If optimizing, compile with `-O4` (or `-Oz` for size) and measure wall time, CPU, peak RSS, and binary size.

For deeper syntax and API lookups, read [references/cheatsheet.md](references/cheatsheet.md) or run `leash guide <topic>`.
