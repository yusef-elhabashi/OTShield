"""Controlled lab wire protocol: one JSON object per line (UTF-8, newline-terminated).

Only a fixed set of message types is accepted. Messages are size-limited and
never interpreted as commands for the host.
"""
from __future__ import annotations

import json
import socket

MAX_MESSAGE_BYTES = 64 * 1024


class ProtocolError(Exception):
    pass


def send_msg(sock: socket.socket, obj: dict) -> None:
    data = json.dumps(obj, separators=(",", ":"), default=str).encode("utf-8") + b"\n"
    if len(data) > MAX_MESSAGE_BYTES:
        raise ProtocolError("message too large")
    sock.sendall(data)


def recv_msg(sock: socket.socket) -> dict:
    buf = bytearray()
    while True:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buf.extend(chunk)
        if b"\n" in chunk:
            break
        if len(buf) > MAX_MESSAGE_BYTES:
            raise ProtocolError("message too large")
    line = bytes(buf).split(b"\n", 1)[0]
    if not line:
        raise ProtocolError("empty message / connection closed")
    try:
        obj = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ProtocolError(f"malformed message: {e}") from e
    if not isinstance(obj, dict):
        raise ProtocolError("message must be a JSON object")
    return obj
