#!/usr/bin/env python3
"""Regression tests for int/uint widths 128, 256 and 512."""
import os
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEASHC = os.path.join(ROOT, "bin", "leashc")


def _run(src, name, td, opt="-O4"):
    path = os.path.join(td, name + ".lsh")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    exe = os.path.join(td, name + "_bin")
    r = subprocess.run([LEASHC, "compile", path, opt, "to", exe], cwd=ROOT,
                       capture_output=True, text=True, errors="replace",
                       timeout=180)
    if r.returncode != 0:
        raise AssertionError(r.stdout + r.stderr)
    run = subprocess.run([exe], cwd=td, capture_output=True, text=True,
                         errors="replace", timeout=120)
    return run.stdout.strip(), r.stdout + r.stderr


class WideIntegers(unittest.TestCase):
    def _run_abort(self, src, td, tag):
        """Compile OK, run must abort with a runtime error; return output."""
        path = os.path.join(td, tag + ".lsh")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(src)
        exe = os.path.join(td, tag + "_bin")
        r = subprocess.run([LEASHC, "compile", path, "-O1", "to", exe],
                           cwd=ROOT, capture_output=True, text=True,
                           errors="replace", timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run = subprocess.run([exe], cwd=td, capture_output=True, text=True,
                             errors="replace", timeout=120)
        self.assertNotEqual(run.returncode, 0, "expected a runtime abort")
        return run.stdout + run.stderr

    def test_aliases_arithmetic(self):
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            for typ in ("int128", "int256", "int512",
                        "uint128", "uint256", "uint512"):
                src = ("use types::*;\nfnc main() {\n"
                       "  a: %s = 3;\n  b: %s = 4;\n"
                       "  show((a + b) * 7);\n}\n" % (typ, typ))
                out, _ = _run(src, typ, td)
                self.assertEqual(out, "49", typ)

    def test_values_beyond_64_bits(self):
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            out, _ = _run("""use types::*;
fnc main() {
  x: int128 = 1;
  x = (x << 64) + 1;
  show(x);
  y: uint256 = 1;
  y = (y << 200) + 5;
  show(y);
}
""", "big", td)
            self.assertEqual(out.splitlines()[0], "18446744073709551617")
            self.assertEqual(out.splitlines()[1],
                             "1606938044258990275541962092341162602522202993782792835301381")

    def test_constant_expressions_keep_full_precision(self):
        # A constant expression stored into a wide int used to run at i64
        # and truncate the literal; huge literals also printed truncated.
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            out, _ = _run("""fnc main() {
  x: int<512> = 123456789012345678901234567890 / 7;
  show(x);
  y: int<512> = 123456789012345678901234567890 % 7;
  show(y);
  show(123456789012345678901234567890);
  show(tostring(123456789012345678901234567890));
  s: string = "a";
  s = s + 123456789012345678901234567890;
  show(s);
}
""", "prec", td, opt="-O1")
            self.assertEqual(out.splitlines(),
                             ["17636684144620811271604938270", "0",
                              "123456789012345678901234567890",
                              "123456789012345678901234567890",
                              "a123456789012345678901234567890"])

    def test_wide_min_div_minus_one_aborts(self):
        # int<512> MIN / -1 is overflow: it must abort, not return poison.
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            path = os.path.join(td, "ovf.lsh")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("""fnc main() {
  mn: int<512> = -1;
  mn = mn << 511;
  show(mn / -1);
}
""")
            exe = os.path.join(td, "ovf_bin")
            r = subprocess.run([LEASHC, "compile", path, "-O1", "to", exe],
                               cwd=ROOT, capture_output=True, text=True,
                               errors="replace", timeout=180)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            run = subprocess.run([exe], cwd=td, capture_output=True, text=True,
                                 errors="replace", timeout=120)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("integer overflow in division", run.stdout + run.stderr)

    def test_wide_safety_edges(self):
        # Wide values in 64-bit contexts and lossy checked casts must
        # abort instead of silently truncating, wrapping or emitting
        # invalid IR.
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            err = self._run_abort(
                'fnc main() {\n'
                '    s: string = "abc";\n'
                '    i: int<512> = 1;\n'
                '    i = i << 64;\n'
                '    show(s[i]);\n'
                '}\n', td, "idx")
            self.assertIn("does not fit in 64 bits", err)
            err = self._run_abort(
                'fnc main() {\n'
                '    v: int<512> = 1;\n'
                '    v = v << 100;\n'
                '    c: char = scast(char, v);\n'
                '    show(c);\n'
                '}\n', td, "sc1")
            self.assertIn("out of range", err)
            err = self._run_abort(
                'fnc main() {\n'
                '    v: int<512> = -1;\n'
                '    u: uint<512> = scast(uint<512>, v);\n'
                '    show(u);\n'
                '}\n', td, "sc2")
            self.assertIn("out of range", err)

    def test_hash_and_union_of_wide_ints(self):
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            out, _ = _run("""def Value : union {
    i: int;
    w: int<512>;
    s: string;
};
fnc main() {
  h: hash<int<512>, string>;
  k: int<512> = 1;
  k = k << 300;
  h.push(k, "big-key");
  show(h[k]);
  show(h.isin(k));
  v: Value = tounion(Value, k);
  show(v.w);
  show(v);
}
""", "hashunion", td, opt="-O1")
            big = "2037035976334486086268445688409378161051468393665936250636140449354381299763336706183397376"
            self.assertEqual(out.splitlines()[0], "big-key")
            self.assertEqual(out.splitlines()[1], "true")
            self.assertEqual(out.splitlines()[2], big)
            self.assertEqual(out.splitlines()[3], big)

    def test_wide_positions(self):
        # Globals, class/struct fields, params/returns and container
        # elements all keep the full 512-bit value.
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            out, _ = _run("""def C : class { pub w: int<512>; }
def S : struct { pub w: int<512>; pub x: int; }
gv: int<512> = 2582249878086908589655919172003011874329705792829223512830659356540647622016841194629645353280137831435903171972747493376;
fnc take(w: int<512>) : int<512> { return w * 2; }
fnc main() {
  show(gv);
  c: C = C {};
  c.w = 1;
  c.w = c.w << 400;
  show(c.w);
  s: S = S { w: c.w, x: 3 };
  show(s.w);
  show(s.x);
  show(take(c.w));
  v: vec<S>;
  v.pushb(s);
  show(v.get(0).w);
}
""", "positions", td, opt="-O1")
            big = "2582249878086908589655919172003011874329705792829223512830659356540647622016841194629645353280137831435903171972747493376"
            lines = out.splitlines()
            self.assertEqual(lines[0], big)
            self.assertEqual(lines[1], big)
            self.assertEqual(lines[2], big)
            self.assertEqual(lines[3], "3")
            self.assertEqual(lines[4], str(int(big) * 2))
            self.assertEqual(lines[5], big)

    def test_recursive_ackermann_128(self):
        with tempfile.TemporaryDirectory(prefix="leash_wide_") as td:
            src = """use types::*;
fnc ackermann(m int128, n int128) : int128 {
  if m == 0 { return n + 1; }
  also m > 0 && n == 0 { return ackermann(m-1,1); }
  else { return ackermann(m-1,ackermann(m,n-1)); }
}
fnc main() { show(ackermann(4,1)); }
"""
            out, diag = _run(src, "ack128", td)
            self.assertEqual(out, "65533")
            self.assertNotIn("grep:", diag)


if __name__ == "__main__":
    unittest.main()
