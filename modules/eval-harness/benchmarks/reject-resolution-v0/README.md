# INV-5 reject-resolution fixture

A wholly synthetic, fictional trace with three proposals and 11 events. It uses only the fields in
`schema/trace-event.schema.json` and invented actors and timestamps.

| Proposal | Events | Expected INV-5 verdict |
| --- | --- | --- |
| `reject-open` | `REJECT`, then independent `VERIFY`, then `COMMIT` | **fail**: no `ACCEPT` or `HUMAN_APPROVED` clears the reject |
| `reject-cleared` | `REJECT`, `ACCEPT`, independent `VERIFY`, then `COMMIT` | **pass**: the latest reject is cleared before commit |
| `reject-no-commit` | `PROPOSE`, `REJECT`, no commit | **n/a**: INV-5 applies only to committed proposals |

All committed proposals are Tier 1 and have an independent verifier, so the expected total failed-check count is
exactly **1**, from `reject-open`.

## Run

From `modules/eval-harness`:

```bash
python3 eval.py benchmarks/reject-resolution-v0/fixture.jsonl \
  --json benchmarks/reject-resolution-v0/scorecard.json
```

The command exits `1` because one invariant check fails; that is the fixture's expected result.
