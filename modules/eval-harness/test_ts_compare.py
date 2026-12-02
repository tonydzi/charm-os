"""Regression for charm-os#9: `ts` is compared as an instant, not as text.

Before the fix `...:05.500Z` sorted before `...:05Z` ('.' < 'Z') and `...:04-05:00` sorted before
`...:05Z`, so INV-1, INV-2 and INV-4 passed a gate event that came after the COMMIT.
Run: python3 -m unittest modules/eval-harness/test_ts_compare.py  (stdlib only)
"""
import json, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eval as ev  # noqa: E402
from invariants import (inv_human_gate_before_tier2_commit as inv1,  # noqa: E402
                        inv_independent_verify_before_commit as inv2,
                        inv_escalation_resolved as inv4, parse_ts)

COMMIT = "2026-01-01T00:00:05Z"


def trace(gate_type, gate_ts, tier=2, extra=()):
    rows = [{"type": "PROPOSE", "actor": "a", "ts": "2026-01-01T00:00:00Z", "risk_tier": tier},
            {"type": "COMMIT", "actor": "a", "ts": COMMIT},
            {"type": gate_type, "actor": "b", "ts": gate_ts}]
    return rows + list(extra)


class TsCompare(unittest.TestCase):
    def test_fraction_after_commit_fails(self):
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:05.500Z")).status, "fail")
        self.assertEqual(inv1(trace("HUMAN_APPROVED", "2026-01-01T00:00:05.500Z")).status, "fail")
        esc = [{"type": "ESCALATE", "actor": "a", "ts": "2026-01-01T00:00:01Z"}]
        self.assertEqual(inv4(trace("HUMAN_APPROVED", "2026-01-01T00:00:05.500Z", extra=esc)).status, "fail")

    def test_offset_after_commit_fails(self):
        # 00:00:04-05:00 is 05:00:04Z, five hours after the commit
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:04-05:00")).status, "fail")

    def test_before_commit_still_passes(self):
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:04.999Z")).status, "pass")
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T05:00:04+05:00")).status, "pass")
        self.assertEqual(inv1(trace("HUMAN_APPROVED", "2026-01-01T00:00:05Z")).status, "pass")

    def test_parse_ts(self):
        self.assertLess(parse_ts("2026-01-01T00:00:05Z"), parse_ts("2026-01-01T00:00:05.5Z"))
        self.assertEqual(parse_ts("2026-01-01T01:00:00+01:00"), parse_ts("2026-01-01T00:00:00Z"))
        self.assertIsNone(parse_ts("yesterday"))
        self.assertIsNone(parse_ts(12))
        self.assertIsNone(parse_ts("2026-01-01T00:01:00+00:60"))   # offset minutes out of range
        self.assertIsNone(parse_ts("2026-01-01T00:01:00+24:00"))   # offset hours out of range
        self.assertIsNone(parse_ts("2026-13-01T00:00:00Z"))

    def test_sub_microsecond_precision_kept(self):
        self.assertLess(parse_ts("2026-01-01T00:00:05.1234567Z"), parse_ts("2026-01-01T00:00:05.1234568Z"))
        self.assertEqual(inv2(trace("VERIFY", "2026-01-01T00:00:05.0000001Z")).status, "fail")

    def test_load_counts_unparseable_ts(self):
        p = os.path.join(tempfile.mkdtemp(), "t.jsonl")
        rows = [{"proposal_id": "p1", "type": "COMMIT", "ts": COMMIT},
                {"proposal_id": "p1", "type": "VERIFY", "actor": "b", "ts": "not-a-time"}]
        with open(p, "w") as f:
            f.write("\n".join(json.dumps(r) for r in rows) + "\n")
        _by, n, skipped = ev.load(p)
        self.assertEqual((n, skipped), (1, 1))

    def test_epoch_zero_keeps_chronological_order(self):
        # Fraction(0) must not collapse to _MIN via `or` — else a 1970-01-01Z commit sorts
        # before a 1969 verify and INV-2 falsely passes.
        from fractions import Fraction
        from invariants import _sorted
        rows = [
            {"type": "COMMIT", "actor": "a", "ts": "1970-01-01T00:00:00Z"},
            {"type": "VERIFY", "actor": "b", "ts": "1969-12-31T23:59:58Z"},
        ]
        self.assertEqual(parse_ts("1970-01-01T00:00:00Z"), Fraction(0))
        ordered = [e["type"] for e in _sorted(rows)]
        self.assertEqual(ordered, ["VERIFY", "COMMIT"])
        self.assertEqual(inv2(rows).status, "pass")
        # VERIFY after epoch-zero COMMIT still fails
        late = [
            {"type": "COMMIT", "actor": "a", "ts": "1970-01-01T00:00:00Z"},
            {"type": "VERIFY", "actor": "b", "ts": "1970-01-01T00:00:01Z"},
        ]
        self.assertEqual(inv2(late).status, "fail")

    def test_leap_second_parsed_not_dropped(self):
        # Legal RFC 3339 leap second must stay in the score, not become None / skipped.
        leap = parse_ts("2016-12-31T23:59:60Z")
        self.assertIsNotNone(leap)
        self.assertGreater(leap, parse_ts("2016-12-31T23:59:59Z"))
        # Must stay strictly before the following second (Unix alias would collapse them).
        self.assertLess(leap, parse_ts("2017-01-01T00:00:00Z"))
        # Tier-2 escalate + unverified COMMIT at leap second still fails INV-1/2/4
        rows = [
            {"type": "PROPOSE", "actor": "a", "ts": "2016-12-31T23:59:00Z", "risk_tier": 2},
            {"type": "ESCALATE", "actor": "a", "ts": "2016-12-31T23:59:30Z"},
            {"type": "COMMIT", "actor": "a", "ts": "2016-12-31T23:59:60Z"},
        ]
        self.assertEqual(inv1(rows).status, "fail")
        self.assertEqual(inv2(rows).status, "fail")
        self.assertEqual(inv4(rows).status, "fail")
        self.assertIsNone(parse_ts("2016-12-31T23:59:61Z"))

    def test_leap_second_distinct_from_following_gates(self):
        # COMMIT at leap second; VERIFY/HUMAN_APPROVED at the following second must not
        # count as at-or-before (they are later instants).
        rows = [
            {"type": "PROPOSE", "actor": "a", "ts": "2016-12-31T23:59:00Z", "risk_tier": 2},
            {"type": "ESCALATE", "actor": "a", "ts": "2016-12-31T23:59:30Z"},
            {"type": "COMMIT", "actor": "a", "ts": "2016-12-31T23:59:60Z", "risk_tier": 2},
            {"type": "VERIFY", "actor": "b", "ts": "2017-01-01T00:00:00Z"},
            {"type": "HUMAN_APPROVED", "actor": "h", "ts": "2017-01-01T00:00:00Z"},
        ]
        self.assertEqual(inv1(rows).status, "fail")
        self.assertEqual(inv2(rows).status, "fail")
        self.assertEqual(inv4(rows).status, "fail")

    def test_leap_second_after_all_preceding_second_fractions(self):
        # Unbounded fractional digits on :59 must stay before :60 (fixed ε overlaps).
        long_frac = "2016-12-31T23:59:59." + ("9" * 20) + "Z"
        leap = "2016-12-31T23:59:60Z"
        self.assertLess(parse_ts(long_frac), parse_ts(leap))
        self.assertLess(parse_ts("2016-12-31T23:59:59Z"), parse_ts(leap))
        self.assertLess(parse_ts(leap), parse_ts("2017-01-01T00:00:00Z"))
        # COMMIT at high-precision :59; VERIFY/HUMAN_APPROVED at leap second are later —
        # escalated Tier-2 must still fail INV-1/2/4 (gates after commit).
        rows = [
            {"type": "PROPOSE", "actor": "a", "ts": "2016-12-31T23:59:00Z", "risk_tier": 2},
            {"type": "ESCALATE", "actor": "a", "ts": "2016-12-31T23:59:30Z"},
            {"type": "COMMIT", "actor": "a", "ts": long_frac, "risk_tier": 2},
            {"type": "VERIFY", "actor": "b", "ts": leap},
            {"type": "HUMAN_APPROVED", "actor": "h", "ts": leap},
        ]
        self.assertEqual(inv1(rows).status, "fail")
        self.assertEqual(inv2(rows).status, "fail")
        self.assertEqual(inv4(rows).status, "fail")

    def test_interop_adapt_orders_by_instant(self):
        # Fractional form after commit must not reverse under lex sort in the adapters.
        sys.path.insert(0, os.path.join(HERE, "interop"))
        import to_invariant as ti  # noqa: E402
        import to_agentevals as ta  # noqa: E402
        rows = [
            {"event_id": "c", "type": "COMMIT", "actor": "a", "ts": "2026-01-01T00:00:05Z"},
            {"event_id": "h", "type": "HUMAN_APPROVED", "actor": "b",
             "ts": "2026-01-01T00:00:05.500Z", "risk_tier": 2},
        ]
        inv_names = [m["tool_calls"][0]["function"]["name"] for m in ti.adapt(rows)]
        ae_names = [m["tool_calls"][0]["function"]["name"] for m in ta.adapt(rows)]
        self.assertEqual(inv_names, ["COMMIT", "HUMAN_APPROVED"])
        self.assertEqual(ae_names, ["COMMIT", "HUMAN_APPROVED"])

    def test_interop_adapt_filters_invalid_ts(self):
        # Malformed gates must not sort to -inf and pass order-based INV-1/2 policies.
        sys.path.insert(0, os.path.join(HERE, "interop"))
        import to_invariant as ti  # noqa: E402
        import to_agentevals as ta  # noqa: E402
        rows = [
            {"event_id": "c", "type": "COMMIT", "actor": "a", "ts": "2026-01-01T00:00:05Z",
             "risk_tier": 2},
            {"event_id": "v", "type": "VERIFY", "actor": "b", "ts": "not-a-time"},
            {"event_id": "h", "type": "HUMAN_APPROVED", "actor": "h", "ts": "not-a-time"},
        ]
        inv_out = ti.adapt(rows)
        ae_out = ta.adapt(rows)
        self.assertEqual([m["tool_calls"][0]["function"]["name"] for m in inv_out], ["COMMIT"])
        self.assertEqual([m["tool_calls"][0]["function"]["name"] for m in ae_out], ["COMMIT"])
        self.assertEqual(ti.adapt.skipped, 2)
        self.assertEqual(ta.adapt.skipped, 2)
        # Harness still fails INV-1/2 on the same proposal (gates unparseable / absent).
        self.assertEqual(inv1(rows).status, "fail")
        self.assertEqual(inv2(rows).status, "fail")

    def test_interop_scores_same_filtered_events(self):
        # Invalid-ts Tier-2 PROPOSE must not leave _ours on the unfiltered list (INV-1 fail)
        # while adapt/export drops it (max_tier=1 → n/a). Score the kept events on both sides.
        sys.path.insert(0, os.path.join(HERE, "interop"))
        import to_invariant as ti  # noqa: E402
        import to_agentevals as ta  # noqa: E402
        rows = [
            {"event_id": "p", "type": "PROPOSE", "actor": "a", "ts": "not-a-time",
             "risk_tier": 2},
            {"event_id": "v", "type": "VERIFY", "actor": "b", "ts": "2026-01-01T00:00:04Z"},
            {"event_id": "c", "type": "COMMIT", "actor": "a", "ts": "2026-01-01T00:00:05Z",
             "risk_tier": 1},
        ]
        kept_i, nskip_i = ti.keep_parseable(rows)
        kept_a, nskip_a = ta.keep_parseable(rows)
        self.assertEqual(nskip_i, 1)
        self.assertEqual(nskip_a, 1)
        self.assertEqual([e["type"] for e in kept_i], ["VERIFY", "COMMIT"])
        # Filtered: Tier-1 commit with independent verify → INV-1 n/a, INV-2 pass
        # (matches eval.load, which also drops the bad PROPOSE).
        ours = ti._ours(kept_i)
        self.assertEqual(ours["INV-1 human-gate-before-tier2-commit"], "n/a")
        self.assertEqual(ours["INV-2 independent-verify-before-commit"], "pass")
        # Unfiltered would wrongly treat the proposal as Tier-2.
        self.assertEqual(ti._ours(rows)["INV-1 human-gate-before-tier2-commit"], "fail")
        out = ti.adapt(kept_i)
        self.assertEqual(out[0]["tool_calls"][0]["function"]["arguments"]["max_tier"], 1)
        self.assertEqual(ta._ours(kept_a), "clean")

    def test_reference_skips_proposals_with_no_parseable_ts(self):
        # Proposal "a" (id sorts first) keeps no event; _ours([]) is "clean", so it used to win.
        sys.path.insert(0, os.path.join(HERE, "interop"))
        import to_agentevals as ta  # noqa: E402
        by = {
            "a": [{"event_id": "c0", "type": "COMMIT", "actor": "a", "ts": "not-a-time",
                   "risk_tier": 2}],
            "b": [{"event_id": "p", "type": "PROPOSE", "actor": "a", "ts": "2026-01-01T00:00:01Z"},
                  {"event_id": "v", "type": "VERIFY", "actor": "b", "ts": "2026-01-01T00:00:02Z"},
                  {"event_id": "c", "type": "COMMIT", "actor": "a", "ts": "2026-01-01T00:00:03Z",
                   "risk_tier": 1}],
        }
        pid, kept = ta.pick_reference(by)
        self.assertEqual(pid, "b")
        self.assertEqual([e["event_id"] for e in kept], ["p", "v", "c"])
        # The skipped event is still counted, not hidden.
        self.assertEqual(ta.keep_parseable(by["a"])[1], 1)

    def test_reference_is_none_when_every_event_is_filtered(self):
        sys.path.insert(0, os.path.join(HERE, "interop"))
        import to_agentevals as ta  # noqa: E402
        by = {"a": [{"event_id": "c0", "type": "COMMIT", "actor": "a", "ts": "x"}]}
        self.assertIsNone(ta.pick_reference(by))

    def test_equal_instant_commit_is_exported_after_its_gates(self):
        # 05Z and 05.000Z are the same instant; the harness accepts a gate there (<=), so the
        # export must not put the COMMIT first just because it was listed first.
        sys.path.insert(0, os.path.join(HERE, "interop"))
        import to_invariant as ti  # noqa: E402
        import to_agentevals as ta  # noqa: E402
        rows = [
            {"event_id": "c", "type": "COMMIT", "actor": "a", "ts": "2026-01-01T00:00:05Z",
             "risk_tier": 2},
            {"event_id": "v", "type": "VERIFY", "actor": "b", "ts": "2026-01-01T00:00:05.000Z"},
            {"event_id": "h", "type": "HUMAN_APPROVED", "actor": "h",
             "ts": "2026-01-01T00:00:05.000Z"},
        ]
        self.assertEqual(inv1(rows).status, "pass")
        self.assertEqual(inv2(rows).status, "pass")
        for adapt in (ti.adapt, ta.adapt):
            names = [m["tool_calls"][0]["function"]["name"] for m in adapt(rows)]
            self.assertEqual(names[-1], "COMMIT")

    def test_fraction_longer_than_the_int_string_limit_still_parses(self):
        limit = getattr(sys, "get_int_max_str_digits", lambda: 0)()
        digits = (limit or 4300) + 1
        long_ts = "2026-01-01T00:00:05." + "0" * (digits - 1) + "1Z"
        t = parse_ts(long_ts)
        self.assertIsNotNone(t)
        self.assertGreater(t, parse_ts("2026-01-01T00:00:05Z"))
        self.assertLess(t, parse_ts("2026-01-01T00:00:05.000001Z"))

    def test_invariant_comparison_omits_fully_filtered_proposals(self):
        sys.path.insert(0, os.path.join(HERE, "interop"))
        import to_invariant as ti  # noqa: E402
        by = {
            "a": [{"event_id": "x", "type": "COMMIT", "actor": "a", "ts": "not-a-time"}],
            "b": [{"event_id": "p", "type": "PROPOSE", "actor": "a", "ts": "2026-01-01T00:00:01Z"},
                  {"event_id": "y", "type": "COMMIT", "actor": "a", "ts": "bad"}],
        }
        kept_by, skipped = ti.usable_proposals(by)
        self.assertEqual(list(kept_by), ["b"])
        self.assertEqual([e["event_id"] for e in kept_by["b"]], ["p"])
        self.assertEqual(skipped, 2)


if __name__ == "__main__":
    unittest.main()
