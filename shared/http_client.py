"""Address-pinned, bounded read-only HTTP. No ambient proxies/cookies/secrets."""
from __future__ import annotations
import hashlib
import http.client
import io
import socket
import ssl
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit
from shared.budget import AuditBudget, BudgetExceeded
from shared.network_policy import DestinationBlocked, normalize_url, resolve_public, safe_navigation

DEFAULT_TIMEOUT = 8
DEFAULT_USER_AGENT = "BrandLens/1.0 (+read-only public audit; respects robots.txt)"
MAX_RESPONSE_BYTES = 1_048_576
MAX_REDIRECTS = 5

@dataclass
class FetchResult:
    url: str
    final_url: str
    status_code: int
    text: str
    content_type: str
    error: str | None = None
    elapsed_seconds: float = 0.0
    redirects: list[dict] = field(default_factory=list)
    content_hash: str = ""
    bytes_received: int = 0
    truncated: bool = False
    headers: dict = field(default_factory=dict)

class _DeadlineReader(io.RawIOBase):
    def __init__(self, connection, budget, timeout, on_close):
        self.connection, self.budget, self.timeout = connection, budget, timeout
        self.on_close = on_close

    def readable(self):
        return True

    def readinto(self, buffer):
        self.budget.check()
        self.connection.settimeout(min(self.timeout, self.budget.remaining()))
        return self.connection.recv_into(buffer)

    def close(self):
        if not self.closed:
            super().close()
            self.on_close()

class _DeadlineSocket:
    def __init__(self, connection, budget, timeout):
        self.connection, self.budget, self.timeout = connection, budget, timeout
        self.readers, self.close_requested = 0, False

    def __getattr__(self, name):
        return getattr(self.connection, name)

    def makefile(self, mode, *args, **kwargs):
        # HTTPResponse's status/header/body reads all pass this deadline gate;
        # a slow stream of individually timely headers cannot evade the budget.
        self.readers += 1
        return io.BufferedReader(_DeadlineReader(self.connection, self.budget, self.timeout, self._reader_closed))

    def _reader_closed(self):
        self.readers -= 1
        if self.close_requested and self.readers == 0:
            self.connection.close()

    def close(self):
        self.close_requested = True
        if not self.readers:
            self.connection.close()

class _PinnedConnection(http.client.HTTPConnection):
    def __init__(self, host, port, address, *, tls, timeout, budget=None):
        super().__init__(host, port=port, timeout=timeout)
        self.address, self.tls = address, tls
        self.budget = budget or AuditBudget()

    def connect(self):
        connection = socket.socket(socket.AF_INET6 if ":" in self.address else socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(self.timeout)
        try:
            connection.connect((self.address, self.port))
            if self.tls:
                connection = ssl.create_default_context().wrap_socket(connection, server_hostname=self.host)
            self.sock = _DeadlineSocket(connection, self.budget, self.timeout)
        except BaseException:
            connection.close()
            raise

class SafeHttpClient:
    """Sequential transport; no retries; every redirect revalidated and pinned."""
    def __init__(self, user_agent=DEFAULT_USER_AGENT, timeout=DEFAULT_TIMEOUT,
                 *, budget=None, max_bytes=MAX_RESPONSE_BYTES, min_interval=.25):
        self.user_agent = user_agent
        self.timeout = min(max(float(timeout), .1), 15)
        self.budget = budget or AuditBudget()
        self.max_bytes = min(max(int(max_bytes), 1024), MAX_RESPONSE_BYTES)
        self.min_interval = max(float(min_interval), .25)
        self.last_request, self.host_delays = {}, {}

    def set_host_delay(self, host, seconds):
        self.host_delays[host] = max(self.min_interval, float(seconds or 0))

    def get(self, url, *, redirect_policy=None):
        return self._request("GET", url, redirect_policy=redirect_policy)

    def head(self, url, *, redirect_policy=None):
        return self._request("HEAD", url, redirect_policy=redirect_policy)

    def _request(self, method, url, *, redirect_policy=None):
        started = time.monotonic()
        current, redirects, status, content_type = url, [], 0, ""
        try:
            for hop in range(MAX_REDIRECTS + 1):
                self.budget.check()
                current = normalize_url(current)
                if not safe_navigation(current):
                    raise DestinationBlocked("Authentication or potentially state-changing URL excluded")
                parts = urlsplit(current)
                addresses = resolve_public(parts.hostname, timeout=min(3, self.budget.remaining()))
                delay = self.host_delays.get(parts.hostname, self.min_interval)
                while time.monotonic() - self.last_request.get(parts.hostname, 0) < delay:
                    self.budget.check()
                    time.sleep(min(.05, self.budget.remaining()))
                self.last_request[parts.hostname] = time.monotonic()
                connection = _PinnedConnection(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80),
                                               addresses[0], tls=parts.scheme == "https",
                                               timeout=min(self.timeout, self.budget.remaining()), budget=self.budget)
                response = None
                try:
                    target = parts.path or "/"
                    if parts.query:
                        target += "?" + parts.query
                    connection.request(method, target, headers={"User-Agent": self.user_agent,
                                       "Accept": "text/html,application/xhtml+xml,text/plain,application/xml;q=0.8,*/*;q=0.1",
                                       "Accept-Encoding": "identity", "Connection": "close"})
                    response = connection.getresponse()
                    status = response.status
                    content_type = response.getheader("Content-Type", "")
                    if status in (301, 302, 303, 307, 308):
                        destination = normalize_url(urljoin(current, response.getheader("Location", "")))
                        redirects.append({"url": current, "status_code": status, "location": destination})
                        if destination == current or hop == MAX_REDIRECTS:
                            raise DestinationBlocked("Redirect loop or redirect budget exhausted")
                        if redirect_policy and not redirect_policy(destination):
                            raise DestinationBlocked("Redirect destination excluded by robots or crawl policy")
                        current = destination
                        continue
                    if response.getheader("Content-Encoding", "identity").lower() not in ("", "identity"):
                        raise DestinationBlocked("Compressed response declined; identity representation requested")
                    chunks, size, truncated = [], 0, False
                    while method != "HEAD":
                        self.budget.check()
                        if connection.sock:
                            connection.sock.settimeout(min(self.timeout, self.budget.remaining()))
                        chunk = response.read1(min(16_384, self.max_bytes + 1 - size))
                        if not chunk:
                            break
                        size += len(chunk)
                        chunks.append(chunk)
                        if size > self.max_bytes:
                            truncated = True
                            break
                    raw = b"".join(chunks)[:self.max_bytes]
                    try:
                        text = raw.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
                    except LookupError:
                        text = raw.decode("utf-8", errors="replace")
                    return FetchResult(url, current, status, text, content_type,
                                       error="Response exceeds byte budget; capture truncated" if truncated else None,
                                       elapsed_seconds=round(time.monotonic()-started, 3), redirects=redirects,
                                       content_hash=hashlib.sha256(raw).hexdigest(), bytes_received=len(raw), truncated=truncated,
                                       headers={k.lower(): v for k, v in response.getheaders()
                                                if k.lower() in {"content-type", "last-modified", "date", "etag", "location"}})
                finally:
                    if response is not None:
                        response.close()
                    connection.close()
            raise DestinationBlocked("Redirect budget exhausted")
        except (OSError, ValueError, http.client.HTTPException, BudgetExceeded) as exc:
            return FetchResult(url, current, status, "", content_type, error=str(exc),
                               elapsed_seconds=round(time.monotonic()-started, 3), redirects=redirects)
