# Leash Quick Cheatsheet

## Common Mistakes & Fixes

| Mistake | Fix |
|---|---|
| `let x = 1;` or `var x = 1;` | `x := 1;` or `x: int = 1;` (no `let`/`var` keywords) |
| `break;` / `next;` | `stop;` / `skip;` (or `continue;`) |
| `else if cond { }` | `also cond { }` |
| `"\d{2,4}"` in a string | `"\\d\{2,4\}"` (escape `{` and `}` so Leash does not interpolate) |
| `x: string = 'a';` | Single quotes are `char`; use `"a"` for `string` |
| `x: int = 3.14;` | Cast explicitly: `toint(int, 3.14)` or `scast(int, 3.14)` |
| Returning `&local` pointer | Return the value directly (or store in a typed container) |
| Indexing an empty `vec` or calling `popb()` unchecked | Guard with `if v.size > 0` and keep index in `0..v.size-1` |
| Mutating an `imut` variable | Remove `imut` only if mutation is intentional, or bind a new variable |
| Calling `strlen(s)` in a loop | Use `s.bsize` (O(1)) |

## Built-in Containers & Methods

- **`vec<T>`:** `pushb(x)`, `popb()`, `pushf(x)`, `popf()`, `get(i)`, `set(i, x)`, `insert(i, x)`, `insertv(i, other)`, `inserta(i, arr)`, `extend(arr)`, `extendv(other)`, `remove(i)`, `clear()`, `isin(x)`, `.size`.
- **`hash<K, V>`:** `push(k, v)`, `get(k)`, `h[k]`, `getKey(v)`, `keys()`, `values()`, `delete(k)`, `clear()`, `isin(k)`, `.size`.
- **`string`:** `.size` (code points), `.bsize` (O(1) UTF-8 bytes), `start(n)`, `end(n)`, `replace(old, new)`, `cstr()`.
- **`File`:** `File.open(path, mode)`, `read()`, `readln()`, `readb()`, `readlnb()`, `write(s)`, `writeb(b)`, `rewind()`, `rename(p)`, `replace(a, b)`, `replaceall(a, b)`, `delete()`, `close()`.

## Conversions & Safety Helpers

- `toint(val)` / `toint(int<64>, val)` — integer conversion.
- `tofloat(val)` / `tofloat(float, val)` — float conversion.
- `tostring(val)` — numeric to string.
- `scast(TargetType, val)` — checked cast; aborts on overflow, sign loss, fractional/NaN float-to-int, precision loss, or malformed strings.
- `typeof(expr_or_type)` / `sizeof(expr_or_type)` — compile-time type name string / byte size.
- `tounion(UnionType, val)` — box a value into a tagged union.
- `cstr(s)` / `lstr(ptr)` — convert between Leash `string` and C `char*`.
- `getint` / `getfloat` / `getstruct` / `get` (EOF) / `File.open` / `getenv` return `nil` on error or invalid input (never silent `0` or `""`).
- Prefix any type with `!` (`!int`, `!string`, `!Point`) — or use `nonil<&T>`, `nonil<*T>`, `nonil<pointer<T>>` for pointers — to forbid `nil` at compile time and runtime.

## CLI & Optimization Levels

| Flag | Purpose |
|---|---|
| `leash guide [topic\|search]` | Built-in language documentation (`--list` shows all topics) |
| `leash check <file>` | Type-check + arena lifetime audit (no binary emitted) |
| `leash check <file> -agck` | Aggressive checker (`--aggresive-checker`): warns on every unchecked unsafety with fix tips |
| `leash compile <file> to <out>` | Compile native binary (arena default; add `--gc` for mark-and-sweep) |
| `-O0` / `-O1` / `-O2` | Fast builds to standard optimized (`-O2` default) |
| `-O3` | Adds thin LTO + recursive-call unrolling |
| `-O4` | Adds `-march=native -mtune=native`, FP-density unrolling, no unwind tables |
| `-Os` / `-Oz` | Size-optimized native binaries with thin LTO and no unwind tables |
| `--emit-llvm` | Write generated LLVM IR (`.ll`) |
| `--target <tgt>` | `linux64`, `linux32`, `linux-arm`, `win64`, `macos`, `macos-arm`, `jvm` |
| `--static` | Static Linux link (uses musl when available) |
| `-oi <dir>` / `--other-imports <dir>` | Add import search path |
| `--verbose` / `-vb` | Print pipeline phases and clang commands |

## Memory Modes (Mutually Exclusive)

- *(default)* / `--arena` — scoped bump arena with escape snapshots, frame-exit verification (`LEASH_ARENA_VERIFY`), and strict lifetime audit (`E_ARENA_LIFETIME`).
- `--gc` — mark-and-sweep collector (useful for cyclic or raw-pointer-heavy FFI).
- `--autofree` / `-af` — `malloc` + automatic `free` at function exit.
- `--no-garbage-collector` / `-ngc` — manual memory management.

## Minimal Idiomatic Program

```leash
def Point : struct {
    x: int;
    y: int;
}

fnc dot(a Point, b Point) : int {
    return a.x * b.x + a.y * b.y;
}

fnc main() : void {
    p: imut Point = Point { x: 3, y: 4 };
    q: imut Point = Point { x: 1, y: 2 };
    show("dot=", dot(p, q), " type=", typeof(p));
}
```
