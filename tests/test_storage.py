from sofar_dashboard.storage import Reading, Storage


def make_reading(ts, power=1500.0, today=5.5, **kw):
    return Reading(ts=ts, power_w=power, energy_today_kwh=today,
                   energy_total_kwh=1234.5, temp_c=40.0, **kw)


def test_empty_db_latest_is_none(tmp_path):
    st = Storage(tmp_path / "r.db")
    assert st.latest() is None
    assert st.day("2026-07-08") == []
    assert st.daily_totals("2026-07") == []


def test_insert_and_latest(tmp_path):
    st = Storage(tmp_path / "r.db")
    st.insert(make_reading("2026-07-08T10:00:00", power=1000.0))
    st.insert(make_reading("2026-07-08T10:00:10", power=1100.0,
                           raw={"pv1_w": 600}))
    latest = st.latest()
    assert latest is not None
    assert latest.ts == "2026-07-08T10:00:10"
    assert latest.power_w == 1100.0
    assert latest.energy_total_kwh == 1234.5
    assert latest.raw == {"pv1_w": 600}


def test_day_filters_by_date(tmp_path):
    st = Storage(tmp_path / "r.db")
    st.insert(make_reading("2026-07-07T15:00:00"))
    st.insert(make_reading("2026-07-08T09:00:00", power=500.0))
    st.insert(make_reading("2026-07-08T09:00:10", power=600.0))
    day = st.day("2026-07-08")
    assert [r.power_w for r in day] == [500.0, 600.0]
    assert st.day("2026-07-06") == []


def test_daily_totals_uses_max_energy_today(tmp_path):
    st = Storage(tmp_path / "r.db")
    st.insert(make_reading("2026-07-07T10:00:00", today=3.0))
    st.insert(make_reading("2026-07-07T17:00:00", today=12.5))
    st.insert(make_reading("2026-07-08T10:00:00", today=4.2))
    st.insert(make_reading("2026-06-30T10:00:00", today=9.9))
    assert st.daily_totals("2026-07") == [("2026-07-07", 12.5), ("2026-07-08", 4.2)]


def test_data_survives_reopen(tmp_path):
    """DASH-07: restart preserves history, no loss or duplication."""
    path = tmp_path / "r.db"
    st1 = Storage(path)
    st1.insert(make_reading("2026-07-08T10:00:00"))
    st2 = Storage(path)  # simulates collector restart
    assert len(st2.day("2026-07-08")) == 1
    st2.insert(make_reading("2026-07-08T10:00:10"))
    assert len(st2.day("2026-07-08")) == 2


def test_optional_fields_roundtrip_none(tmp_path):
    st = Storage(tmp_path / "r.db")
    st.insert(Reading(ts="2026-07-08T10:00:00", power_w=0.0))
    latest = st.latest()
    assert latest.energy_today_kwh is None
    assert latest.pv1_v is None
    assert latest.raw is None
