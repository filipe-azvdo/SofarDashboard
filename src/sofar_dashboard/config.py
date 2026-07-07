"""Load and save config.json."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

DEFAULT_PATH = Path("config.json")


@dataclass
class Config:
    logger_ip: str | None = None
    logger_serial: int | None = None
    logger_port: int = 8899
    poll_interval_s: int = 10
    max_backoff_s: int = 120
    offline_after_failures: int = 3
    web_port: int = 8080
    db_path: str = "data/readings.db"
    register_map: str = "g3"


class ConfigError(Exception):
    """config.json exists but cannot be used."""


def load_config(path: Path = DEFAULT_PATH) -> Config:
    if not path.exists():
        return Config()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path} não é um JSON válido: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path} deve conter um objeto JSON")
    known = {f.name for f in fields(Config)}
    unknown = set(data) - known
    if unknown:
        raise ConfigError(f"{path} tem campos desconhecidos: {sorted(unknown)}")
    return Config(**data)


def save_config(cfg: Config, path: Path = DEFAULT_PATH) -> None:
    path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
