"""Both interop adapters must switch a legacy stdout to UTF-8 before printing anything.

Run: python3 -m unittest modules/eval-harness/test_interop_stdout.py  (stdlib only)
"""
import io, os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = """import runpy, sys
ns = runpy.run_path(sys.argv[1], run_name="probe")
try:
    ns["main"]()
except BaseException:
    pass
print(chr(0x26A0))
"""


class LegacyStdoutInterop(unittest.TestCase):
    def test_cp1252_stdout_can_print_the_warning_sign(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        env.pop("PYTHONUTF8", None)
        for name in ("to_agentevals.py", "to_invariant.py"):
            with self.subTest(name):
                r = subprocess.run([sys.executable, "-c", PROBE, os.path.join(HERE, "interop", name)],
                                   capture_output=True, env=env, timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
