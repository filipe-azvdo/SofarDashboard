# Validation Report — realtime-dashboard

- **Date**: 2026-07-07
- **Spec**: `.specs/features/realtime-dashboard/spec.md`
- **Diff range**: fa33e26..HEAD (10 commits, entire feature; repo created for this feature)
- **Verifier**: independent sub-agent (author ≠ verifier, evidence-or-zero)
- **Known context**: live hardware unavailable (night). Register map values sourced from community projects (documented spec assumption, live verification pending) — noted, not counted as a gap.

---

## Task Completion (T1–T11)

| Task | Deliverable | Evidence | Status |
| ---- | ----------- | -------- | ------ |
| T1 Scaffold | src/, tests/, web/, pyproject | `python -c "import sofar_dashboard"` → "import ok"; commit 1587bd1 lineage from initial | ✅ |
| T2 Config | `src/sofar_dashboard/config.py` | tests/test_config.py (5 tests): defaults, round-trip, invalid JSON, non-object, unknown field | ✅ |
| T3 Registers | `src/sofar_dashboard/registers.py` (G3+G2 maps, decode) | tests/test_registers.py (10 tests) incl. scales 0.01 kWh / 0.1 V, U32, signed, block coverage | ✅ |
| T4 Discovery | `src/sofar_dashboard/discovery.py` + `__main__` CLI (discovery.py:54) | tests/test_discovery.py (6 tests): valid/malformed parse, timeout → empty list, dedupe | ✅ |
| T5 Storage | `src/sofar_dashboard/storage.py` (WAL: storage.py:55) | tests/test_storage.py (6 tests): insert/latest/day/daily_totals, reopen, empty → None | ✅ |
| T6 Reader | `src/sofar_dashboard/reader.py` (Ok/Invalid/Unreachable) | tests/test_reader.py (8 tests): ok, timeout, bounds, regression | ✅ |
| T7 Collector | `src/sofar_dashboard/collector.py` (10→30→60→120s, OFFLINE at 3) | tests/test_collector.py (7 tests): persist+broadcast, backoff, offline, recovery, invalid-not-persisted | ✅ |
| T8 API REST | `src/sofar_dashboard/server.py` `/api/current`, `/api/day/{date}`, `/api/months/{ym}`, static mount (server.py:102-103) | tests/test_server.py:24-109 happy + empty + 400 + offline | ✅ |
| T9 WebSocket | Hub (server.py:23-37) + `/ws/live` (server.py:89-100) | tests/test_server.py:112-143 (3 WS tests) | ✅ |
| T10 Frontend | `web/index.html`, `app.js` (264 loc), `style.css`, vendored `web/vendor/chart.umd.js` | Build gate green; waiting/offline/stale rendering present (web/app.js:31-58); manual UI verification per approved coverage matrix | ✅ |
| T11 Entrypoint | `run.py` (discovery-if-unconfigured run.py:22-35, uvicorn run.py:39), `README.md` (89 lines) | Build gate green (import + suite) | ✅ |

---

## Spec-Anchored Acceptance Criteria

Legend: PASS = asserted value matches spec outcome. Note (T10 matrix): frontend layer has no tests by approved coverage matrix; API-level evidence accepted for data correctness, UI rendering verified manually.

