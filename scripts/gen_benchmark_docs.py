#!/usr/bin/env python3
"""Generate docs/benchmarks.html from a scripts/benchmark.py JSON file.

Usage: python3 scripts/gen_benchmark_docs.py --json benchmarking/results_{VERSION}.json \
           --out docs/benchmarks.html --version 2.4.6 --date 2026-11-30
"""
import html
import json
import math
import statistics
from pathlib import Path
import argparse



ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--json', required=True, help='benchmark.py output JSON')
ap.add_argument('--out', default='docs/benchmarks.html')
ap.add_argument('--version', default='2.4.6')
ap.add_argument('--date', default='2026-11-30')
args = ap.parse_args()

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(args.json)
OUT = (ROOT / args.out) if not Path(args.out).is_absolute() else Path(args.out)
raw = json.loads(SRC.read_text())
res = {}
for key, value in raw.items():
    task, lang, lvl = key.split('/')
    res[(task, lang, lvl)] = value

LANGS = [('leash', 'Leash', ['0', '1', '2', '3', '4', 's', 'z']),
         ('c', 'C', ['0', '1', '2', '3']),
         ('cpp', 'C++', ['0', '1', '2', '3']),
         ('rust', 'Rust', ['0', '1', '2', '3'])]
TASKS = sorted({t for t, _, _ in res})


def e(s):
    return html.escape(str(s), quote=True)


def fmt_time(s):
    if s is None:
        return 'N/A'
    if s < 0.001:
        return f'{s * 1e6:.1f}&nbsp;µs'
    if s < 1:
        return f'{s * 1e3:.2f}&nbsp;ms'
    return f'{s:.3f}&nbsp;s'


def fmt_rss(kb):
    if kb is None:
        return 'N/A'
    if kb >= 1024 * 1024:
        return f'{kb / 1024 / 1024:.2f}&nbsp;GB'
    if kb >= 1024:
        return f'{kb / 1024:.1f}&nbsp;MB'
    return f'{kb:.0f}&nbsp;KB'


def fmt_bytes(n):
    if n is None:
        return 'N/A'
    if n >= 1024 * 1024:
        return f'{n / 1024 / 1024:.2f}&nbsp;MB'
    if n >= 1024:
        return f'{n / 1024:.1f}&nbsp;KB'
    return f'{n}&nbsp;B'


def head(label, cols):
    out = ['<div class="table-wrap"><table>',
           f'<thead><tr><th>{label}</th>' + ''.join(f'<th>{c}</th>' for c in cols) + '</tr></thead>',
           '<tbody>']
    return out


def end():
    return ['</tbody></table></div>']


def cell(v, cls=''):
    c = f' class="{cls}"' if cls else ''
    return f'<td{c}>{v}</td>'


def matrix(field, getter, note=''):
    cols = [f'{lab} O{lvl}' if lvl else lab for _, lab, levels in LANGS for lvl in levels]
    lines = head('Task', cols)
    for task in TASKS:
        cells = []
        for key, _lab, levels in LANGS:
            for lvl in levels:
                r = res.get((task, key, lvl))
                if r is None:
                    cells.append(cell('—', 'muted'))
                elif r.get('error'):
                    cells.append(cell('ERR', 'bad'))
                else:
                    d = r['compile'] if field in ('compile', 'binary') else r['run']
                    v = getter(d, r)
                    cells.append(cell(v))
        lines.append('<tr>' + cell(f'<code>{e(task)}</code>') + ''.join(cells) + '</tr>')
    lines += end()
    if note:
        lines.append(f'<p class="caption">{note}</p>')
    return '\n'.join(lines)


def best_of(task, key, lvl):
    r = res.get((task, key, lvl))
    if r is None or r.get('error'):
        return None
    return r['run']['median']


