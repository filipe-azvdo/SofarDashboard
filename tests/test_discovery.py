import socket

from sofar_dashboard.discovery import PORT, PROBE, LoggerInfo, discover, parse_reply


def test_parse_valid_reply():
    info = parse_reply("192.168.1.100,ACCF23112233,2312345678")
    assert info == LoggerInfo(ip="192.168.1.100", mac="ACCF23112233", serial=2312345678)


def test_parse_reply_with_whitespace():
    info = parse_reply(" 192.168.1.100 , ACCF23112233 , 2312345678 ")
    assert info is not None
    assert info.serial == 2312345678


def test_parse_malformed_replies():
    assert parse_reply("") is None
    assert parse_reply("garbage") is None
    assert parse_reply("192.168.1.100,ACCF23112233") is None
    assert parse_reply("192.168.1.100,ACCF23112233,notanumber") is None


class FakeSocket:
    """UDP socket stand-in: yields queued replies, then times out."""

    def __init__(self, replies):
        self._replies = list(replies)
        self.sent = []
        self.closed = False

    def setsockopt(self, *a):
        pass

    def settimeout(self, t):
        self.timeout = t

    def sendto(self, data, addr):
        self.sent.append((data, addr))

    def recvfrom(self, size):
        if not self._replies:
            raise socket.timeout()
        reply = self._replies.pop(0)
        return reply, ("192.168.1.99", PORT)

    def close(self):
        self.closed = True


def test_discover_returns_parsed_loggers():
    sock = FakeSocket([b"192.168.1.100,ACCF23112233,2312345678"])
    result = discover(_sock=sock)
    assert result == [LoggerInfo("192.168.1.100", "ACCF23112233", 2312345678)]
    assert sock.sent == [(PROBE, ("255.255.255.255", PORT))]
    assert sock.closed


def test_discover_no_replies_returns_empty_list():
    sock = FakeSocket([])
    assert discover(_sock=sock) == []
    assert sock.closed


def test_discover_skips_malformed_and_dedupes():
    sock = FakeSocket([
        b"garbage",
        b"192.168.1.100,ACCF23112233,2312345678",
        b"192.168.1.100,ACCF23112233,2312345678",
    ])
    result = discover(_sock=sock)
    assert result == [LoggerInfo("192.168.1.100", "ACCF23112233", 2312345678)]