| # | Criterion | Spec outcome | Evidence (file:line + assertion) | Result |
| - | --------- | ------------ | -------------------------------- | ------ |
| P1-AC1 | Read succeeds → show AC power (W), energy today (kWh), energy total (kWh), inverter temp, with timestamp | All five values exposed | tests/test_reader.py:56-60 `r.ts == "2026-07-08T10:30:00"`, `r.power_w == 2500`, `r.energy_today_kwh == 12.34`, `r.energy_total_kwh == 5432.1`, `r.temp_c == 41`; API: tests/test_server.py:43-45 `body["reading"]["power_w"] == 2500.0`, `body["last_ok_ts"] == "2026-07-08T12:00:00"` | PASS |
| P1-AC2 | New reading → dashboard updates without reload within 5s | Broadcast pushed to connected WS clients at read time | tests/test_server.py:121-132 `msg["reading"]["power_w"] == 3210.0` after `hub.broadcast`; tests/test_collector.py:57-61 `len(hub.messages) == 1`, `msg["state"] == ONLINE` (broadcast in the same cycle as the read → ≪ 5s) | PASS (spec-precision note: "5s" is not asserted as a numeric latency; broadcast-at-read-time makes it structurally immediate) |
| P1-AC3 | Inverter unreachable → show "Offline" + last successful read time, no stale values as current | state=offline, last_ok_ts preserved | tests/test_collector.py:132-136 `p["state"] == OFFLINE`, `p["last_ok_ts"] == "2026-07-08T17:00:00"`; tests/test_server.py:56-57 `body["state"] == "offline"`, `body["last_ok_ts"] == "2026-07-08T17:30:00"`. "Not shown as current" enforced in UI (web/app.js:33-38 `stale` → "—" tiles; manual per matrix) | PASS |
| P1-AC4 | Inverter answers again (morning) → collection resumes automatically | ONLINE, failures=0, interval back to 10s | tests/test_collector.py:108-115 `collector.state == ONLINE`, `collector.interval_s == 10`, `collector.failures == 0`, `storage.latest().ts == "2026-07-09T07:00:00"` | PASS |
| P2-AC1 | Every reading persisted to SQLite (ts, power, energy-day, energy-total, temp, string V/A) | Row written per successful read with all fields | tests/test_collector.py:56 `storage.latest().power_w == 2500.0`; tests/test_storage.py:23-26 `latest.ts`, `power_w`, `energy_total_kwh == 1234.5`, `raw == {"pv1_w": 600}`; schema has pv1/pv2 V/A columns (storage.py:18-19); reader populates them (tests/test_reader.py:61 `r.pv1_v == 310.5`) | PASS (spec-precision note: non-None pv1_v/pv2_a values are not round-tripped through SQLite in any assertion — only the None round-trip, tests/test_storage.py:64) |
| P2-AC2 | Dashboard open → chart of today's power since dawn | Day endpoint returns ordered readings | tests/test_server.py:73-75 `body["kwh"] == 8.5`, `[r["power_w"] ...] == [500.0, 2500.0]` (ordered oldest-first); tests/test_storage.py:35 `[r.power_w for r in day] == [500.0, 600.0]`. Chart render: manual per matrix | PASS |
| P2-AC3 | Collector restart → history intact (no loss/duplication) | Reopen preserves rows, insert continues | tests/test_storage.py:48-56 `len(st2.day(...)) == 1` after reopen, `== 2` after new insert | PASS |
| P3-AC1 | Select previous day → power curve + day total kWh | /api/day/{date} returns readings + kwh | tests/test_server.py:73-75 `body["date"] == "2026-07-08"`, `body["kwh"] == 8.5`, readings list | PASS (API-level; UI manual per matrix) |
| P3-AC2 | Monthly view → bar chart kWh/day | /api/months/{ym} returns per-day totals | tests/test_server.py:100-103 `body["days"] == [{"date": "2026-07-07", "kwh": 11.2}, {"date": "2026-07-08", "kwh": 8.5}]` | PASS (API-level; UI manual per matrix) |

**Score: 9/9 ACs PASS, 2 spec-precision notes (non-blocking).**

---

## Edge Cases

| Edge case | Evidence | Result |
| --------- | -------- | ------ |
| Sporadic error/timeout → retry next cycle, no hang/pile-up | tests/test_collector.py:77-80 failure 1 keeps `interval_s == 10`, state unchanged (retries next cycle); backoff caps at 120 (tests/test_collector.py:86-87); loop catches exceptions (collector.py:79-82) | ✅ |
| Implausible values (negative power, energy-day regression) → discard/log, not plotted | tests/test_reader.py:82-109 (`>20kW`, negative, temp 150, regression → `ReadInvalid`); tests/test_collector.py:64-70 `storage.latest() is None`, `hub.messages == []` (not persisted → not plotted) | ✅ |
| Dashboard opened with empty DB → friendly "waiting" state, no errors | tests/test_server.py:28-32 `status_code == 200`, `body["state"] == "waiting"`, `body["reading"] is None`; WS: tests/test_server.py:117-118. UI text "aguardando primeira leitura…" (web/app.js:49, manual) | ✅ |
| Machine sleeps/restarts → easy restart, resumes from current point | run.py:20-39 single-command entrypoint (`python run.py`); data resume proven by tests/test_storage.py:48-56; README covers Windows power config (T11, build-gate layer per matrix) | ✅ |

---

## Discrimination Sensor (3 mutations, all reverted)

| # | Mutation (file:line) | Description | Result |
| - | -------------------- | ----------- | ------ |
| M1 | src/sofar_dashboard/reader.py:13 | `MAX_POWER_W = 20_000` → `1_000_000_000` (upper plausibility bound effectively disabled) | **KILLED** — tests/test_reader.py::test_power_above_20kw_is_invalid (1 failed, 53 passed) |
| M2 | src/sofar_dashboard/collector.py:71 | `failures >= offline_after_failures` → `>` (never reaches OFFLINE at threshold) | **KILLED** — test_backoff_escalates_and_goes_offline_after_3_failures, test_recovery_after_offline_returns_online_and_10s, test_offline_payload_keeps_last_ok_ts (3 failed, 51 passed) |
| M3 | src/sofar_dashboard/registers.py:108 | U32 decode word order swapped (`for a in addrs` → `reversed(addrs)`) | **KILLED** — test_g3_decode_core_metrics, test_g3_u32_high_word, test_g2_decode_core_metrics, test_successful_read_builds_reading, test_energy_today_regression_same_day_is_invalid (5 failed, 49 passed) |

