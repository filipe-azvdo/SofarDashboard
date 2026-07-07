"""One full read of the inverter: connect, read blocks, decode, validate."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .config import Config
from .registers import REGISTER_MAPS, RegisterMap, decode
from .storage import Reading

# Plausibility bounds (spec DASH-10)
MAX_POWER_W = 20_000
MIN_POWER_W = 0
MIN_TEMP_C = -20
MAX_TEMP_C = 120


@dataclass
class ReadOk:
    reading: Reading


@dataclass
class ReadInvalid:
    reason: str
    metrics: dict


@dataclass
class ReadUnreachable:
    error: str


ReadResult = ReadOk | ReadInvalid | ReadUnreachable


def _default_client_factory(cfg: Config):
    from pysolarmanv5 import PySolarmanV5

    return PySolarmanV5(
        cfg.logger_ip, cfg.logger_serial, port=cfg.logger_port,
        mb_slave_id=1, socket_timeout=10, auto_reconnect=False,
    )


def read_inverter(cfg: Config, previous: Reading | None = None,
                  client_factory=_default_client_factory,
                  now: datetime | None = None) -> ReadResult:
    """Open a connection, read all blocks of the configured map, close.

    Connection is per-cycle: the LSW-3 drops idle sockets and competes
    with the Solarman cloud uplink.
    """
    reg_map = REGISTER_MAPS[cfg.register_map]
    try:
        client = client_factory(cfg)
    except Exception as exc:
        return ReadUnreachable(error=str(exc))
    try:
        raw: dict[int, int] = {}
        for start, count in reg_map.blocks:
            values = client.read_holding_registers(start, count)
            raw.update({start + i: v for i, v in enumerate(values)})
    except Exception as exc:
        return ReadUnreachable(error=str(exc))
    finally:
        try:
            client.disconnect()
        except Exception:
            pass

    metrics = decode(raw, reg_map)
    ts = (now or datetime.now()).isoformat(timespec="seconds")
    return _build_result(metrics, ts, previous)


def _build_result(metrics: dict, ts: str, previous: Reading | None) -> ReadResult:
    if "power_w" not in metrics:
        return ReadInvalid(reason="leitura sem power_w", metrics=metrics)

    power = metrics["power_w"]
    if not MIN_POWER_W <= power <= MAX_POWER_W:
        return ReadInvalid(reason=f"power_w implausível: {power}", metrics=metrics)

    temp = metrics.get("inverter_temp_c")
    if temp is not None and not MIN_TEMP_C <= temp <= MAX_TEMP_C:
        return ReadInvalid(reason=f"temperatura implausível: {temp}", metrics=metrics)

    today = metrics.get("energy_today_kwh")
    if (today is not None and previous is not None
            and previous.energy_today_kwh is not None
            and previous.ts[:10] == ts[:10]
            and today < previous.energy_today_kwh):
        return ReadInvalid(
            reason=f"energy_today regrediu: {previous.energy_today_kwh} -> {today}",
            metrics=metrics)

    return ReadOk(reading=Reading(
        ts=ts,
        power_w=power,
        energy_today_kwh=today,
        energy_total_kwh=metrics.get("energy_total_kwh"),
        temp_c=temp,
        pv1_v=metrics.get("pv1_v"), pv1_a=metrics.get("pv1_a"),
        pv2_v=metrics.get("pv2_v"), pv2_a=metrics.get("pv2_a"),
        raw=metrics,
    ))
