"""Вежливый HTTP-клиент: только http/https, без частных адресов, с лимитом размера.

Единственное место, где скилл открывает сокеты (кроме проверки DNS в verifybot).
Диапазон 198.18.0.0/15 у публичного имени — fake-ip прокси, не частная сеть.
"""

from __future__ import annotations

import ipaddress
import socket
import ssl
import sys
import time
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import urljoin, urlsplit

from georu import USER_AGENT

MAX_BYTES = 5 * 1024 * 1024
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 20
MAX_REDIRECTS = 5
MAX_GZIP_RATIO = 100

BLOCKED_HOSTS = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata.internal",
}

# RFC 2544. Clash, sing-box и похожие прокси подставляют эти адреса вместо DNS.
FAKE_IP_NETWORK = ipaddress.ip_network("198.18.0.0/15")

# Имена, которые не являются публичным доменом: для них 198.18/15 остаётся закрытым.
_NON_PUBLIC_SUFFIXES = (
    ".local",
    ".localhost",
    ".localdomain",
    ".internal",
    ".home",
    ".lan",
    ".intranet",
    ".corp",
    ".onion",
    ".invalid",
    ".arpa",
    ".test",
)


class FetchError(Exception):
    def __init__(self, reason: str, url: str = ""):
        super().__init__(reason)
        self.reason = reason
        self.url = url


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int
    headers: dict[str, str]
    body: bytes
    elapsed: float
    chain: list[dict[str, object]] = field(default_factory=list)
    error: str | None = None
    cert_days_left: int | None = None


Transport = Callable[..., FetchResult]