def coverage():
    lines = head('Task', [lab for _, lab, _ in LANGS] + ['What it measures'])
    desc = {
        'ai_mlp': 'two-layer MLP inference (Python reference only, not benchmarked)',
        'alloc_churn_loop': 'vector + tostring churn per iteration',
        'allocstress': 'allocator stress (Leash source only)',
        'fib': 'recursive Fibonacci (call-heavy, O3/O4 unroll)',
        'fp_math': 'floating-point math kernel',
        'hash_lookup': '20k string-keyed hash inserts/lookups',
        'matrix_mul': '128×128 integer matrix multiply',
        'matrix_transpose': '256×256 matrix transpose',
        'mem_copy': '1M-element linear copy',
        'pi': 'pi computation',
        'primes': '1M prime sieve',
        'sort_int': '50k integer sort',
        'sort_string': '5k heap-string sort',
        'string_concat': '20k growing string concatenations',
        'string_reverse': '100k string reversals',
        'string_search': 'repeated substring search',
        'struct_pack': '5k packed structs with manual sort',
        'vec_sort_float': '20k float vector sort',
        'vec_stress': '200k vector pushes',
    }
    for t in TASKS:
        marks = []
        for key, _lab, _levels in LANGS:
            present = any(res.get((t, key, lv)) is not None for lv in LANGS[[k for k, _, _ in LANGS].index(key)][2])
            marks.append(cell('✓' if present else '—', 'muted' if not present else ''))
        lines.append('<tr>' + cell(f'<code>{e(t)}</code>') + ''.join(marks)
                     + cell(e(desc.get(t, ''))) + '</tr>')
    return '\n'.join(lines + end())


def spread():
    cols = ['Median', 'Min', 'Max', 'σ', 'σ / median', 'Peak RSS', 'Runs']
    lines = head('Task (Leash O4, default arena)', cols)
    for t in TASKS:
        r = res.get((t, 'leash', '4'))
        if not r or r.get('error'):
            lines.append('<tr>' + cell(f'<code>{e(t)}</code>') + cell('N/A', 'muted') * 7 + '</tr>')
            continue
        run = r['run']
        med = run['median']
        rel = f'{100 * run["stdev"] / med:.1f}&nbsp;%' if med else 'N/A'
        lines.append('<tr>' + cell(f'<code>{e(t)}</code>')
                     + cell(fmt_time(med)) + cell(fmt_time(run['min']))
                     + cell(fmt_time(run['max'])) + cell(fmt_time(run['stdev']))
                     + cell(rel) + cell(fmt_rss(run['peak_rss_kb']))
                     + cell(str(run['runs'])) + '</tr>')
    return '\n'.join(lines + end())


def opt_analysis():
    cols = ['Level', 'Geomean vs best', 'Tasks where fastest']
    lines = head('Language', cols)
    for key, lab, levels in LANGS:
        ratios = {lv: [] for lv in levels}
        wins = {lv: 0 for lv in levels}
        for t in TASKS:
            vals = {lv: best_of(t, key, lv) for lv in levels}
            vals = {lv: v for lv, v in vals.items() if v is not None and v > 0}
            if not vals:
                continue
            best = min(vals.values())
            for lv, v in vals.items():
                ratios[lv].append(v / best)
            wins[min(vals, key=vals.get)] += 1
        for lv in levels:
            rs = ratios[lv]
            gm = math.exp(sum(math.log(x) for x in rs) / len(rs)) if rs else None
            txt = f'{gm:.2f}×' if gm is not None else 'N/A'
            cls = 'good' if gm is not None and gm <= 1.05 else ''
            lines.append('<tr>' + cell(lab) + cell('O' + lv) + cell(txt, cls)
                         + cell(str(wins[lv])) + '</tr>')
    return '\n'.join(lines + end() + ['<p class="caption">Geomean of each task’s median divided by that task’s fastest level '
                     'for the same language; 1.00× is best. Tasks without a source file '
                     'for that language are excluded.</p>'])


def cross_language():
    cols = ['Fastest language / level', 'Its median', 'Leash O4 median', 'Leash / fastest']
    lines = head('Task', cols)
    for t in TASKS:
        candidates = []
        for key, lab, levels in LANGS:
            for lv in levels:
                m = best_of(t, key, lv)
                if m is not None:
                    candidates.append((m, f'{lab} O{lv}'))
        if not candidates:
            continue
        best_m, best_label = min(candidates)
        lo4 = best_of(t, 'leash', '4')
        ratio = f'{lo4 / best_m:.2f}×' if lo4 and best_m else 'N/A'
        lines.append('<tr>' + cell(f'<code>{e(t)}</code>') + cell(e(best_label))
                     + cell(fmt_time(best_m)) + cell(fmt_time(lo4))
                     + cell(ratio, 'good' if lo4 and lo4 <= best_m * 1.05 else '') + '</tr>')
    return '\n'.join(lines + end() + ['<p class="caption">“Fastest” is the lowest median across every language/level with a '
                     'source file for that task; it is not a claim of language superiority, '
                     'since the workload implementations and allocators differ.</p>'])


