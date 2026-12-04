"""Focused tests for the RDR command-line tool."""
import contextlib
import io
import os
import tempfile
import unittest
from unittest.mock import patch

import rdr


class ResearchContextTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.notes_dir = os.path.join(self.temp_dir.name, "notes")
        os.makedirs(self.notes_dir)
        self.env = patch.dict(os.environ, {
            "CHARMOS_TURNSTATE_DB": os.path.join(self.temp_dir.name, "missing.db"),
            "CHARMOS_NOTES_DIR": self.notes_dir,
            "CHARMOS_MEMO_DIR": os.path.join(self.temp_dir.name, "memos"),
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def capture_research(self, query):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rdr.cmd_research(query)
        return output.getvalue()

    def test_research_includes_matching_note_line(self):
        note_path = os.path.join(self.notes_dir, "pricing.md")
        with open(note_path, "w", encoding="utf-8") as note:
            note.write("Unrelated opening line.\nPricing pilot uses usage-based pricing.\n")

        output = self.capture_research("pricing pilot")

        self.assertIn("## From notes", output)
        self.assertIn("pricing.md: Pricing pilot uses usage-based pricing.", output)
        self.assertNotIn("recall found nothing relevant", output)

    def test_research_reports_cold_start_when_nothing_matches(self):
        with open(os.path.join(self.notes_dir, "unrelated.md"), "w", encoding="utf-8") as note:
            note.write("No matching terms live here.\n")

        output = self.capture_research("pricing pilot")

        self.assertIn("recall found nothing relevant -- treat as a cold start", output)
        self.assertNotIn("## From notes", output)

    def test_memo_does_not_overwrite_existing_file(self):
        memo_dir = os.environ["CHARMOS_MEMO_DIR"]
        os.makedirs(memo_dir)
        memo_path = os.path.join(memo_dir, "decision-pricing-pilot.md")
        with open(memo_path, "w", encoding="utf-8") as memo:
            memo.write("keep this memo\n")

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rdr.cmd_memo("pricing pilot")

        with open(memo_path, encoding="utf-8") as memo:
            self.assertEqual(memo.read(), "keep this memo\n")
        self.assertIn("already exists, not overwriting", output.getvalue())


if __name__ == "__main__":
    unittest.main()