def is_public_ip(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False
    if (
        parsed.is_private
        or parsed.is_loopback
        or parsed.is_link_local
        or parsed.is_multicast
        or parsed.is_reserved
        or parsed.is_unspecified
    ):
        return False
    if parsed.version == 4 and parsed in FAKE_IP_NETWORK:
        return False
    if str(parsed) in {"169.254.169.254", "fd00:ec2::254"}:
        return False
    return True


def is_benchmark_fake_ip(address: str) -> bool:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False
    return parsed.version == 4 and parsed in FAKE_IP_NETWORK


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _is_public_domain(host: str) -> bool:
    name = host.lower().rstrip(".")
    if not name or name in BLOCKED_HOSTS or name.endswith(".localhost"):
        return False
    if _is_ip_literal(name):
        return False
    if "." not in name:
        return False
    return not any(name.endswith(suffix) for suffix in _NON_PUBLIC_SUFFIXES)


def _note_fake_ip(host: str, addresses: list[str]) -> None:
    print(
        "note: fake-ip proxy detected for %s (%s); continuing" % (host, ", ".join(addresses)),
        file=sys.stderr,
    )


def _idna(host: str) -> str:
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise FetchError("bad_host", host) from exc


def resolve_public(host: str, port: int, allow_private: bool) -> list[str]:
    ascii_host = _idna(host)
    if ascii_host.lower() in BLOCKED_HOSTS or ascii_host.endswith(".localhost"):
        raise FetchError("blocked_private", ascii_host)
    try:
        infos = socket.getaddrinfo(ascii_host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise FetchError("dns_failed", ascii_host) from exc
    addresses = []
    for info in infos:
        ip = info[4][0]
        if ip not in addresses:
            addresses.append(ip)
    if not addresses:
        raise FetchError("dns_failed", ascii_host)
    if not allow_private:
        public_domain = _is_public_domain(ascii_host)
        blocked: list[str] = []
        fake: list[str] = []
        for ip in addresses:
            if public_domain and is_benchmark_fake_ip(ip):
                fake.append(ip)
                continue
            if not is_public_ip(ip):
                blocked.append(ip)
        if blocked:
            raise FetchError("blocked_private", ascii_host)
        if fake:
            _note_fake_ip(ascii_host, fake)
    return addresses


def _decompress(body: bytes, encoding: str) -> bytes:
    kind = encoding.lower()
    if "gzip" not in kind and "deflate" not in kind:
        return body
    wbits = 16 + zlib.MAX_WBITS if "gzip" in kind else zlib.MAX_WBITS
    try:
        decompressor = zlib.decompressobj(wbits)
        out = decompressor.decompress(body, MAX_BYTES + 1)
    except zlib.error as exc:
        raise FetchError("bad_encoding") from exc
    if len(out) > MAX_BYTES or decompressor.unconsumed_tail:
        raise FetchError("too_large")
    if body and len(out) > MAX_GZIP_RATIO * max(len(body), 1):
        raise FetchError("gzip_bomb")
    return out


def _read_headers(sock: socket.socket) -> tuple[int, dict[str, str], bytes]:
    blob = b""
    while b"\r\n\r\n" not in blob:
        chunk = sock.recv(8192)
        if not chunk:
            break
        blob += chunk
        if len(blob) > 65536:
            raise FetchError("headers_too_large")
    if b"\r\n\r\n" not in blob:
        raise FetchError("bad_response")
    head, rest = blob.split(b"\r\n\r\n", 1)
    lines = head.decode("iso-8859-1", errors="replace").split("\r\n")
    status = 0
    parts = lines[0].split()
    if len(parts) >= 2 and parts[1].isdigit():
        status = int(parts[1])
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers[key.strip().lower()] = value.strip()
    return status, headers, rest


def _read_body(sock: socket.socket, headers: dict[str, str], rest: bytes) -> bytes:
    if "chunked" in headers.get("transfer-encoding", "").lower():
        return _read_chunked(sock, rest)
    if "content-length" in headers:
        try:
            need = int(headers["content-length"])
        except ValueError as exc:
            raise FetchError("bad_response") from exc
        if need > MAX_BYTES:
            raise FetchError("too_large")
        body = rest
        while len(body) < need:
            chunk = sock.recv(min(8192, need - len(body)))
            if not chunk:
                break
            body += chunk
        return body[:need]
    body = rest
    while len(body) <= MAX_BYTES:
        try:
            chunk = sock.recv(8192)
        except socket.timeout:
            break
        if not chunk:
            break
        body += chunk
    if len(body) > MAX_BYTES:
        raise FetchError("too_large")
    return body


def _read_chunked(sock: socket.socket, rest: bytes) -> bytes:
    data = rest
    out = b""

    def take(size: int) -> bytes:
        nonlocal data
        while len(data) < size:
            chunk = sock.recv(8192)
            if not chunk:
                break
            data += chunk
        piece, data = data[:size], data[size:]
        return piece

    while True:
        while b"\r\n" not in data:
            chunk = sock.recv(8192)
            if not chunk:
                raise FetchError("bad_response")
            data += chunk
        line, data = data.split(b"\r\n", 1)
        size_text = line.split(b";", 1)[0].strip()
        try:
            size = int(size_text, 16)
        except ValueError as exc:
            raise FetchError("bad_response") from exc
        if size == 0:
            return out
        if len(out) + size > MAX_BYTES:
            raise FetchError("too_large")
        piece = take(size)
        if len(piece) < size:
            raise FetchError("bad_response")
        out += piece
        tail = take(2)
        if tail != b"\r\n":
            raise FetchError("bad_response")


def _cert_days(sock: ssl.SSLSocket) -> int | None:
    cert = sock.getpeercert()
    if not cert:
        return None
    raw = cert.get("notAfter")
    if not raw:
        return None
    try:
        expires = datetime.strptime(raw, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return int((expires - datetime.now(timezone.utc)).total_seconds() // 86400)


def fetch(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    allow_private: bool = False,
    host_allowlist: set[str] | None = None,
    max_redirects: int = MAX_REDIRECTS,
    user_agent: str = USER_AGENT,
    _chain: list[dict[str, object]] | None = None,
) -> FetchResult:
    started = time.monotonic()
    chain = list(_chain or [])
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return FetchResult(url, url, 0, {}, b"", 0.0, chain, "bad_scheme")
    host = parts.hostname
    if not host:
        return FetchResult(url, url, 0, {}, b"", 0.0, chain, "bad_host")
    ascii_host = host
    try:
        ascii_host = _idna(host)
    except FetchError as exc:
        return FetchResult(url, url, 0, {}, b"", 0.0, chain, exc.reason)
    if host_allowlist is not None and ascii_host.lower() not in host_allowlist:
        return FetchResult(url, url, 0, {}, b"", time.monotonic() - started, chain, "host_not_allowed")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        addresses = resolve_public(ascii_host, port, allow_private)
    except FetchError as exc:
        return FetchResult(url, url, 0, {}, b"", time.monotonic() - started, chain, exc.reason)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    request_headers = {
        "Host": ascii_host if port in (80, 443) else "%s:%s" % (ascii_host, port),
        "User-Agent": user_agent,
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "close",
    }
    if headers:
        for key, value in headers.items():
            request_headers[key] = value
    payload = ("%s %s HTTP/1.1\r\n" % (method.upper(), path)).encode("ascii", errors="strict")
    for key, value in request_headers.items():
        payload += ("%s: %s\r\n" % (key, value)).encode("iso-8859-1", errors="replace")
    payload += b"\r\n"
    cert_days = None
    sock: socket.socket | ssl.SSLSocket | None = None
    try:
        sock = socket.create_connection((addresses[0], port), timeout=CONNECT_TIMEOUT)
        sock.settimeout(READ_TIMEOUT)
        if parts.scheme == "https":
            context = ssl.create_default_context()
            sock = context.wrap_socket(sock, server_hostname=ascii_host)
            cert_days = _cert_days(sock)
        sock.sendall(payload)
        status, response_headers, rest = _read_headers(sock)
        body = b"" if method.upper() == "HEAD" else _read_body(sock, response_headers, rest)
        if "content-encoding" in response_headers and method.upper() != "HEAD":
            body = _decompress(body, response_headers["content-encoding"])
    except FetchError as exc:
        return FetchResult(url, url, 0, {}, b"", time.monotonic() - started, chain, exc.reason, cert_days)
    except (socket.timeout, TimeoutError):
        return FetchResult(url, url, 0, {}, b"", time.monotonic() - started, chain, "timeout", cert_days)
    except OSError:
        return FetchResult(url, url, 0, {}, b"", time.monotonic() - started, chain, "fetch_failed", cert_days)
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
    hop = {"url": url, "status": status}
    chain.append(hop)
    if status in {301, 302, 303, 307, 308}:
        location = response_headers.get("location")
        if not location:
            return FetchResult(url, url, status, response_headers, body, time.monotonic() - started, chain, "redirect_missing", cert_days)
        target = urljoin(url, location)
        if max_redirects <= 0:
            return FetchResult(url, url, status, response_headers, body, time.monotonic() - started, chain, "redirect_limit", cert_days)
        nxt_host = urlsplit(target).hostname or ""
        try:
            nxt_host = _idna(nxt_host)
        except FetchError:
            return FetchResult(url, target, status, response_headers, b"", time.monotonic() - started, chain, "bad_host", cert_days)
        if host_allowlist is not None and nxt_host.lower() not in host_allowlist:
            return FetchResult(url, target, status, response_headers, b"", time.monotonic() - started, chain, "redirect_off_host", cert_days)
        followed = fetch(
            target,
            method="GET" if status in {301, 302, 303} else method,
            headers=headers,
            allow_private=allow_private,
            host_allowlist=host_allowlist,
            max_redirects=max_redirects - 1,
            user_agent=user_agent,
            _chain=chain,
        )
        followed.chain = chain
        if followed.cert_days_left is None:
            followed.cert_days_left = cert_days
        return followed
    return FetchResult(url, url, status, response_headers, body, time.monotonic() - started, chain, None, cert_days)
