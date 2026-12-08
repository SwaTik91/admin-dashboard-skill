"""Проверка IP из логов: обратный DNS и прямой запрос."""

from __future__ import annotations

import socket


def verify(ip: str) -> dict:
    try:
        hostname, _alias, _addresses = socket.gethostbyaddr(ip)
    except socket.herror:
        return {"ip": ip, "authentic": False, "reason": "reverse_dns_failed"}
    try:
        forward = socket.gethostbyname_ex(hostname)[2]
    except socket.gaierror:
        forward = []
    suffixes = (".yandex.ru", ".yandex.net", ".yandex.com", ".googlebot.com", ".google.com")
    suffix_ok = hostname.endswith(suffixes)
    return {
        "ip": ip,
        "hostname": hostname,
        "forward": forward,
        "authentic": bool(suffix_ok and ip in forward),
        "rule": "обратный DNS и прямой запрос должны вернуть тот же IP",
    }
