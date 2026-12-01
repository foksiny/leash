#!/usr/bin/env python3
"""Switch-case regression tests (multi-value cases + safety checks).

Covers:
- case a, b, c sharing one body on native and JVM
- float switch (previously emitted invalid `icmp` on double)
- nil-safe string dispatch (previously strcmp(NULL) could segfault)
- duplicate case/default diagnostics, empty/trailing case values
- case/switch type mismatches, restricted literal values, integer range
- wide and negative integer case values
"""
import os
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN_LEASHC = os.path.join(REPO_ROOT, "bin", "leashc")
JAVA = shutil.which("java")


class SwitchMultiTest(unittest.TestCase):
    def setUp(self):
        if not os.path.exists(BIN_LEASHC):
            raise unittest.SkipTest("bin/leashc missing (run `leash self-host`)")
        self.dir = tempfile.mkdtemp(prefix="leash_switch_test_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _compile(self, source, flags=None, name="main"):
        src = os.path.join(self.dir, name + ".lsh")
        with open(src, "w") as fh:
            fh.write(source)
        exe = os.path.join(self.dir, name)
        cmd = [BIN_LEASHC, "compile", src] + (flags or []) + ["to", exe]
        r = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True,
                           text=True, timeout=600)
        return r, exe

    def _run_source(self, source, flags=None):
        r, exe = self._compile(source, flags)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run = subprocess.run([exe], cwd=REPO_ROOT, capture_output=True,
                             text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return run.stdout

    def _expect_error(self, source, needle, flags=None):
        r, _ = self._compile(source, flags)
        self.assertNotEqual(r.returncode, 0, "expected compile failure")
        self.assertIn(needle, r.stdout + r.stderr)

    def _run_jvm(self, source):
        if not JAVA:
            self.skipTest("java not available")
        r, out = self._compile(source, ["--target", "jvm"], name="jmain")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run = subprocess.run([JAVA, "-cp", self.dir, "jmain"],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return run.stdout

    def test_example_multi_value_case(self):
        r, exe = self._compile(open(os.path.join(REPO_ROOT, "examples", "switchcase_multi.lsh")).read())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run = subprocess.run([exe], capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Ok!", run.stdout)

    def test_second_value_and_nil(self):
        src = '''def status : type "ok", "error", nil;
fnc main {
    stt: status = "error";
    switch stt {
        case "ok" { show("Ok!"); }
        case "error", nil { show("Error!"); }
    }
}
'''
        self.assertIn("Error!", self._run_source(src))
        self.assertIn("Error!", self._run_source(src.replace('"error";', 'nil;')))

    def test_int_multi_and_default(self):
        src = '''fnc main() : void {
    x: int = 3;
    switch x {
        case 1, 2, 3 { show("small"); }
        case 4, 5 { show("mid"); }
        default { show("other"); }
    }
}
'''
        self.assertEqual(self._run_source(src).strip(), "small")
        self.assertEqual(self._run_source(src.replace("x: int = 3", "x: int = 4")).strip(), "mid")
        self.assertEqual(self._run_source(src.replace("x: int = 3", "x: int = 9")).strip(), "other")

    def test_bool_and_enum_multi(self):
        src = '''def Color : enum { RED, GREEN, BLUE };
fnc main() : void {
    b: bool = false;
    switch b {
        case false, true { show("bool"); }
    }
    c: Color = Color::BLUE;
    switch c {
        case Color::RED, Color::GREEN { show("warm"); }
        case Color::BLUE { show("cool"); }
    }
}
'''
        out = self._run_source(src)
        self.assertIn("bool", out)
        self.assertIn("cool", out)
        self.assertNotIn("warm", out)

    def test_float_switch_and_multi(self):
        src = '''fnc main() : void {
    f: float = 2.0;
    switch f {
        case 1, 2 { show("float small"); }
        case 3.5 { show("float big"); }
        default { show("other"); }
    }
}
'''
        self.assertIn("float small", self._run_source(src))
        self.assertIn("float big", self._run_source(src.replace("f: float = 2.0", "f: float = 3.5")))
        self.assertIn("other", self._run_source(src.replace("f: float = 2.0", "f: float = 4.5")))

    def test_numeric_case_coercions(self):
        src = '''fnc main() : void {
    f: float = 97.0;
    switch f {
        case 'a' { show("char float"); }
        default { show("default"); }
    }
    b: float = 1.0;
    switch b {
        case true { show("bool float"); }
        default { show("default"); }
    }
    x: int = 97;
    switch x {
        case 'a' { show("char int"); }
        default { show("default"); }
    }
    y: int = 1;
    switch y {
        case true { show("bool int"); }
        default { show("default"); }
    }
}
'''
        out = self._run_source(src)
        for expected in ("char float", "bool float", "char int", "bool int"):
            self.assertIn(expected, out)

    def test_jvm_numeric_case_coercions(self):
        src = '''fnc main() : void {
    f: float = 97.0;
    switch f {
        case 'a' { show("char float"); }
        default { show("default"); }
    }
    b: float = 1.0;
    switch b {
        case true { show("bool float"); }
        default { show("default"); }
    }
    x: int = 97;
    switch x {
        case 'a' { show("char int"); }
        default { show("default"); }
    }
    y: int = 1;
    switch y {
        case true { show("bool int"); }
        default { show("default"); }
    }
}
'''
        out = self._run_jvm(src)
        for expected in ("char float", "bool float", "char int", "bool int"):
            self.assertIn(expected, out)

    def test_wide_and_negative_ints(self):
        wide = '''fnc main() : void {
    x: int<64> = 2;
    switch x {
        case 1 { show("one"); }
        case 2 { show("two"); }
    }
}
'''
        self.assertIn("two", self._run_source(wide))
        neg = '''fnc main() : void {
    x: int<8> = -1;
    switch x {
        case -1 { show("minus one"); }
        case 0 { show("zero"); }
    }
}
'''
        self.assertIn("minus one", self._run_source(neg))

    def test_large_integer_literals_keep_value(self):
        src = '''fnc main() : void {
    x: int<64> = 4294967295;
    switch x {
        case 4294967295 { show("big int"); }
        default { show("default"); }
    }
    f: float = 4294967295.0;
    switch f {
        case 4294967295 { show("big float"); }
        default { show("default"); }
    }
}
'''
        out = self._run_source(src)
        self.assertIn("big int", out)
        self.assertIn("big float", out)

    def test_unequal_length_strings_do_not_overread(self):
        src = '''fnc main() : void {
    x: string = "error";
    switch x {
        case "ok" { show("wrong"); }
        case "error" { show("right"); }
        default { show("default"); }
    }
}
'''
        self.assertEqual(self._run_source(src).strip(), "right")

    def test_int63_and_int64_boundaries(self):
        src = '''fnc main() : void {
    a: int<63> = 0;
    switch a {
        case 0 { show("zero63"); }
        default { show("default"); }
    }
    b: int<64> = 9223372036854775807;
    switch b {
        case 9223372036854775807 { show("max64"); }
        default { show("default"); }
    }
}
'''
        out = self._run_source(src)
        self.assertIn("zero63", out)
        self.assertIn("max64", out)
        self._expect_error('''fnc main() : void {
    x: int<64> = 0;
    switch x {
        case 9223372036854775808 { show("bad"); }
    }
}
''', "out of range for type 'int<64>'")
        self._expect_error('''fnc main() : void {
    x: uint<64> = 0;
    switch x {
        case -1 { show("bad"); }
    }
}
''', "out of range for type 'uint<64>'")

    def test_wide_int_switch_native_and_jvm(self):
        src = '''fnc main() : void {
    x: int<128> = 170141183460469231731687303715884105727;
    switch x {
        case 170141183460469231731687303715884105727 { show("wide"); }
        case 1, 2 { show("small"); }
        default { show("default"); }
    }
}
'''
        self.assertEqual(self._run_source(src).strip(), "wide")
        self.assertEqual(self._run_jvm(src).strip(), "wide")

    def test_duplicate_keys_are_precise_and_canonical(self):
        # Distinct nearby floats must not be rejected by six-place rounding.
        src = '''fnc main() : void {
    x: float = 1.0000001;
    switch x {
        case 1.0000001 { show("near"); }
        case 1.0000002 { show("far"); }
    }
}
'''
        self.assertIn("near", self._run_source(src))
        self._expect_error('''fnc main() : void {
    x: float = 1.0;
    switch x {
        case 1 { show("one"); }
        case 1.0 { show("duplicate"); }
    }
}
''', "Duplicate switch case value")
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case 1 { show("one"); }
        case true { show("duplicate"); }
    }
}
''', "Duplicate switch case value")
        self._expect_error('''fnc main() : void {
    x: int = 16;
    switch x {
        case 0x10 { show("hex"); }
        case 16 { show("duplicate"); }
    }
}
''', "Duplicate switch case value")

    def test_large_float_integer_literal(self):
        src = '''fnc main() : void {
    f: float = 18446744073709551615.0;
    switch f {
        case 18446744073709551615 { show("uint64 max float"); }
        default { show("default"); }
    }
}
'''
        self.assertIn("uint64 max float", self._run_source(src))
        self._expect_error('''fnc main() : void {
    f: float = 0.0;
    switch f {
        case 18446744073709551616 { show("bad"); }
    }
}
''', "too large for a floating-point comparison")

    def test_string_nil_is_safe(self):
        src = '''fnc main() : void {
    x: string = nil;
    switch x {
        case "ok" { show("ok"); }
        case nil { show("nil"); }
        default { show("default"); }
    }
    y: string = "ok";
    switch y {
        case nil { show("bad"); }
        case "ok" { show("ok"); }
        default { show("default"); }
    }
}
'''
        out = self._run_source(src)
        self.assertIn("nil", out)
        self.assertIn("ok", out)
        self.assertNotIn("bad", out)

    def test_nil_case_variable_is_safe(self):
        src = '''fnc main() : void {
    cv: string = nil;
    switch "ok" {
        case cv { show("bad"); }
        case "ok" { show("ok"); }
    }
    nv: string = nil;
    switch nv {
        case cv { show("nil"); }
        case "ok" { show("bad"); }
    }
}
'''
        out = self._run_source(src)
        self.assertIn("ok", out)
        self.assertIn("nil", out)
        self.assertNotIn("bad", out)

    def test_case_evaluation_short_circuits(self):
        src = '''count: int = 0;
fnc bump() : int {
    count = count + 1;
    return 2;
}
fnc main() : void {
    x: int = 1;
    switch x {
        case 1, bump(), 3 { show("hit"); }
    }
    show(count);
}
'''
        out = self._run_source(src)
        self.assertIn("hit", out)
        self.assertIn("0", out.splitlines()[-1])

    def test_duplicate_case_rejected(self):
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case 1, 2 { show("one"); }
        case 2, 3 { show("two"); }
    }
}
''', "Duplicate switch case value")

    def test_duplicate_default_rejected(self):
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case 1 { show("one"); }
        default { show("d1"); }
        default { show("d2"); }
    }
}
''', "Duplicate 'default' block")

    def test_case_type_mismatch_rejected(self):
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case "1" { show("bad"); }
    }
}
''', "incompatible with switch expression type 'int'")

    def test_float_case_on_int_rejected(self):
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case 1.0 { show("bad"); }
    }
}
''', "incompatible with switch expression type 'int'")

    def test_int_case_on_bool_rejected(self):
        self._expect_error('''fnc main() : void {
    x: bool = true;
    switch x {
        case 1 { show("bad"); }
    }
}
''', "incompatible with switch expression type 'bool'")

    def test_nil_on_int_rejected(self):
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case nil { show("bad"); }
    }
}
''', "incompatible with switch expression type 'int'")

    def test_out_of_range_case_rejected(self):
        self._expect_error('''fnc main() : void {
    x: int<8> = 1;
    switch x {
        case 300 { show("bad"); }
    }
}
''', "out of range for type 'int<8>'")

    def test_restricted_case_value_rejected(self):
        self._expect_error('''def status : type "ok", "error", nil;
fnc main {
    stt: status = "ok";
    switch stt {
        case "bad" { show("bad"); }
    }
}
''', "super restrictive type 'status'")

    def test_unsupported_switch_type_rejected(self):
        self._expect_error('''fnc main() : void {
    x: vec<int>;
    switch x {
        case 1 { show("bad"); }
    }
}
''', "Switch expression type 'vec<int>' is not supported")

    def test_empty_and_trailing_case_rejected(self):
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case { show("bad"); }
    }
}
''', "Expected case value after 'case' or ','")
        self._expect_error('''fnc main() : void {
    x: int = 1;
    switch x {
        case 1, { show("bad"); }
    }
}
''', "Expected case value after 'case' or ','")

    def test_jvm_multi_and_float(self):
        src = '''def Color : enum { RED, GREEN, BLUE };