**Sensor: 3/3 killed.** Each mutation reverted via `git checkout --`; `git status` clean after each and at end.

---

## Code Quality

| Check | Assessment | Evidence |
| ----- | ---------- | -------- |
| Minimum code | Yes — 8 small modules, each maps to one task; no speculative abstraction (Hub is 15 lines, storage opens per-call instead of a pool) | src/sofar_dashboard/* (largest file server.py, 105 lines) |
| Surgical / no scope creep | Yes, one minor observation: `STATE_NAMES` (registers.py:83-90) is referenced only by tests, not production code. 7 lines of documented protocol constants; likely intended for future UI use. Non-blocking. | grep: only tests/test_registers.py:8,90-91 use it |
| Tests map to requirements | Yes — every test traces to an AC, edge case, or task Done-when (docstrings cite DASH-02, DASH-07 explicitly: tests/test_server.py:122, tests/test_storage.py:49). No unclaimed tests found. | tests/* reviewed in full |
| Per-layer coverage per matrix | Domain unit 1:1 with ACs (reader 8, collector 7, registers 10); storage key paths + restart (6); API/WS integration happy + edge (empty DB, offline) + error (400 day, 400 month) (12); frontend none (approved) | tests/test_server.py:86-90,106-109 (error paths) |
| Guidelines | "none — strong defaults applied" (repo new, per tasks.md matrix header) | tasks.md:18 |

---

## Gate Check

| Item | Value |
| ---- | ----- |
| Command | `.\.venv\Scripts\python.exe -m pytest -q` (from repo root) |
| Result | **54 passed, 0 failed, 1 warning** (starlette TestClient deprecation, third-party) in ~0.7s |
| Tests before feature | 0 (new repo) |
| Delta | +54 |
| Build gate | `python -c "import sofar_dashboard"` → OK |
| Working tree at end | clean (`git status --short` empty) |

Per-file: test_config 5, test_registers 10, test_discovery 6, test_storage 6, test_reader 8, test_collector 7, test_server 12.

---

## Fix Plans

None required. Two non-blocking spec-precision notes (optional hardening, not gaps):

1. **P1-AC2 latency**: the "≤ 5s" bound is architectural (broadcast happens in the same cycle as the read), not numerically asserted. A test asserting broadcast occurs before `cycle()` returns already exists implicitly (tests/test_collector.py:52-61); a wall-clock assertion would add little.
2. **P2-AC1 pv fields**: add one storage round-trip assertion with non-None `pv1_v/pv1_a/pv2_v/pv2_a` values (extend tests/test_storage.py::test_insert_and_latest) to close the last untested column path.

---

## Requirement Traceability Update

| Requirement ID | Story | Status |
| -------------- | ----- | ------ |
| DASH-01 | P1: leitura + exibição tempo real | **Verified** (tests/test_reader.py:51-63; tests/test_server.py:35-45) |
| DASH-02 | P1: atualização automática (WebSocket) | **Verified** (tests/test_server.py:121-132; tests/test_collector.py:52-61) |
| DASH-03 | P1: estado Offline (noite) | **Verified** (tests/test_collector.py:118-136; tests/test_server.py:48-57) |
| DASH-04 | P1: retomada automática de manhã | **Verified** (tests/test_collector.py:95-115) |
| DASH-05 | P2: persistência SQLite | **Verified** (tests/test_storage.py:16-26; tests/test_collector.py:52-56) |
| DASH-06 | P2: gráfico do dia | **Verified** (API: tests/test_server.py:68-75; UI manual per matrix) |
| DASH-07 | P2: resiliência a reinício | **Verified** (tests/test_storage.py:48-56) |
| DASH-08 | P3: navegação dias anteriores | **Verified** (tests/test_server.py:68-90) |
| DASH-09 | P3: visão mensal kWh/dia | **Verified** (tests/test_server.py:93-109) |
| DASH-10 | Edge: descarte de leituras inválidas | **Verified** (tests/test_reader.py:82-109; tests/test_collector.py:64-70) |

---

## Summary

**Overall: Ready.**

- 9/9 acceptance criteria PASS with spec-matching asserted values; 4/4 edge cases covered.
- Gate: 54/54 tests pass (delta +54 from empty repo); import/build gate OK.
- Discrimination sensor: 3/3 mutations killed (reader bound, collector offline threshold, U32 decode).
- All 11 tasks complete with commits matching the plan.
- Documented residual risk (per spec assumption, not a gap): register map addresses/scales come from community sources and await live-hardware verification with sun; the decoder tests pin the *documented* protocol, not the physical device.
