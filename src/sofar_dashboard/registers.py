"""Modbus register maps for SOFAR inverters and raw-block decoding.

Sources (community-verified):
- G3 (K-TLX G3): wills106/homeassistant-solax-modbus plugin_sofar.py and
  Nedel124/Sofar_G3_LSW3 (SOFAR G3 External Modbus Protocol V211103).
- G2 (K-TLX): MichaluxPL/Sofar_LSW3 SOFARMap.xml.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    name: str
    address: int
    words: int = 1  # 1 = 16-bit, 2 = 32-bit (high word first)
    scale: float = 1.0
    signed: bool = False


@dataclass(frozen=True)
class RegisterMap:
    name: str
    # (start_address, register_count) blocks to request per read cycle
    blocks: tuple[tuple[int, int], ...]
    fields: tuple[Field, ...]


G3 = RegisterMap(
    name="g3",
    blocks=(
        (0x0404, 0x1D),  # 0x0404-0x0420: state, temperatures
        (0x0484, 0x0B),  # 0x0484-0x048E: freq, active power, grid V/A
        (0x0584, 0x06),  # 0x0584-0x0589: PV1/PV2 V/A/P
        (0x0684, 0x04),  # 0x0684-0x0687: energy today/total (U32)
    ),
    fields=(
        Field("state", 0x0404),
        Field("inverter_temp_c", 0x0418, signed=True),
        Field("heatsink_temp_c", 0x0420, signed=True),
        Field("grid_freq_hz", 0x0484, scale=0.01),
        Field("power_w", 0x0485, scale=10, signed=True),  # 0.01 kW/LSB
        Field("grid_v", 0x048D, scale=0.1),
        Field("grid_a", 0x048E, scale=0.01),
        Field("pv1_v", 0x0584, scale=0.1),
        Field("pv1_a", 0x0585, scale=0.01),
        Field("pv1_w", 0x0586, scale=10),
        Field("pv2_v", 0x0587, scale=0.1),
        Field("pv2_a", 0x0588, scale=0.01),
        Field("pv2_w", 0x0589, scale=10),
        Field("energy_today_kwh", 0x0684, words=2, scale=0.01),
        Field("energy_total_kwh", 0x0686, words=2, scale=0.1),
    ),
)

G2 = RegisterMap(
    name="g2",
    blocks=((0x0000, 0x28),),  # 0x0000-0x0027: everything
    fields=(
        Field("state", 0x0000),
        Field("pv1_v", 0x0006, scale=0.1),
        Field("pv1_a", 0x0007, scale=0.01),
        Field("pv2_v", 0x0008, scale=0.1),
        Field("pv2_a", 0x0009, scale=0.01),
        Field("pv1_w", 0x000A, scale=10),
        Field("pv2_w", 0x000B, scale=10),
        Field("power_w", 0x000C, scale=10, signed=True),
        Field("grid_freq_hz", 0x000E, scale=0.01),
        Field("grid_v", 0x000F, scale=0.1),
        Field("grid_a", 0x0010, scale=0.01),
        Field("energy_total_kwh", 0x0015, words=2, scale=1),
        Field("energy_today_kwh", 0x0019, scale=0.01),  # 10 Wh/LSB
        Field("heatsink_temp_c", 0x001B, signed=True),
        Field("inverter_temp_c", 0x001C, signed=True),
    ),
)

REGISTER_MAPS: dict[str, RegisterMap] = {"g3": G3, "g2": G2}

# 0x0404 (G3) / 0x0000 (G2) system state values
STATE_NAMES = {
    0: "waiting",
    1: "checking",
    2: "generating",  # grid-connected / normal
    3: "eps",
    4: "recoverable fault",
    5: "permanent fault",
}


def _to_signed(value: int) -> int:
    return value - 0x10000 if value >= 0x8000 else value


def decode(registers: dict[int, int], reg_map: RegisterMap) -> dict[str, float]:
    """Convert raw {address: u16} values into scaled metrics.

    Fields whose registers are absent from `registers` are omitted.
    """
    out: dict[str, float] = {}
    for field in reg_map.fields:
        addrs = range(field.address, field.address + field.words)
        if any(a not in registers for a in addrs):
            continue
        raw = 0
        for a in addrs:
            raw = (raw << 16) | (registers[a] & 0xFFFF)
        if field.signed and field.words == 1:
            raw = _to_signed(raw)
        value = raw * field.scale
        out[field.name] = round(value, 4) if isinstance(value, float) else value
    return out
