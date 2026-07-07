from datetime import datetime

from sofar_dashboard.config import Config
from sofar_dashboard.reader import (
    ReadInvalid,
    ReadOk,
    ReadUnreachable,
    read_inverter,
)
from sofar_dashboard.registers import G3
from sofar_dashboard.storage import Reading

NOW = datetime(2026, 7, 8, 10, 30, 0)


def g3_blocks(overrides=None):
    """Raw register values per G3 block, healthy daytime defaults."""
    regs = {a: 0 for start, count in G3.blocks for a in range(start, start + count)}
    regs.update({
        0x0404: 2,       # generating
        0x0418: 41,      # 41 C
        0x0484: 6002,    # 60.02 Hz
        0x0485: 250,     # 2500 W
        0x0584: 3105, 0x0585: 412, 0x0586: 128,
        0x0684: 0, 0x0685: 1234,   # 12.34 kWh today
        0x0686: 0, 0x0687: 54321,  # 5432.1 kWh total
    })
    regs.update(overrides or {})
    return regs


class FakeClient:
    def __init__(self, regs=None, fail=None):
        self.regs = regs or g3_blocks()
        self.fail = fail
        self.disconnected = False

    def read_holding_registers(self, start, count):
        if self.fail:
            raise self.fail
        return [self.regs[start + i] for i in range(count)]

    def disconnect(self):
        self.disconnected = True


def cfg():
    return Config(logger_ip="192.168.1.50", logger_serial=2312345678)


def test_successful_read_builds_reading():
    client = FakeClient()
    result = read_inverter(cfg(), client_factory=lambda c: client, now=NOW)
    assert isinstance(result, ReadOk)
    r = result.reading
    assert r.ts == "2026-07-08T10:30:00"
    assert r.power_w == 2500
    assert r.energy_today_kwh == 12.34
    assert r.energy_total_kwh == 5432.1
    assert r.temp_c == 41
    assert r.pv1_v == 310.5
    assert r.raw["grid_freq_hz"] == 60.02
    assert client.disconnected


def test_connection_error_returns_unreachable():
    def factory(c):
        raise TimeoutError("connection timed out")

    result = read_inverter(cfg(), client_factory=factory, now=NOW)
    assert isinstance(result, ReadUnreachable)
    assert "timed out" in result.error


def test_read_error_returns_unreachable_and_disconnects():
    client = FakeClient(fail=OSError("socket closed"))
    result = read_inverter(cfg(), client_factory=lambda c: client, now=NOW)
    assert isinstance(result, ReadUnreachable)
    assert client.disconnected


def test_power_above_20kw_is_invalid():
    client = FakeClient(g3_blocks({0x0485: 2500}))  # 25000 W
    result = read_inverter(cfg(), client_factory=lambda c: client, now=NOW)
    assert isinstance(result, ReadInvalid)
    assert "power_w" in result.reason


def test_negative_power_is_invalid():
    client = FakeClient(g3_blocks({0x0485: 0xFFFF}))  # -10 W
    result = read_inverter(cfg(), client_factory=lambda c: client, now=NOW)
    assert isinstance(result, ReadInvalid)


def test_implausible_temperature_is_invalid():
    client = FakeClient(g3_blocks({0x0418: 150}))
    result = read_inverter(cfg(), client_factory=lambda c: client, now=NOW)
    assert isinstance(result, ReadInvalid)
    assert "temperatura" in result.reason


def test_energy_today_regression_same_day_is_invalid():
    previous = Reading(ts="2026-07-08T10:29:50", power_w=2400.0,
                       energy_today_kwh=13.0)
    client = FakeClient()  # today = 12.34 < 13.0
    result = read_inverter(cfg(), previous=previous,
                           client_factory=lambda c: client, now=NOW)
    assert isinstance(result, ReadInvalid)
    assert "regrediu" in result.reason


def test_energy_today_lower_on_new_day_is_valid():
    previous = Reading(ts="2026-07-07T18:00:00", power_w=100.0,
                       energy_today_kwh=13.0)
    client = FakeClient()  # today = 12.34, but a different date
    result = read_inverter(cfg(), previous=previous,
                           client_factory=lambda c: client, now=NOW)
    assert isinstance(result, ReadOk)
