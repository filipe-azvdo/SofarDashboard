"""Find Solarman dataloggers (LSW-3/LSE-3) on the LAN via UDP broadcast.

Loggers answer the ASCII probe "WIFIKIT-214028-READ" on UDP port 48899
with "ip,mac,serial" (e.g. "192.168.1.100,ACCF23112233,2312345678").
Note: the logger is powered by the inverter — at night nothing answers.
"""

from __future__ import annotations

import socket
from dataclasses import dataclass

PROBE = b"WIFIKIT-214028-READ"
PORT = 48899


@dataclass(frozen=True)
class LoggerInfo:
    ip: str
    mac: str
    serial: int


def parse_reply(text: str) -> LoggerInfo | None:
    parts = [p.strip() for p in text.split(",")]
    if len(parts) != 3:
        return None
    ip, mac, serial = parts
    if not serial.isdigit():
        return None
    return LoggerInfo(ip=ip, mac=mac, serial=int(serial))


def discover(timeout: float = 3.0, broadcast: str = "255.255.255.255", _sock=None) -> list[LoggerInfo]:
    sock = _sock or socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    found: dict[str, LoggerInfo] = {}
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(timeout)
        sock.sendto(PROBE, (broadcast, PORT))
        while True:
            try:
                data, _addr = sock.recvfrom(1024)
            except socket.timeout:
                break
            info = parse_reply(data.decode("ascii", errors="replace"))
            if info is not None:
                found[info.ip] = info
    finally:
        sock.close()
    return list(found.values())


if __name__ == "__main__":
    loggers = discover()
    if not loggers:
        print("Nenhum datalogger respondeu. O inversor está ligado (dia/sol)?")
    for lg in loggers:
        print(f"IP: {lg.ip}  MAC: {lg.mac}  Serial: {lg.serial}")
