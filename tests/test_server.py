from fastapi.testclient import TestClient

from sofar_dashboard.collector import OFFLINE, ONLINE
from sofar_dashboard.config import Config
from sofar_dashboard.server import create_app
from sofar_dashboard.storage import Reading, Storage


def make_app(tmp_path, cfg=None):
    cfg = cfg or Config(logger_ip="192.168.1.50", logger_serial=2312345678,
                        db_path=str(tmp_path / "r.db"))
    storage = Storage(cfg.db_path)
    app = create_app(cfg, storage=storage, start_collector=False)
    return app, storage


def seed_day(storage):
    storage.insert(Reading(ts="2026-07-08T09:00:00", power_w=500.0,
                           energy_today_kwh=1.0))
    storage.insert(Reading(ts="2026-07-08T12:00:00", power_w=2500.0,
                           energy_today_kwh=8.5))


def test_current_waiting_on_empty_db(tmp_path):
    app, _ = make_app(tmp_path)
    with TestClient(app) as client:
        resp = client.get("/api/current")
    assert resp.status_code == 200
    body = resp.json()
    assert body["state"] == "waiting"
    assert body["reading"] is None
    assert "config_error" not in body


def test_current_reflects_online_reading(tmp_path):
    app, storage = make_app(tmp_path)
    seed_day(storage)
    collector = app.state.collector
    collector.state = ONLINE
    collector.last_ok_ts = "2026-07-08T12:00:00"
    with TestClient(app) as client:
        body = client.get("/api/current").json()
    assert body["state"] == "online"
    assert body["reading"]["power_w"] == 2500.0
    assert body["last_ok_ts"] == "2026-07-08T12:00:00"


def test_current_offline_keeps_last_ok_ts(tmp_path):
    app, storage = make_app(tmp_path)
    seed_day(storage)
    collector = app.state.collector
    collector.state = OFFLINE
    collector.last_ok_ts = "2026-07-08T17:30:00"
    with TestClient(app) as client:
        body = client.get("/api/current").json()
    assert body["state"] == "offline"
    assert body["last_ok_ts"] == "2026-07-08T17:30:00"


def test_current_exposes_config_error_when_unconfigured(tmp_path):
    cfg = Config(db_path=str(tmp_path / "r.db"))  # no ip/serial
    app, _ = make_app(tmp_path, cfg=cfg)
    with TestClient(app) as client:
        body = client.get("/api/current").json()
    assert "discovery" in body["config_error"]


def test_day_returns_readings_and_kwh(tmp_path):
    app, storage = make_app(tmp_path)
    seed_day(storage)
    with TestClient(app) as client:
        body = client.get("/api/day/2026-07-08").json()
    assert body["date"] == "2026-07-08"
    assert body["kwh"] == 8.5
    assert [r["power_w"] for r in body["readings"]] == [500.0, 2500.0]


def test_day_empty_date_returns_zero(tmp_path):
    app, _ = make_app(tmp_path)
    with TestClient(app) as client:
        body = client.get("/api/day/2026-07-01").json()
    assert body["kwh"] == 0.0
    assert body["readings"] == []


def test_day_invalid_date_is_400(tmp_path):
    app, _ = make_app(tmp_path)
    with TestClient(app) as client:
        resp = client.get("/api/day/08-07-2026")
    assert resp.status_code == 400


def test_months_returns_daily_totals(tmp_path):
    app, storage = make_app(tmp_path)
    seed_day(storage)
    storage.insert(Reading(ts="2026-07-07T15:00:00", power_w=900.0,
                           energy_today_kwh=11.2))
    with TestClient(app) as client:
        body = client.get("/api/months/2026-07").json()
    assert body["days"] == [
        {"date": "2026-07-07", "kwh": 11.2},
        {"date": "2026-07-08", "kwh": 8.5},
    ]


def test_months_invalid_format_is_400(tmp_path):
    app, _ = make_app(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/months/julho").status_code == 400


def test_ws_sends_current_payload_on_connect(tmp_path):
    app, storage = make_app(tmp_path)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/live") as ws:
            first = ws.receive_json()
    assert first["state"] == "waiting"
    assert first["reading"] is None


def test_ws_receives_hub_broadcast(tmp_path):
    """DASH-02: a new reading reaches connected clients without page reload."""
    app, storage = make_app(tmp_path)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/live") as ws:
            ws.receive_json()  # initial payload
            payload = {"state": "online",
                       "reading": {"power_w": 3210.0}, "last_ok_ts": "x"}
            client.portal.call(app.state.hub.broadcast, payload)
            msg = ws.receive_json()
    assert msg["state"] == "online"
    assert msg["reading"]["power_w"] == 3210.0


def test_static_assets_sent_with_no_cache(tmp_path):
    """Dashboard updates must be picked up without a hard refresh."""
    app, _ = make_app(tmp_path)
    with TestClient(app) as client:
        resp = client.get("/app.js")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-cache"


def test_ws_disconnect_does_not_break_hub(tmp_path):
    app, _ = make_app(tmp_path)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/live") as ws:
            ws.receive_json()
        # client gone: broadcast must not raise and must prune the socket
        client.portal.call(app.state.hub.broadcast, {"state": "online"})
        client.portal.call(app.state.hub.broadcast, {"state": "online"})
    assert app.state.hub.clients == set()
