# LESSONS — auto-maintained by scripts/lessons.py

> Machine-owned. Do NOT hand-edit. Changes are overwritten on the next `lessons.py` write.
> Canonical state lives in `.specs/lessons.json`. Edit lessons only via the script.
> promote_threshold=2 distinct features · window_days=45 · quarantine_threshold=2

## Confirmed (load these at Specify/Design)

Corroborated across multiple features. Safe to apply as guidance.

_none_

## Candidates (under observation — do NOT load as guidance yet)

Seen once or not yet corroborated. Tracked, not trusted.

### L-001 — Latency ACs ("within Ns") need a spec-defined measurable proxy (e.g., broadcast happens in the same cycle) declared in the spec, not invented at test time.
- signal: `spec_precision_gap` · recurrence: 1 feature(s) · scope: `spec` · harmful: 0
- features: realtime-dashboard
- evidence: P1-AC2 validation.md (spec)
- last seen: 2026-07-07T22:49:35Z

### L-002 — When an AC enumerates persisted fields, add a round-trip test asserting each named field with a non-null value, not only the None case.
- signal: `spec_precision_gap` · recurrence: 1 feature(s) · scope: `tests` · harmful: 0
- features: realtime-dashboard
- evidence: P2-AC1 tests/test_storage.py (tests)
- last seen: 2026-07-07T22:49:35Z

## Quarantined (failed when applied — ignore)

A confirmed lesson that recurred alongside failure. Kept for the maintainer to review.

_none_
