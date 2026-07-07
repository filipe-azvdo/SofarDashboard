"""Entrypoint: python run.py

Se config.json não tiver IP/serial do datalogger, tenta descobrir na rede
(só funciona de dia, com o inversor ligado).
"""

import logging

import uvicorn

from sofar_dashboard.config import load_config, save_config
from sofar_dashboard.discovery import discover
from sofar_dashboard.server import create_app

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("run")


def main() -> None:
    cfg = load_config()
    if cfg.logger_ip is None or cfg.logger_serial is None:
        log.info("config.json sem logger_ip/logger_serial — procurando datalogger na rede...")
        loggers = discover()
        if loggers:
            lg = loggers[0]
            cfg.logger_ip, cfg.logger_serial = lg.ip, lg.serial
            save_config(cfg)
            log.info("datalogger encontrado: %s (serial %s) — salvo em config.json",
                     lg.ip, lg.serial)
        else:
            log.warning(
                "nenhum datalogger respondeu (inversor desligado/noite?). "
                "O dashboard sobe mesmo assim; a coleta começa quando houver conexão. "
                "Para tentar de novo: python -m sofar_dashboard.discovery")

    app = create_app(cfg)
    log.info("dashboard em http://localhost:%d", cfg.web_port)
    uvicorn.run(app, host="0.0.0.0", port=cfg.web_port, log_level="warning")


if __name__ == "__main__":
    main()
