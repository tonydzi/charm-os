"""Regression for charm-os#8: a legacy stdout encoding must not change eval.py's exit code.

The scorecard prints non-ASCII symbols. With stdout encoded as cp1252 (a Windows redirect or
pipe without PYTHONUTF8), printing them used to raise UnicodeEncodeError, so the exit code became
1 and the failure list was lost. The exit code must stay the number of failed checks.
Run: python3 -m unittest modules/eval-harness/test_stdout_encoding.py  (stdlib only)
"""
import os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "benchmarks", "public-live-v0", "fixture.jsonl")


class LegacyStdoutEncoding(unittest.TestCase):
    def test_cp1252_stdout_keeps_exit_code_and_failure_list(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        env.pop("PYTHONUTF8", None)
        r = subprocess.run([sys.executable, os.path.join(HERE, "eval.py"), FIXTURE],
                           capture_output=True, env=env)
        self.assertEqual(r.returncode, 3, r.stderr.decode("utf-8", "replace"))
        self.assertNotIn(b"UnicodeEncodeError", r.stderr)
        self.assertIn(b"TOTAL FAILED CHECKS: 3", r.stdout)


if __name__ == "__main__":
    unittest.main()
