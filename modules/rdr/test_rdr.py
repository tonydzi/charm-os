"""Unit tests for modules/rdr/rdr.py (charm-os#10).

Covers:
1. `rdr research` loads matching notes from CHARMOS_NOTES_DIR into Context
   instead of reporting a cold start.
2. `rdr research` still prints the cold-start line when neither ledger nor notes match.
3. `rdr memo` refuses to overwrite an existing decision memo file.

Run: python modules/rdr/test_rdr.py  (stdlib only)
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RDR = os.path.join(HERE, "rdr.py")


class RdrTests(unittest.TestCase):
    def _run_rdr(self, args, env_overrides):
        env = os.environ.copy()
        env.pop("CHARMOS_NOTES_DIR", None)
        env.pop("CHARMOS_TURNSTATE_DB", None)
        env.pop("CHARMOS_MEMO_DIR", None)
        env.update(env_overrides)
        return subprocess.run(
            [sys.executable, RDR] + args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )

    def test_research_includes_notes_hits_in_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes_dir = os.path.join(tmp, "notes")
            os.makedirs(notes_dir)
            note_path = os.path.join(notes_dir, "pricing.md")
            with open(note_path, "w", encoding="utf-8") as fh:
                fh.write("# Notes\n\nPricing decision: we chose usage-based pricing for the pilot.\n")

            missing_db = os.path.join(tmp, "no-such-ledger.db")
            res = self._run_rdr(
                ["research", "pricing pilot"],
                {
                    "CHARMOS_NOTES_DIR": notes_dir,
                    "CHARMOS_TURNSTATE_DB": missing_db,
                },
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("pricing.md", res.stdout)
            self.assertIn("Pricing decision: we chose usage-based pricing for the pilot.", res.stdout)
            self.assertNotIn("treat as a cold start", res.stdout)

    def test_research_reports_cold_start_when_nothing_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes_dir = os.path.join(tmp, "notes")
            os.makedirs(notes_dir)
            with open(os.path.join(notes_dir, "other.md"), "w", encoding="utf-8") as fh:
                fh.write("Unrelated architecture note.\n")

            missing_db = os.path.join(tmp, "no-such-ledger.db")
            res = self._run_rdr(
                ["research", "pricing pilot"],
                {
                    "CHARMOS_NOTES_DIR": notes_dir,
                    "CHARMOS_TURNSTATE_DB": missing_db,
                },
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("treat as a cold start", res.stdout)

    def test_memo_refuses_to_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            memo_dir = os.path.join(tmp, "decisions")
            env = {"CHARMOS_MEMO_DIR": memo_dir}

            first = self._run_rdr(["memo", "usage pricing"], env)
            self.assertEqual(first.returncode, 0, first.stderr)
            memo_path = os.path.join(memo_dir, "decision-usage-pricing.md")
            self.assertTrue(os.path.isfile(memo_path))

            sentinel = "custom user decision content\n"
            with open(memo_path, "w", encoding="utf-8") as fh:
                fh.write(sentinel)

            second = self._run_rdr(["memo", "usage pricing"], env)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("not overwriting", second.stdout)
            with open(memo_path, "r", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), sentinel)


if __name__ == "__main__":
    unittest.main()
