#!/usr/bin/env python3
"""Contracts for the cross-language benchmark harness (no real compiles).

The harness is a measurement tool: getting its bookkeeping wrong silently
corrupts published numbers. These tests cover the parts that can drift
without a full benchmark run — GNU time parsing, memory-mode flags and the
per-cell progress denominator.
"""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark  # noqa: E402


class _Ok:
    returncode = 0
    stdout = ""
    stderr = ""


class TestBenchmarkHarness(unittest.TestCase):
    def test_gnu_time_fields(self):
        sample = "\n".join([
            "User time (seconds): 0.12",
            "System time (seconds): 0.03",
            "Maximum resident set size (kbytes): 12345",
        ])
        rss, cpu = benchmark._gnu_time_fields(sample)
        self.assertEqual(rss, 12345)
        self.assertAlmostEqual(cpu, 0.15)
        self.assertEqual(benchmark._gnu_time_fields(""), (None, None))

    def test_leash_memory_mode_flags(self):
        task = ROOT / "benchmarking" / "tasks" / "fib.lsh"
        with mock.patch.object(benchmark, "_capped_run", return_value=_Ok()) as run:
            with mock.patch.dict(os.environ, {}, clear=True):
                benchmark._build_leash(task, "2", benchmark.BUILD_DIR)
                argv = run.call_args.args[0]
                self.assertNotIn("--gc", argv)
                self.assertNotIn("--arena", argv)
            with mock.patch.dict(os.environ, {"LEASH_BENCH_GC": "1"}, clear=True):
                benchmark._build_leash(task, "2", benchmark.BUILD_DIR)
                argv = run.call_args.args[0]
                self.assertIn("--gc", argv)
                self.assertNotIn("--arena", argv)
            with mock.patch.dict(os.environ, {"LEASH_BENCH_ARENA": "1"}, clear=True):
                benchmark._build_leash(task, "2", benchmark.BUILD_DIR)
                argv = run.call_args.args[0]
                self.assertIn("--arena", argv)
                self.assertNotIn("--gc", argv)

    def test_progress_denominator_counts_levels(self):
        # 2 tasks x (7 Leash + 4 C) levels = 22 cells, not 2 x 2 languages.
        tasks = ["fib", "pi"]
        langs = ["leash", "c"]
        total = sum(len(benchmark.LANGS[lang]["levels"]) for lang in langs) * len(tasks)
        self.assertEqual(total, 22)
        self.assertEqual(benchmark.LANGS["leash"]["levels"][-2:], ["s", "z"])


class TestBenchmarkReport(unittest.TestCase):
    def test_gen_benchmark_docs_from_json(self):
        import subprocess
        import tempfile

        row = {"error": None,
               "compile": {"seconds": 0.1, "binary_bytes": 2048},
               "run": {"mean": 0.01, "median": 0.01, "min": 0.009,
                       "max": 0.011, "stdev": 0.0005, "runs": 9,
                       "peak_rss_kb": 4096, "median_rss_kb": 4000,
                       "median_cpu_s": 0.01}}
        data = {f"fib/{lang}/{lv}": (row if lang == "leash" else None)
                for lang in ("leash", "c", "cpp", "rust")
                for lv in (["0", "1", "2", "3", "4", "s", "z"] if lang == "leash"
                           else ["0", "1", "2", "3"])}
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "in.json"
            src.write_text(json.dumps(data))
            out = Path(td) / "out.html"
            r = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "gen_benchmark_docs.py"),
                 "--json", str(src), "--out", str(out),
                 "--version", "9.9.9", "--date", "2026-01-02"],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            text = out.read_text(encoding="utf-8")
            self.assertEqual(text.count("<h1"), 1)
            self.assertIn('id="main-content"', text)
            self.assertIn("Leash 9.9.9", text)
            self.assertIn("2 January 2026", text)
            self.assertIn("Compiler performance in 9.9.9", text)
            # Leash has 7 levels; C/C++/Rust have 4 → 19 columns + task = 20.
            self.assertIn("<code>fib</code>", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
