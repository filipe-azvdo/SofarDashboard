"""Decoder tests — expected values derived from the community protocol docs:

- G3: SOFAR G3 External Modbus Protocol V211103 (via Nedel124/Sofar_G3_LSW3 and
  wills106/homeassistant-solax-modbus plugin_sofar.py scales)
- G2: MichaluxPL/Sofar_LSW3 SOFARMap.xml ratios
"""

from sofar_dashboard.registers import G2, G3, REGISTER_MAPS, STATE_NAMES, decode


def test_maps_registered():
    assert REGISTER_MAPS["g3"] is G3
    assert REGISTER_MAPS["g2"] is G2


def test_g3_decode_core_metrics():
    raw = {
        0x0404: 2,        # generating
        0x0418: 41,       # 41 C
        0x0484: 6002,     # 60.02 Hz
        0x0485: 250,      # 250 * 10 W = 2500 W
        0x048D: 2213,     # 221.3 V
        0x0584: 3105,     # 310.5 V
        0x0585: 412,      # 4.12 A
        0x0586: 128,      # 1280 W
        0x0684: 0, 0x0685: 1234,   # 12.34 kWh today
        0x0686: 0, 0x0687: 54321,  # 5432.1 kWh total
    }
    m = decode(raw, G3)
    assert m["state"] == 2
    assert m["inverter_temp_c"] == 41
    assert m["grid_freq_hz"] == 60.02
    assert m["power_w"] == 2500
    assert m["grid_v"] == 221.3
    assert m["pv1_v"] == 310.5
    assert m["pv1_a"] == 4.12
    assert m["pv1_w"] == 1280
    assert m["energy_today_kwh"] == 12.34
    assert m["energy_total_kwh"] == 5432.1


def test_g3_u32_high_word():
    # energy_total = (1 << 16 | 34464) * 0.1 = 10000.0 kWh
    m = decode({0x0686: 1, 0x0687: 34464}, G3)
    assert m["energy_total_kwh"] == 10000.0


def test_g3_signed_temperature_and_power():
    m = decode({0x0418: 0xFFF6, 0x0485: 0xFFFF}, G3)
    assert m["inverter_temp_c"] == -10
    assert m["power_w"] == -10  # -1 * 10 W


def test_g3_missing_registers_are_omitted():
    m = decode({0x0485: 100}, G3)
    assert m == {"power_w": 1000}


def test_g3_u32_partial_block_omitted():
    # only high word present -> field omitted, never a wrong value
    m = decode({0x0684: 1}, G3)
    assert "energy_today_kwh" not in m


def test_g2_decode_core_metrics():
    raw = {
        0x0000: 2,
        0x0006: 3105,   # 310.5 V
        0x0007: 412,    # 4.12 A
        0x000A: 128,    # 1280 W
        0x000C: 250,    # 2500 W
        0x000E: 6002,   # 60.02 Hz
        0x0015: 0, 0x0016: 5432,  # 5432 kWh total (ratio 1)
        0x0019: 1234,   # 1234 * 10 Wh = 12.34 kWh
        0x001C: 41,
    }
    m = decode(raw, G2)
    assert m["state"] == 2
    assert m["pv1_v"] == 310.5
    assert m["pv1_a"] == 4.12
    assert m["pv1_w"] == 1280
    assert m["power_w"] == 2500
    assert m["grid_freq_hz"] == 60.02
    assert m["energy_total_kwh"] == 5432
    assert m["energy_today_kwh"] == 12.34
    assert m["inverter_temp_c"] == 41


def test_state_names_cover_normal_operation():
    assert STATE_NAMES[2] == "generating"
    assert STATE_NAMES[0] == "waiting"


def test_g3_blocks_cover_all_fields():
    covered = set()
    for start, count in G3.blocks:
        covered.update(range(start, start + count))
    for f in G3.fields:
        for a in range(f.address, f.address + f.words):
            assert a in covered, f"{f.name} register {hex(a)} not requested by any block"


def test_g2_blocks_cover_all_fields():
    covered = set()
    for start, count in G2.blocks:
        covered.update(range(start, start + count))
    for f in G2.fields:
        for a in range(f.address, f.address + f.words):
            assert a in covered, f"{f.name} register {hex(a)} not requested by any block"
