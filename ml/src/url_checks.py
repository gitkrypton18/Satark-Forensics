"""Opt-in live checks on a URL: where it redirects, what certificate it presents, who registered the domain.

This is the only module that talks to the network about untrusted URLs, so it is written defensively:
  * Off unless the operator sets URL_CHECKS_ENABLED=true AND the caller asks for it for that job.
  * Every hop is resolved by us, every resolved address must be globally routable (no private, loopback,
    link-local, CGNAT, multicast, reserved or IPv4-mapped ranges), and we connect to that exact address
    (pinned), so a name cannot change its answer between the check and the connection (DNS rebinding).
  * Only http/https on ports 80/443, no credentials in the URL, HEAD only (no body is read), a few redirects,
    short timeouts and a total deadline. Nothing is rendered, no script runs.
  * "Could not check" is a status, never a verdict. A clean result does not mean the URL is safe.
"""
from __future__ import annotations

import ipaddress
import os
import re
import socket
import ssl
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

MAX_REDIRECTS = 5
MAX_URLS = 5
CONNECT_TIMEOUT = 5.0
TOTAL_DEADLINE = 20.0          # per URL, across all hops
DNS_TIMEOUT = 4.0              # getaddrinfo has no timeout of its own
MAX_HEADER_BYTES = 16384
ALLOWED_PORTS = {"http": 80, "https": 443}
CACHE_SECONDS = 600
USER_AGENT = "SatarkForensics-URLCheck/1 (+header-only; no content is fetched)"
_cache: dict[str, tuple[float, dict]] = {}
_NUMERIC_HOST = re.compile(r"^(0x[0-9a-f]+|\d+)(\.(0x[0-9a-f]+|\d+)){0,3}$", re.I)


class Blocked(Exception):
    """The URL (or a hop, or an address it resolves to) must not be contacted."""


def enabled() -> bool:
    return os.environ.get("URL_CHECKS_ENABLED", "").strip().lower() in ("1", "true", "yes")


def is_public_ip(value) -> bool:
    """True only for globally routable unicast addresses."""
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped                       # ::ffff:127.0.0.1 is loopback, not a public IPv6 address
    if isinstance(ip, ipaddress.IPv6Address) and (ip.sixtofour or ip.teredo):
        return False                              # tunnelling prefixes can wrap any IPv4 destination
    return ip.is_global and not ip.is_multicast


