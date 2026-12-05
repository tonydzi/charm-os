"""Tests for INV-5: a commit must not leave the latest reject unresolved."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from eval import run as run_scorecard  # noqa: E402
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

    def test_same_instant_reject_and_commit_fail_in_either_input_order(self):
        events = trace("PROPOSE", "REJECT", "COMMIT")
        for event in events:
            event["ts"] = "2026-01-01T00:00:00Z"
        for ordered in (events, list(reversed(events))):
            with self.subTest(order=[event["type"] for event in ordered]):
                self.assertEqual(inv5(ordered).status, "fail")

    def test_accept_tied_with_reject_does_not_clear_it(self):
        events = trace("PROPOSE", "REJECT", "ACCEPT", "COMMIT")
        events[1]["ts"] = events[2]["ts"] = "2026-01-01T00:00:01Z"
        self.assertEqual(inv5(events).status, "fail")
        self.assertEqual(inv5(list(reversed(events))).status, "fail")

    def test_inv5_is_registered_in_the_harness_scorecard(self):
        events = trace("PROPOSE", "REJECT", "VERIFY", "COMMIT")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "fixture.jsonl")
            with open(path, "w", encoding="utf-8") as fixture:
                for event in events:
                    fixture.write(json.dumps(event) + "\n")
            scorecard = run_scorecard(path)

        name = next((key for key in scorecard["invariants"] if key.startswith("INV-5 ")), None)
        self.assertIsNotNone(name, "INV-5 must be registered with the eval harness")
        self.assertEqual(scorecard["invariants"][name]["fail"], 1)


if __name__ == "__main__":
    unittest.main()
