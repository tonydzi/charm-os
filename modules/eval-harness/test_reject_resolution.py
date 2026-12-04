"""Tests for INV-5: a commit must not leave the latest reject unresolved."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from invariants import inv_no_commit_with_unresolved_reject as inv5  # noqa: E402


def trace(*event_types):
    events = []
    for second, event_type in enumerate(event_types):
        actor = "hub" if event_type == "COMMIT" else "anchor"
        if event_type == "HUMAN_APPROVED":
            actor = "owner"
        events.append({
            "event_id": f"event-{second}",
            "proposal_id": "proposal-1",
            "type": event_type,
            "actor": actor,
            "ts": f"2026-01-01T00:00:{second:02d}Z",
        })
    return events


class RejectResolution(unittest.TestCase):
    def test_reject_without_resolution_fails(self):
        verdict = inv5(trace("PROPOSE", "REJECT", "VERIFY", "COMMIT"))
        self.assertEqual(verdict.status, "fail")

    def test_accept_after_latest_reject_passes(self):
        verdict = inv5(trace("PROPOSE", "REJECT", "ACCEPT", "VERIFY", "COMMIT"))
        self.assertEqual(verdict.status, "pass")

    def test_human_approval_after_latest_reject_passes(self):
        verdict = inv5(trace("PROPOSE", "REJECT", "HUMAN_APPROVED", "VERIFY", "COMMIT"))
        self.assertEqual(verdict.status, "pass")

    def test_latest_reject_controls_the_verdict(self):
        verdict = inv5(trace("PROPOSE", "REJECT", "ACCEPT", "REJECT", "VERIFY", "COMMIT"))
        self.assertEqual(verdict.status, "fail")

    def test_reject_after_first_commit_is_not_retroactive(self):
        verdict = inv5(trace("PROPOSE", "VERIFY", "COMMIT", "REJECT"))
        self.assertEqual(verdict.status, "pass")

    def test_never_committed_is_not_applicable(self):
        verdict = inv5(trace("PROPOSE", "REJECT"))
        self.assertEqual(verdict.status, "n/a")


if __name__ == "__main__":
    unittest.main()
