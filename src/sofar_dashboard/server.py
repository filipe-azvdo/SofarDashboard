"""FastAPI app: REST API + static dashboard, collector as background task."""

from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from .collector import Collector
from .config import Config
from .storage import Storage

WEB_DIR = Path(__file__).resolve().parent.parent.parent / "web"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")


class RevalidatingStaticFiles(StaticFiles):
    """Serve assets with Cache-Control: no-cache so the browser revalidates
    via ETag on every load — a dashboard update is picked up without a hard
    refresh, while unchanged files still return a cheap 304."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


class Hub:
    """Fan-out of collector payloads to connected WebSocket clients (T9)."""

    def __init__(self):
        self.clients: set = set()

    async def broadcast(self, msg: dict) -> None:
        dead = []
        for ws in self.clients:
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


def create_app(cfg: Config, storage: Storage | None = None,
               start_collector: bool = True) -> FastAPI:
    storage = storage or Storage(cfg.db_path)
    hub = Hub()
    collector = Collector(cfg, storage, hub)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(collector.run()) if start_collector else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="SOFAR Dashboard", lifespan=lifespan)
    app.state.cfg = cfg
    app.state.storage = storage
    app.state.collector = collector
    app.state.hub = hub

    @app.get("/api/current")
    def current() -> dict:
        payload = collector.payload()
        if cfg.logger_ip is None or cfg.logger_serial is None:
            payload["config_error"] = (
                "logger_ip/logger_serial ausentes no config.json — "
                "rode: python -m sofar_dashboard.discovery")
        return payload

    @app.get("/api/day/{date}")
    def day(date: str) -> dict:
        if not DATE_RE.match(date):
            raise HTTPException(status_code=400, detail="data deve ser YYYY-MM-DD")
        readings = storage.day(date)
        kwh = max((r.energy_today_kwh or 0.0) for r in readings) if readings else 0.0
        return {
            "date": date,
            "kwh": kwh,
            "readings": [asdict(r) for r in readings],
        }

    @app.get("/api/months/{ym}")
    def months(ym: str) -> dict:
        if not MONTH_RE.match(ym):
            raise HTTPException(status_code=400, detail="mês deve ser YYYY-MM")
        return {
            "month": ym,
            "days": [{"date": d, "kwh": kwh} for d, kwh in storage.daily_totals(ym)],
        }

    @app.websocket("/ws/live")
    async def ws_live(ws: WebSocket):
        await ws.accept()
        hub.clients.add(ws)
        try:
            await ws.send_json(collector.payload())
            while True:
                await ws.receive_text()  # keepalive; client messages ignored
        except WebSocketDisconnect:
            pass
        finally:
            hub.clients.discard(ws)

    if WEB_DIR.is_dir():
        app.mount("/", RevalidatingStaticFiles(directory=WEB_DIR, html=True), name="web")

    return app
