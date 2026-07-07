"""Polling loop: read -> validate -> persist -> broadcast, with night backoff."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict

from .config import Config
from .reader import ReadInvalid, ReadOk, ReadUnreachable, read_inverter
from .storage import Storage

log = logging.getLogger(__name__)

ONLINE = "online"
OFFLINE = "offline"
WAITING = "waiting"


class Collector:
    def __init__(self, cfg: Config, storage: Storage, hub, read_fn=read_inverter):
        self.cfg = cfg
        self.storage = storage
        self.hub = hub
        self.read_fn = read_fn
        self.failures = 0
        self.state = WAITING if storage.latest() is None else OFFLINE
        self.last_ok_ts: str | None = None
        self.last_error: str | None = None

    @property
    def interval_s(self) -> int:
        """10s -> 30s -> 60s -> 120s (cap) as failures accumulate."""
        poll = self.cfg.poll_interval_s
        if self.failures <= 1:
            return poll
        if self.failures == 2:
            return min(poll * 3, self.cfg.max_backoff_s)
        if self.failures == 3:
            return min(poll * 6, self.cfg.max_backoff_s)
        return self.cfg.max_backoff_s

    def payload(self) -> dict:
        latest = self.storage.latest()
        return {
            "state": self.state,
            "last_ok_ts": self.last_ok_ts or (latest.ts if latest else None),
            "last_error": self.last_error,
            "interval_s": self.interval_s,
            "reading": asdict(latest) if latest else None,
        }

    async def cycle(self) -> None:
        previous = self.storage.latest()
        result = await asyncio.to_thread(self.read_fn, self.cfg, previous)

        if isinstance(result, ReadOk):
            self.failures = 0
            self.state = ONLINE
            self.last_ok_ts = result.reading.ts
            self.last_error = None
            self.storage.insert(result.reading)
            await self.hub.broadcast(self.payload())
        elif isinstance(result, ReadInvalid):
            # Inverter answered with garbage: discard, stay in current state.
            log.warning("leitura descartada: %s", result.reason)
            self.last_error = result.reason
        elif isinstance(result, ReadUnreachable):
            self.failures += 1
            self.last_error = result.error
            if self.failures >= self.cfg.offline_after_failures and self.state != OFFLINE:
                self.state = OFFLINE
                log.info("inversor offline (%d falhas): %s", self.failures, result.error)
                await self.hub.broadcast(self.payload())

    async def run(self) -> None:
        log.info("coletor iniciado (intervalo %ss)", self.cfg.poll_interval_s)
        while True:
            try:
                await self.cycle()
            except Exception:
                log.exception("erro inesperado no ciclo de coleta")
            await asyncio.sleep(self.interval_s)
