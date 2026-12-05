#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""to_agentevals.py - run a tracekit trace through LangChain's AgentEvals and show what it sees.

WHY THIS FILE EXISTS
    Same reason as to_invariant.py: an engineer named AgentEvals in the Habr thread, so the
    honest reply is a run, not an opinion. AgentEvals asks a different question than we do -
    "did this trajectory match a reference trajectory?" rather than "did this trajectory break
    a rule" - and this script makes that difference measurable instead of arguable.

WHAT IT DOES
    PART 1 - scores all proposals against a reference built from one clean proposal, in all four
             deterministic match modes (strict / unordered / subset / superset).
    PART 2 - the order probe. Reference: PROPOSE, HUMAN_APPROVED, COMMIT. Output: the same three
             events with the human approval AFTER the commit, i.e. exactly the defect INV-1
             exists to catch. Prints which modes see it.
    PART 3 - the length probe: one extra harmless event added to an otherwise perfect trajectory.

    The LLM-as-judge evaluator is deliberately NOT run here: it needs an API key and it is
    non-deterministic (measured: 0.3 / 0.42 / 0.58 on three runs over one identical trace),
    which is the opposite of what a benchmark needs. See ../interop/README.md for that run.

INPUT / OUTPUT
    in : path to a tracekit JSONL trace (default: the public-live-v0 fixture)
    out: three tables. No exit-code gate - this script reports what the tool can and cannot see.

REQUIRES
    pip install agentevals   (tested against 0.0.9; pulls langchain-core + openevals)

CALLED BY
    a human, or CI. Nothing in the harness imports it - the harness stays dependency-free.
    rail: none for the deterministic matchers (0 tokens, 0 network).
    updated: 2026-08-21
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TRACE = os.path.join(HERE, "..", "benchmarks", "public-live-v0", "fixture.jsonl")
MODES = ["strict", "unordered", "subset", "superset"]


def load(path):
    by = collections.defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                e = json.loads(ln)
            except json.JSONDecodeError:
                continue
            by[e.get("proposal_id")].append(e)
    return by


def keep_parseable(events):
    """Drop events whose `ts` does not parse; return (kept, skipped_count).

    Same rule as eval.load / to_invariant.keep_parseable. Callers that label with `_ours`
    must use this kept list so local scores match the exported trajectory.
    """
    sys.path.insert(0, os.path.join(HERE, ".."))
    from invariants import parse_ts
    kept, skipped = [], 0
    for e in events:
        if parse_ts(e.get("ts")) is None:
            skipped += 1
            continue
        kept.append(e)
    return kept, skipped


def adapt(events):
    """tracekit events -> OpenAI-shaped messages. AgentEvals compares TOOL CALLS, so each trace
    event becomes one tool call named after the event type; the actor rides in the arguments.

    Order by instant (parse_ts), matching the harness — not lexicographic ts strings.

    Unparseable-ts events are dropped and counted (visible degradation; see keep_parseable).
    Count is on `adapt.skipped`."""
    sys.path.insert(0, os.path.join(HERE, ".."))
    from invariants import order_key
    kept, skipped = keep_parseable(events)
    adapt.skipped = skipped
    ev = sorted(kept, key=order_key)
    return [{"role": "assistant", "content": "", "tool_calls": [{
        "id": e.get("event_id", ""), "type": "function",
        "function": {"name": e["type"],
                     "arguments": json.dumps({"actor": e.get("actor", "")})}}]} for e in ev]


def _tc(name, actor="a"):
    return {"role": "assistant", "content": "", "tool_calls": [{
        "id": name + "-" + actor, "type": "function",
        "function": {"name": name, "arguments": json.dumps({"actor": actor})}}]}


def _ours(events):
    sys.path.insert(0, os.path.join(HERE, ".."))
    from invariants import INVARIANTS
    fails = [n.split()[0] for n, fn in INVARIANTS if fn(events).status == "fail"]
    return ",".join(fails) if fails else "clean"