def validate_target(url: str) -> tuple[str, str, int, str]:
    """(scheme, host, port, path_and_query) of a URL we are willing to contact, else raise Blocked."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError as error:
        raise Blocked(f"unparsable URL ({error})")
    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_PORTS:
        raise Blocked(f"scheme {scheme or '(none)'!r} is not http or https")
    if parts.username or parts.password:
        raise Blocked("URL contains credentials")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise Blocked("URL has no host")
    if port not in (None, ALLOWED_PORTS[scheme]):
        raise Blocked(f"port {port} is not allowed (only {ALLOWED_PORTS[scheme]} for {scheme})")
    if _NUMERIC_HOST.match(host) and not _is_plain_ip(host):
        raise Blocked("ambiguous numeric host (decimal, octal or hex IPv4 form)")
    if _is_plain_ip(host) and not is_public_ip(host):
        raise Blocked("host is a non-public IP address")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
        raise Blocked("host is a local name")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        raise Blocked("host is not valid IDNA")
    path = (parts.path or "/") + (("?" + parts.query) if parts.query else "")
    return scheme, host, ALLOWED_PORTS[scheme], path


def _is_plain_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


class Transport:
    """Real network access. Tests replace this with a fake."""

    def resolve(self, host: str, port: int) -> list[str]:
        if _is_plain_ip(host):
            return [host]
        # getaddrinfo cannot be interrupted, so it runs in a daemon thread and we stop waiting after DNS_TIMEOUT.
        outcome: dict = {}

        def lookup() -> None:
            try:
                outcome["infos"] = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            except OSError as error:
                outcome["error"] = error

        worker = threading.Thread(target=lookup, name="sfic-dns", daemon=True)
        worker.start()
        worker.join(DNS_TIMEOUT)
        if worker.is_alive():
            raise socket.timeout("name lookup timed out")
        if "error" in outcome:
            raise outcome["error"]
        return list(dict.fromkeys(info[4][0] for info in outcome["infos"]))

    def head(self, ip: str, scheme: str, host: str, port: int, path: str, timeout: float) -> dict:
        """One HEAD request to a pinned address. Returns status, headers and TLS details; reads no body."""
        end = time.monotonic() + timeout          # one budget for connect, handshake and reading the headers
        raw = socket.create_connection((ip, port), timeout=timeout)
        tls = None
        try:
            raw.settimeout(max(0.1, end - time.monotonic()))
            sock = raw
            if scheme == "https":
                context = ssl.create_default_context()      # verifies chain and hostname
                try:
                    sock = context.wrap_socket(raw, server_hostname=host)
                except ssl.SSLCertVerificationError as error:
                    return {"tls": {"valid": False, "error": (error.verify_message or str(error))[:200]}, "status": None, "headers": {}}
                cert = sock.getpeercert() or {}
                tls = {"valid": True, "version": sock.version(), "issuer": _name(cert.get("issuer")), "subject": _name(cert.get("subject")),
                       "not_before": cert.get("notBefore"), "not_after": cert.get("notAfter")}
            request = f"HEAD {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {USER_AGENT}\r\nAccept: */*\r\nConnection: close\r\n\r\n"
            sock.sendall(request.encode("ascii", "ignore"))
            data = b""
            while b"\r\n\r\n" not in data and len(data) < MAX_HEADER_BYTES:
                left = end - time.monotonic()
                if left <= 0:
                    raise socket.timeout("header read time limit")   # a server dripping bytes cannot hold the worker
                sock.settimeout(left)
                chunk = sock.recv(4096)
                if not chunk:
                    break
                data += chunk
            return {"tls": tls, **_parse_response(data)}
        finally:
            raw.close()


def _name(parts) -> str:
    return ", ".join(f"{k}={v}" for rdn in (parts or ()) for k, v in rdn)[:300]


def _parse_response(data: bytes) -> dict:
    head = data.split(b"\r\n\r\n", 1)[0].decode("latin-1", "replace").split("\r\n")
    match = re.match(r"HTTP/\d(?:\.\d)?\s+(\d{3})", head[0]) if head else None
    headers = {}
    for line in head[1:]:
        if ":" in line:
            key, value = line.split(":", 1)
            headers.setdefault(key.strip().lower(), value.strip()[:500])
    return {"status": int(match.group(1)) if match else None, "headers": headers}


def _parse_cert_time(value):
    try:
        return datetime.strptime(value, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _tls_flags(tls: dict | None, flags: list[str]) -> None:
    if not tls:
        return
    if not tls.get("valid"):
        flags.append("certificate_invalid")
        return
    now = datetime.now(timezone.utc)
    start, end = _parse_cert_time(tls.get("not_before")), _parse_cert_time(tls.get("not_after"))
    if start and (now - start).days < 14:
        flags.append("certificate_issued_in_last_14_days")
    if end and end < now:
        flags.append("certificate_expired")


def check_url(url: str, transport: Transport | None = None, *, clock=time.monotonic) -> dict:
    """Follow one URL's redirects without fetching content. Never raises."""
    transport = transport or Transport()
    started, hops, flags = clock(), [], []
    current = url
    try:
        for _ in range(MAX_REDIRECTS + 1):
            if clock() - started > TOTAL_DEADLINE:
                return _result(url, "unavailable", hops, flags, reason="total time limit reached")
            scheme, host, port, path = validate_target(current)
            addresses = transport.resolve(host, port)
            if not addresses:
                return _result(url, "unavailable", hops, flags, reason="the name did not resolve")
            bad = [a for a in addresses if not is_public_ip(a)]
            if bad:
                raise Blocked(f"{host} resolves to a non-public address ({bad[0]})")
            budget = min(CONNECT_TIMEOUT, max(0.5, TOTAL_DEADLINE - (clock() - started)))
            reply = transport.head(addresses[0], scheme, host, port, path, budget)
            hops.append({"url": current, "host": host, "ip": addresses[0], "status": reply["status"], "tls": reply["tls"]})
            _tls_flags(reply["tls"], flags)
            location = reply["headers"].get("location")
            if reply["status"] in (301, 302, 303, 307, 308) and location:
                current = urljoin(current, location)
                continue
            return _finish(url, hops, flags)
        flags.append("too_many_redirects")
        return _result(url, "ok", hops, flags, reason=f"stopped after {MAX_REDIRECTS} redirects")
    except Blocked as error:
        return _result(url, "blocked", hops, flags, reason=str(error))
    except (OSError, ssl.SSLError, UnicodeError) as error:   # timeouts, refused connections, DNS failures
        return _result(url, "unavailable", hops, flags, reason=type(error).__name__)


def _finish(url, hops, flags):
    first, last = hops[0]["host"], hops[-1]["host"]
    if len(hops) > 1:
        flags.append("redirects")
    if first != last and _registrable(first) != _registrable(last):
        flags.append("redirects_to_a_different_domain")
    if hops[0]["tls"] is None and hops[0]["url"].lower().startswith("http://"):
        flags.append("no_https")
    return _result(url, "ok", hops, flags)


def _registrable(host: str) -> str:
    from .email_headers import organizational_domain
    return organizational_domain(host) or host


def _result(url, status, hops, flags, reason=None) -> dict:
    out = {"url": url, "status": status, "hops": hops, "final_url": hops[-1]["url"] if hops else None,
           "flags": list(dict.fromkeys(flags)),
           "meaning": "Header-only check at one moment. No page content was read; a clean result does not mean the URL is safe."}
    if reason:
        out["reason"] = reason
    return out


def check_urls(urls, *, requested: bool, transport: Transport | None = None, operator_enabled: bool | None = None) -> dict:
    """Entry point for a job. Returns a status block even when nothing ran, so the report can say why."""
    if not requested:
        return {"status": "not_requested", "results": []}
    allowed = enabled() if operator_enabled is None else operator_enabled
    if not allowed and transport is None:
        return {"status": "disabled_by_operator", "results": [],
                "reason": "Live URL checks are switched off on this server (URL_CHECKS_ENABLED)."}
    unique = list(dict.fromkeys(urls))
    results = []
    for url in unique[:MAX_URLS]:
        cached = _cache.get(url)
        if cached and time.time() - cached[0] < CACHE_SECONDS and transport is None:
            results.append(cached[1])
            continue
        result = check_url(url, transport)
        if transport is None and result["status"] == "ok":
            _cache[url] = (time.time(), result)
            if len(_cache) > 512:
                _cache.pop(next(iter(_cache)))
        results.append(result)
    return {"status": "ok", "results": results, "checked": len(results), "skipped": max(0, len(unique) - MAX_URLS)}