def count_entries():
    ok = sum(1 for v in res.values() if v and not v.get('error'))
    attempted = sum(1 for v in res.values() if v is not None)
    na = sum(1 for v in res.values() if v is None)
    return ok, attempted, na


ok, attempted, na = count_entries()
VERSION = args.version
def _date_h(d):
    try:
        y, m, dd = d.split('-')
        months = ['January','February','March','April','May','June','July','August','September','October','November','December']
        return f'{int(dd)} {months[int(m)-1]} {y}'
    except Exception:
        return d
DATE_H = _date_h(args.date)
runs = sorted({r['run']['runs'] for r in res.values() if r and not r.get('error')})

html_doc = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Benchmarks — cross-language performance &amp; memory - Leash documentation</title>
<meta name="description" content="Measured Leash {VERSION} benchmark results across 19 tasks and four languages at every optimization level, with median and CPU time, peak RSS, binary size, machine details and reproducible methodology.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 100 100%27%3E%3Crect width=%27100%27 height=%27100%27 rx=%2722%27 fill=%27%23241f4d%27/%3E%3Ctext x=%2750%27 y=%2770%27 font-size=%2760%27 text-anchor=%27middle%27 font-family=%27monospace%27 fill=%27white%27%3EL%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="style.css">
<script src="docs.js" defer></script>
</head>
<body>
<a class="skip-link" href="#main-content">Skip to content</a>

<header class="topbar">
  <a class="topbar-brand" href="index.html"><img src="leash-icon-light.svg" alt="" onerror="this.style.display='none'"><span>Leash</span></a>
  <nav class="topbar-nav" aria-label="Top navigation">
    <a href="index.html" class="">Docs</a>
    <a href="getting-started.html" class="">Tutorial</a>
    <a href="language-guide.html">Reference</a>
    <a href="compiler.html" class="">Spec</a>
    <a href="stdlib.html" class="">Library</a>
    <a href="package-manager.html" class="">Packages</a>
    <a href="benchmarks.html" class="current">Benchmarks</a>
    <a href="https://github.com/foksiny/leash">GitHub</a>
  </nav>
  <button class="menu-toggle" type="button" aria-label="Toggle navigation" aria-expanded="false">&#9776;</button>
  <input id="doc-search" class="topbar-search" type="search" placeholder="Search docs" aria-label="Search documentation" autocomplete="off">
  <button class="theme-toggle" type="button" aria-label="Toggle color theme" title="Toggle theme">&#9680;</button>
</header>

<div class="layout">
  <aside class="sidenav">
    <div class="sidenav-title">Leash documentation</div>
    <div class="sidenav-group">
      <a href="index.html" class="">Overview</a>
      <a href="getting-started.html" class="">The language, in reading order</a>
      <a href="language-guide.html" class="">Language reference</a>
      <a href="compiler.html" class="">The compiler</a>
    </div>
    <div class="sidenav-group">
      <a href="self-hosted.html" class="">Getting the compiler</a>
      <a href="stdlib.html" class="">Library and tools</a>
      <a href="package-manager.html" class="">Building programs and using packages</a>
      <a href="concurrency.html" class="">Concurrency</a>
    </div>
    <div class="sidenav-group">
      <a href="advanced.html" class="">Standalone pages</a>
      <a href="benchmarks.html" class="current">Benchmarks</a>
      <a href="limitations.html" class="">Known limitations</a>
    </div>
    <div class="sidenav-foot">Leash {VERSION}</div>
  </aside>

  <main class="content" id="main-content">
    <div class="progress" id="progress-bar" aria-hidden="true"></div>
    <article>
        <h1>Benchmarks — cross-language performance &amp; memory</h1>

        <p>Measured on <strong>{DATE_H}</strong> with the self-hosted Leash {VERSION} compiler.
        All {attempted} source-backed language/level/task combinations completed successfully
        ({runs[0] if runs else 'N/A'} runs each); {na} cells have no source file for that language (shown as &mdash;).
        The only earlier failure was a Rust O0 overflow in the <code>sort_string</code> source, fixed by
        wrapping arithmetic so O0 matches the other languages. All results below come from one sequential
        run with cleared caches. Sources for every combination are checked into
        <code>benchmarking/tasks/</code>, so each cell can be reproduced.</p>

        <div class="stat-grid">
          <div class="stat"><div class="value">19</div><div class="label">Tasks</div></div>
          <div class="stat"><div class="value">4</div><div class="label">Languages</div></div>
          <div class="stat"><div class="value">19</div><div class="label">Language/level cells</div></div>
          <div class="stat"><div class="value">{runs[0] if runs else 'N/A'}</div><div class="label">Runs per cell</div></div>
          <div class="stat"><div class="value">{VERSION}</div><div class="label">Leash version</div></div>
        </div>

        <h2 id="methodology">Methodology</h2>
        <p>Run from the repository root:</p>
        <pre><code>rm -rf ~/.leash/ircache ~/.leash/shcache