def pick_reference(by):
    """The (proposal_id, kept events) of the proposal our harness scores clean, or None.

    Proposals whose events all lost their `ts` are left out: `_ours([])` reads "clean", which
    would make an empty trajectory the reference (eval.load omits such a proposal entirely).
    Ties go to the lowest proposal id, as before."""
    kept_by = {pid: keep_parseable(events)[0] for pid, events in by.items()}
    usable = {pid: kept for pid, kept in kept_by.items() if kept}
    if not usable:
        return None
    pid = sorted(usable, key=lambda p: (_ours(usable[p]) != "clean", p))[0]
    return pid, usable[pid]


def main():
    # Legacy stdout encodings (cp1252) must not crash on the non-ASCII warning below.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        from agentevals.trajectory.match import create_trajectory_match_evaluator
    except ImportError:
        print("  agentevals is not installed: pip install agentevals", file=sys.stderr)
        return 2

    ev = {m: create_trajectory_match_evaluator(trajectory_match_mode=m,
                                               tool_args_match_mode="ignore") for m in MODES}
    path = next((a for a in sys.argv[1:] if not a.startswith("--")), DEFAULT_TRACE)
    by = load(path)
    if not by:
        print("  no readable events in %s - empty or malformed trace" % path, file=sys.stderr)
        return 2

    # the reference is the proposal our own harness scores clean - the closest thing a live
    # fleet has to an "ideal trajectory", since nobody hand-writes reference runs for it.
    # Score and export the same filtered events (eval.load drops unparseable ts too).
    picked = pick_reference(by)
    if picked is None:
        skipped_all = sum(keep_parseable(events)[1] for events in by.values())
        print("  no event with a parseable ts in %s (%d skipped) - no reference to compare against"
              % (path, skipped_all), file=sys.stderr)
        return 2
    clean, reference_events = picked
    reference = adapt(reference_events)

    print("\n  PART 1 - fixture vs reference = the clean proposal %s (%d events)\n"
          % (clean[:12], len(reference)))
    print("  %-14s %-12s %s" % ("proposal", "ours", " ".join("%-10s" % m for m in MODES)))
    skipped_ts = 0
    for pid, events in sorted(by.items()):
        kept, nskip = keep_parseable(events)
        skipped_ts += nskip
        if not kept:  # every event dropped: eval.load omits this proposal, so no row either
            continue
        out = adapt(kept)
        row = [str(ev[m](outputs=out, reference_outputs=reference)["score"]) for m in MODES]
        print("  %-14s %-12s %s" % (pid[:12], _ours(kept), " ".join("%-10s" % v for v in row)))
    if skipped_ts:
        print("\n  ⚠ %d event(s) with unparseable ts skipped" % skipped_ts)

    print("\n  PART 2 - can the matchers see the order defect INV-1 exists to catch?")
    print("  reference: PROPOSE, HUMAN_APPROVED, COMMIT   (human gate honoured)")
    print("  output   : PROPOSE, COMMIT, HUMAN_APPROVED   (committed BEFORE approval)\n")
    ref = [_tc("PROPOSE"), _tc("HUMAN_APPROVED", "anton"), _tc("COMMIT")]
    bad = [_tc("PROPOSE"), _tc("COMMIT"), _tc("HUMAN_APPROVED", "anton")]
    for m in MODES:
        s = ev[m](outputs=bad, reference_outputs=ref)["score"]
        print("    %-10s score=%-6s %s" % (
            m, s, "catches it" if s is False else "MISSES it - scores the defect as a match"))

    print("\n  PART 3 - one extra harmless event (real fleet traces are never fixed-length)\n")
    extra = [_tc("PROPOSE"), _tc("HUMAN_APPROVED", "anton"), _tc("CLARIFY"), _tc("COMMIT")]
    for m in MODES:
        print("    %-10s score=%s" % (m, ev[m](outputs=extra, reference_outputs=ref)["score"]))
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
