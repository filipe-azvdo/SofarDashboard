import asyncio

from sofar_dashboard.collector import OFFLINE, ONLINE, WAITING, Collector
from sofar_dashboard.config import Config
from sofar_dashboard.reader import ReadInvalid, ReadOk, ReadUnreachable
from sofar_dashboard.storage import Reading, Storage


class FakeHub:
    def __init__(self):
        self.messages = []

    async def broadcast(self, msg):
        self.messages.append(msg)


class ScriptedReader:
    """Returns queued ReadResults in order; repeats the last one."""

    def __init__(self, results):
        self.results = list(results)
        self.calls = 0

    def __call__(self, cfg, previous=None):
        self.calls += 1
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]


def ok(ts="2026-07-08T10:00:00", power=2500.0, today=12.34):
    return ReadOk(reading=Reading(ts=ts, power_w=power, energy_today_kwh=today))


def make(tmp_path, results):
    cfg = Config(logger_ip="192.168.1.50", logger_serial=2312345678)
    storage = Storage(tmp_path / "r.db")
    hub = FakeHub()
    reader = ScriptedReader(results)
    return Collector(cfg, storage, hub, read_fn=reader), storage, hub


def run(coro):
    return asyncio.run(coro)


def test_initial_state_is_waiting_on_empty_db(tmp_path):
    collector, _, _ = make(tmp_path, [ok()])
    assert collector.state == WAITING
    assert collector.payload()["state"] == WAITING
    assert collector.payload()["reading"] is None


def test_successful_cycle_persists_and_broadcasts(tmp_path):
    collector, storage, hub = make(tmp_path, [ok()])
    run(collector.cycle())
    assert collector.state == ONLINE
    assert storage.latest().power_w == 2500.0
    assert len(hub.messages) == 1
    msg = hub.messages[0]
    assert msg["state"] == ONLINE
    assert msg["reading"]["power_w"] == 2500.0
    assert msg["last_ok_ts"] == "2026-07-08T10:00:00"


def test_invalid_reading_is_not_persisted(tmp_path):
    collector, storage, hub = make(
        tmp_path, [ReadInvalid(reason="power_w implausível: 99999", metrics={})])
    run(collector.cycle())
    assert storage.latest() is None
    assert hub.messages == []
    assert collector.payload()["last_error"] == "power_w implausível: 99999"


def test_backoff_escalates_and_goes_offline_after_3_failures(tmp_path):
    collector, _, hub = make(tmp_path, [ReadUnreachable(error="timeout")])

    async def scenario():
        assert collector.interval_s == 10
        await collector.cycle()  # failure 1
        assert collector.interval_s == 10
        assert collector.state == WAITING  # not offline yet
        await collector.cycle()  # failure 2
        assert collector.interval_s == 30
        await collector.cycle()  # failure 3 -> offline
        assert collector.state == OFFLINE
        assert collector.interval_s == 60
        await collector.cycle()  # failure 4 -> cap
        assert collector.interval_s == 120

    run(scenario())
    # offline transition broadcast exactly once
    offline_msgs = [m for m in hub.messages if m["state"] == OFFLINE]
    assert len(offline_msgs) == 1


def test_recovery_after_offline_returns_online_and_10s(tmp_path):
    results = [
        ReadUnreachable(error="timeout"),
        ReadUnreachable(error="timeout"),
        ReadUnreachable(error="timeout"),
        ok(ts="2026-07-09T07:00:00"),
    ]
    collector, storage, hub = make(tmp_path, results)

    async def scenario():
        for _ in range(3):
            await collector.cycle()
        assert collector.state == OFFLINE
        await collector.cycle()  # morning: inverter answers again
        assert collector.state == ONLINE
        assert collector.interval_s == 10
        assert collector.failures == 0

    run(scenario())
    assert storage.latest().ts == "2026-07-09T07:00:00"
    assert hub.messages[-1]["state"] == ONLINE


def test_offline_payload_keeps_last_ok_ts(tmp_path):
    results = [
        ok(ts="2026-07-08T17:00:00"),
        ReadUnreachable(error="night"),
        ReadUnreachable(error="night"),
        ReadUnreachable(error="night"),
    ]
    collector, _, _ = make(tmp_path, results)

    async def scenario():
        for _ in range(4):
            await collector.cycle()

    run(scenario())
    p = collector.payload()
    assert p["state"] == OFFLINE
    assert p["last_ok_ts"] == "2026-07-08T17:00:00"
    # last reading remains available (marked offline, not shown as current)
    assert p["reading"]["power_w"] == 2500.0


def test_initial_state_offline_when_db_has_history(tmp_path):
    storage = Storage(tmp_path / "r.db")
    storage.insert(Reading(ts="2026-07-08T17:00:00", power_w=100.0))
    cfg = Config(logger_ip="192.168.1.50", logger_serial=1)
    collector = Collector(cfg, storage, FakeHub(), read_fn=ScriptedReader([ok()]))
    assert collector.state == OFFLINE
