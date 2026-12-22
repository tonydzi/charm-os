## [Unreleased]
### Docs
- Docs now say what ships (ledger, RDR loop, trace scorer) and what is planned (second brain, contact layer).


## [0.5.5] - 2026-12-12
### Added
- **A reject-resolution safety invariant** added to the consensus-safety benchmark scorecard and methodology. Thanks @NginxL (#18).

### Fixed
- **turnstate: a lost hook offset no longer re-reads the transcript.** The per-session offset
  file lives in the temp dir; when it is gone (for example after a reboot) the hook now resumes
  from the ledger's `MAX(byte_end)` for that session instead of byte 0, so it does not write a
  duplicate, oversized row (`test_lost_offset.py`, second case of #3).

### Planned
- Second Brain reference implementation (vault + RAG + reranker).
- Graph / associative recall layer with entity-vs-theme gating.
- C(H+A)RM relationship layer (humans + agents as contacts).
- Import pipelines and skills library.

## [0.5.4] - 2026-12-05

### Fixed
- eval-harness, rdr: output no longer crashes on a legacy stdout encoding. Thanks to @iyazici00 (#12), who fixed #8.
- eval-harness: `ts` is compared as an instant (offsets, fractional seconds), not as a string; events with an unparseable `ts` are skipped and counted. Thanks to @Beehtrix (#11).

## [0.5.3] - 2026-11-28

### Added
- Claude Code marketplace entry with the TurnState hook, `rdr` and `agent-trace-eval`.

### Fixed
- **plugin: the repo root is now the plugin**, so the TurnState hook script ships with it.

### Docs
- PRIVACY lists the working directory and project name the TurnState hook stores.
- README: human-first top, then the setup protocol for AI agents.

## [0.5.2] - 2026-11-06

### Fixed
- **turnstate: a skipped transcript tail is backfilled.** When the hook skipped a long tail, it
  stayed skipped on every later turn; the backfill now ingests it and moves the hook offset
  forward, but only up to the last complete record, so a half-written line is never lost.
- **eval-harness degrades visibly.** When a check cannot run, the report says so instead of
  looking like a pass (`test_degrade_visibly.py`).
- Docs: every piece points at the system map (`SYSTEM.md`); README footer wording corrected.

## [0.5.1] - 2026-10-02

### Added
- **"Contributors welcome, and here is what we are missing"** in the README: two scoped issues that
  are free to take, a safety invariant for `modules/eval-harness/` that is not already on our list,
  and a `turnstate` ledger adapter for a harness that is not Claude Code. Comment "claiming this",
  no permission needed, yours for seven days. No CLA and no copyright assignment; every issue and PR
  answered within 48 hours, refusals included.
- **A "read this with AI" entry point**: one click opens the repo in Codex, ChatGPT or Claude with a
  prompt that asks the agent to work out what the framework solves and apply it to the reader's own
  setup, with the raw prompt provided for other models.

### Changed
- The README places this repo inside the governance layer of the wider system, naming its closest
  neighbours, and the docs point at `SYSTEM.md` as the map.
- `0.5.0` was released on 25 August and never written down here; its entry below was backfilled on
  26 September and is marked as recorded after the fact rather than dated to look contemporaneous.

## [0.5.0] - 2026-08-25

### Added
- `modules/eval-harness/` measured against **Invariant Guardrails** and **AgentEvals** — the
  harness now has external reference points instead of only its own word.

### Changed
- interop: absence checks are scoped to the commit under test, so a missing capability is no
  longer blamed on the whole tree.
- i18n: comments, docstrings and docs are English.
- The flagship module was renamed `claude-consensus` -> `claw-consensus`; living links updated.
- Link sweep after the move to the `tonydzi` account.

*Written into this file on 2026-08-29. The release was cut on 25 Aug by the first run of the
weekly release pass and the changelog was not updated with it — run #2 found the same gap in
three repositories and now updates the changelog in the same commit as the release.*

## [0.4.0] - 2026-08-04

### Added
- `modules/eval-harness/` (v0.1.0) — eval & trace harness for multi-agent fleets. Four deterministic
  behavioural invariants (human gate before risky commit, independent verify before commit, no
  duplicate-event storms, escalations resolved), a zero-token evaluator whose exit code is the number
  of failed checks, a provider-neutral JSONL trace schema, and two benchmarks built from six weeks of
  our own production fleet: a readable showcase (`public-live-v0`) and the full 317-event corpus
  (`consensus-safety-v0`). Published results include our own failure: independent verify at 7.7%.
  Sanitisation ships as two deterministic paths (structure-only whitelist, and allowlist curation
  keeping real text); the host role map is local config, never source.
- `AGENTS.md` — determinism and `sanitize.py` are the two load-bearing rules for anyone, human or
  agent, changing this repo.
- `FOR-ROBOTS.md`, changelog categories for auto-generated release notes, and the contributor deal
  inherited from one org-wide `CONTRIBUTING.md` instead of a local copy that shadowed it.

### Note on timing
This module landed on 2026-07-29 and sat in `Unreleased` for six days. Under the release discipline
this repo now follows, a shipped module is a release: the version is cut when the work lands, not
when someone remembers.

## [0.3.0] - 2026-06-28

### Added
- **Module `modules/rdr/`** — the RDR loop as a CLI: `recall` (whole-word search
  over the TurnState ledger + optional notes dir), `research` (emits a Deep-Research
  prompt with recall pre-loaded as context), `memo` (scaffolds a Decision Memo).
  Pure stdlib, zero LLM tokens; builds directly on the TurnState module.
- Module passed an independent adversarial review before publishing; defensive
  parsing of ledger cells, schema-mismatch warning, non-UTF8 tolerance.

## [0.2.0] - 2026-06-28

### Added
- **First runnable module: `modules/turnstate/`** — the always-on memory ledger.
  Per-turn deterministic working-state row written to SQLite, **zero LLM tokens**,
  pure stdlib. Two halves: `turnstate_hook.py` (real-time `Stop`-hook fast path) and
  `turnstate_backfill.py` (idempotent rebuild straight from transcripts + a
  `--check` freshness gate, so the ledger can never silently rot).
- Module `README.md` documenting design, integration, and config.

## [0.1.0] - 2026-06-27

### Added
- Manifest-first V1: vision, architecture overview, and documentation.
- `README.md`, `MANIFESTO.md`.
- `/docs`: architecture, RDR loop, C(H+A)RM category, privacy.
- `/examples`: synthetic-only sample vault and contacts.
- `LICENSE` (Apache-2.0), `.env.example`.

[Unreleased]: https://github.com/tonydzi/charm-os
[0.3.0]: https://github.com/tonydzi/charm-os/releases/tag/v0.3.0
[0.2.0]: https://github.com/tonydzi/charm-os/releases/tag/v0.2.0
[0.1.0]: https://github.com/tonydzi/charm-os/releases/tag/v0.1.0