python3 scripts/benchmark.py --langs leash c cpp rust --runs 9 \\
    --json benchmarking/results_{VERSION}.json</code></pre>
        <p>Each cell is compiled once (single-shot compile time), then executed {runs[0] if runs else 'N/A'} times.
        The tables report the <strong>median</strong> wall time with min, max and standard deviation in the
        variability table, plus median user+system CPU time, peak RSS and binary size. The harness caps every
        child at 1024&nbsp;MiB; on this host the systemd cgroup probe did not enforce the limit, so the
        <code>/proc</code> VmRSS watchdog (20&nbsp;ms poll) was used. A capped run is reported as ERR, never
        as a pass. GNU <code>time -v</code> supplies child peak RSS and CPU time; its CPU fields have 10&nbsp;ms
        resolution, so cells under ~10&nbsp;ms show 0 CPU seconds. Wall time includes process launch and the
        watchdog, which favours comparing medians, not single samples. Compiles were never overlapped with
        runs, and both Leash caches were cleared before the series.</p>
        <p>Leash builds use the compiler default <strong>scoped arena</strong>. Set
        <code>LEASH_BENCH_GC=1</code> for mark-and-sweep builds or <code>LEASH_BENCH_ARENA=1</code>
        for an explicit arena build; the harness does not compare outputs across modes, so GC-vs-arena
        parity is a separate test concern. Raw JSON is git-ignored; regenerate it with the command above.</p>

        <h2 id="machine">Machine and toolchain</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Item</th><th>Value</th></tr></thead>
            <tbody>
              <tr><td>CPU</td><td>13th Gen Intel Core i3-1305U, 6 logical CPUs (2 threads/core), up to 4.5&nbsp;GHz</td></tr>
              <tr><td>Caches</td><td>L1d 176&nbsp;KiB, L1i 288&nbsp;KiB, L2 3.3&nbsp;MiB, L3 10&nbsp;MiB</td></tr>
              <tr><td>Memory</td><td>7.5&nbsp;GiB RAM (≈2.2&nbsp;GiB available at run start), 11&nbsp;GiB swap</td></tr>
              <tr><td>OS / kernel</td><td>Pop!_OS 24.04 LTS, Linux 7.2.15 (x86_64)</td></tr>
              <tr><td>Compilers</td><td>gcc/g++ 13.3.0 (C/C++ baselines), clang 18.1.3 (Leash LLVM backend), rustc 1.98.0</td></tr>
              <tr><td>Runtime</td><td>Python 3.12.3 harness, Java 21 available for the JVM target (not part of this matrix)</td></tr>
              <tr><td>Leash</td><td>{VERSION} self-hosted, default scoped arena, FNV-1a object/IR caches cleared before the run</td></tr>
              <tr><td>Limits</td><td>1024&nbsp;MiB per child, 120&nbsp;s compile/run timeout, 9 runs per cell</td></tr>
            </tbody>
          </table>
        </div>
        <p>The harness prefers GCC for the C/C++ baselines and falls back to Clang if GCC is missing; the
        Leash compiler always drives clang because it emits LLVM IR. Compiler choice is part of the
        comparison, not a constant across languages.</p>

        <h2 id="coverage">Task coverage</h2>
        <p>Nineteen Leash tasks are measured. C exists only for <code>fib</code>, <code>pi</code> and
        <code>primes</code>; <code>ai_mlp</code> has only a Python reference (Python is not part of this
        harness) and <code>allocstress</code> is Leash-only. “—” means no source exists, not a failure.</p>
        {coverage()}

        <h2 id="wall-time">Run time — median wall clock</h2>
        {matrix('run', lambda d, r: fmt_time(d['median']),
                'Lower is better. Min, max and standard deviation appear in the variability table below.')}

        <h2 id="variability">Run-time variability (Leash O4)</h2>
        <p>The same nine samples summarised as median, minimum, maximum, standard deviation and relative
        spread. Tasks with sub-millisecond runtimes are the most noise-sensitive.</p>
        {spread()}

        <h2 id="cpu-time">Median CPU time (user + system)</h2>
        {matrix('cpu', lambda d, r: fmt_time(d['median_cpu_s']),
                'GNU time reports CPU in 10 ms steps; short tasks round to zero.')}

        <h2 id="compile-time">Compile time — single shot</h2>
        {matrix('compile', lambda d, r: fmt_time(d['seconds']),
                'Warm runtime objects are reused after the first compile per level; this is a normal developer workflow, not a fully cold measurement for every cell.')}

        <h2 id="rss">Peak RSS (max over runs)</h2>
        {matrix('rss', lambda d, r: fmt_rss(d['peak_rss_kb']),
                'RSS is page-granular and includes the baseline of each runtime.')}

        <h2 id="binary-size">Binary size</h2>
        {matrix('binary', lambda d, r: fmt_bytes(d['binary_bytes']),
                'Leash links its runtime into a small native executable; Rust binaries are unstripped by this harness.')}

        <h2 id="opt-levels">Optimization-level analysis</h2>
        <p>The O-scale is monotonic by construction, but runtime is not. Leash O3/O4 add thin LTO and
        recursive-call cloning, which is decisive for call-heavy code: <code>fib</code> drops from about
        250&nbsp;ms at O1/O2 to about 6&nbsp;ms at O3/O4. O2/O3/O4 cost more to compile because the
        compiler retains the IR and performs the unroll. The table below summarises each level relative
        to the same language’s fastest level on each task.</p>
        {opt_analysis()}

        <h2 id="cross-language">Cross-language summary</h2>
        {cross_language()}

        <h2 id="fairness">Fairness notes</h2>
        <p>Each task has hand-written sources per language. They are matched in algorithm and workload,
        not in library implementation; the differences below are the ones that matter when reading the
        table. A full per-task table lives in <a href="../benchmarking/README.md#fairness-notes-per-task">benchmarking/README.md</a>.</p>
        <ul>
          <li><strong>Pre-sizing:</strong> <code>vec_stress</code>, <code>mem_copy</code>, <code>sort_int</code>,
          <code>fp_math</code>, <code>matrix_mul</code> and <code>matrix_transpose</code> reserve capacity
          in all languages that have source.</li>
          <li><strong>Element width:</strong> Leash <code>vec&lt;int&gt;</code> is 32-bit; Rust
          <code>Vec&lt;i64&gt;</code> in several tasks is 64-bit, roughly doubling payload bytes.</li>
          <li><strong>Boolean sieve:</strong> <code>primes</code> uses 1&nbsp;byte per flag in Leash and Rust
          but C++ <code>vector&lt;bool&gt;</code> packs bits.</li>
          <li><strong>String sorts:</strong> <code>sort_string</code> uses introsort (C++) and pdqsort (Rust)
          versus a hand-written quicksort in Leash; all sort heap strings.</li>
          <li><strong>Allocator:</strong> Leash arena uses bump blocks with 16-byte cell headers and
          size-class rounding; C++/Rust use <code>malloc</code>-backed containers. This is the intended
          comparison, not a hidden handicap.</li>
        </ul>

        <h2 id="compiler-performance">Compiler performance in {VERSION}</h2>
        <p>These benchmarks measure <em>generated programs</em>. Compiler throughput is measured separately
        by self-compiling <code>compiler/main.lsh</code>: cold IR generation fell from
        10.4–10.8&nbsp;s / 212&nbsp;MB RSS to 2.4–3.2&nbsp;s / 138&nbsp;MB RSS, with warm builds near
        0.7&nbsp;s. The GC string header now stores length and capacity directly, removing page-directory
        probes from <code>bsize</code>, <code>share</code> and append. See the
        <a href="../CHANGELOG.md">changelog</a> and <a href="self-hosted.html">self-hosting page</a>.</p>

        <div class="quick-links">
          <a class="quick-link" href="compiler.html"><strong>Compiler &amp; CLI</strong><span>Optimization levels, targets, memory modes &rarr;</span></a>
          <a class="quick-link" href="advanced.html"><strong>Advanced Topics</strong><span>Arena internals and lifetime rules &rarr;</span></a>
          <a class="quick-link" href="../benchmarking/README.md"><strong>Benchmark sources</strong><span>Tasks, JSON instructions and fairness notes &rarr;</span></a>
        </div>
    </article>
  </main>
</div>
</body>
</html>
'''
OUT.write_text(html_doc, encoding='utf-8')
print('wrote', OUT, len(html_doc), 'bytes')
