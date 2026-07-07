"""SQLite persistence for inverter readings."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    power_w REAL NOT NULL,
    energy_today_kwh REAL,
    energy_total_kwh REAL,
    temp_c REAL,
    pv1_v REAL, pv1_a REAL,
    pv2_v REAL, pv2_a REAL,
    raw_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_readings_ts ON readings(ts);
"""


@dataclass
class Reading:
    ts: str  # ISO-8601 local, e.g. "2026-07-08T10:30:00"
    power_w: float
    energy_today_kwh: float | None = None
    energy_total_kwh: float | None = None
    temp_c: float | None = None
    pv1_v: float | None = None
    pv1_a: float | None = None
    pv2_v: float | None = None
    pv2_a: float | None = None
    raw: dict | None = None


COLUMNS = ("ts", "power_w", "energy_today_kwh", "energy_total_kwh",
           "temp_c", "pv1_v", "pv1_a", "pv2_v", "pv2_a", "raw_json")


class Storage:
    """One connection per call: safe across asyncio loop and API threads."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def insert(self, reading: Reading) -> None:
        row = (
            reading.ts, reading.power_w, reading.energy_today_kwh,
            reading.energy_total_kwh, reading.temp_c,
            reading.pv1_v, reading.pv1_a, reading.pv2_v, reading.pv2_a,
            json.dumps(reading.raw) if reading.raw is not None else None,
        )
        with self._connect() as conn:
            conn.execute(
                f"INSERT INTO readings ({','.join(COLUMNS)}) "
                f"VALUES ({','.join('?' * len(COLUMNS))})", row)

    def latest(self) -> Reading | None:
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT {','.join(COLUMNS)} FROM readings ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return self._to_reading(row) if row else None

    def day(self, date: str) -> list[Reading]:
        """All readings of a local date ('YYYY-MM-DD'), oldest first."""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT {','.join(COLUMNS)} FROM readings "
                "WHERE substr(ts, 1, 10) = ? ORDER BY ts", (date,)).fetchall()
        return [self._to_reading(r) for r in rows]

    def daily_totals(self, year_month: str) -> list[tuple[str, float]]:
        """(date, kWh) per day of a month ('YYYY-MM'), using max energy_today."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT substr(ts, 1, 10) AS d, MAX(energy_today_kwh) "
                "FROM readings WHERE substr(ts, 1, 7) = ? "
                "AND energy_today_kwh IS NOT NULL GROUP BY d ORDER BY d",
                (year_month,)).fetchall()
        return [(d, kwh) for d, kwh in rows]

    @staticmethod
    def _to_reading(row: tuple) -> Reading:
        *values, raw_json = row
        return Reading(*values, raw=json.loads(raw_json) if raw_json else None)