fnc main() : void {
    x: int = 3;
    switch x {
        case 1, 2, 3 { show("small"); }
        case 4, 5 { show("mid"); }
        default { show("other"); }
    }
    b: bool = false;
    switch b {
        case false, true { show("bool"); }
    }
    c: Color = Color::BLUE;
    switch c {
        case Color::RED, Color::GREEN { show("warm"); }
        case Color::BLUE { show("cool"); }
    }
    f: float = 2.0;
    switch f {
        case 1, 2 { show("float small"); }
        case 3.5 { show("float big"); }
    }
}
'''
        out = self._run_jvm(src)
        for expected in ("small", "bool", "cool", "float small"):
            self.assertIn(expected, out)
        self.assertNotIn("warm", out)
        self.assertNotIn("other", out)

    def test_jvm_side_effect_short_circuit_and_return(self):
        src = '''count: int = 0;
fnc bump() : int {
    count = count + 1;
    return 2;
}
fnc pick(x int) : int {
    switch x {
        case 1, bump(), 3 { return 7; }
        default { return 9; }
    }
}
fnc main() : void {
    show(pick(1));
    show(count);
    show(pick(2));
    show(count);
    show(pick(8));
}
'''
        out = self._run_jvm(src)
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(lines, ["7", "0", "7", "1", "9"])

    def test_jvm_nil_safe(self):
        src = '''fnc main() : void {
    x: string = nil;
    switch x {
        case "ok" { show("ok"); }
        case nil { show("nil"); }
        default { show("default"); }
    }
    y: string = "ok";
    switch y {
        case nil { show("bad"); }
        case "ok" { show("ok"); }
        default { show("default"); }
    }
}
'''
        out = self._run_jvm(src)
        self.assertIn("nil", out)
        self.assertIn("ok", out)
        self.assertNotIn("bad", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
