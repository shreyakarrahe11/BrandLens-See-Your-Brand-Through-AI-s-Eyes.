"""Security boundary tests use fake sockets, not a production local bypass."""
import io
import socket
import ssl
import threading
import time
import pytest
from shared import http_client, network_policy
from shared.http_client import SafeHttpClient
from shared.budget import AuditBudget, BudgetExceeded
from shared.network_policy import DestinationBlocked, normalize_url, public_address, resolve_public, safe_navigation

@pytest.mark.parametrize("address", ["127.0.0.1", "0.0.0.0", "10.1.1.1", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.100.100.200", "::1", "::", "fe80::1", "fc00::1", "::ffff:127.0.0.1", "64:ff9b::a00:1", "2002:7f00:1::", "224.0.0.1", "ff02::1"])
def test_non_public_and_transition_addresses_blocked(address):
    assert not public_address(address)
    with pytest.raises(DestinationBlocked):
        resolve_public(address)

@pytest.mark.parametrize("url", ["file:///etc/passwd", "http://user:pass@example.com", "http://localhost", "http://metadata.google.internal", "http://[fe80::1%25eth0]", "http://example.com:8080", "https://example.com\\@127.0.0.1", "http://example.com\nX:y"])
def test_malformed_or_credentialed_urls_blocked(url):
    with pytest.raises(DestinationBlocked):
        normalize_url(url)

def test_normalization_preserves_content_queries():
    assert normalize_url("HTTPS://Example.COM:443/item?region=in&plan=a&plan=b#top") == "https://example.com/item?region=in&plan=a&plan=b"

def test_mixed_dns_answer_is_entirely_rejected(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2,1,6,"",("93.184.216.34",0)), (2,1,6,"",("127.0.0.1",0))])
    with pytest.raises(DestinationBlocked, match="entire answer"):
        resolve_public("rebind.test")

class WireSocket:
    def __init__(self, payload, *, slow=False):
        self.data, self.connections, self.requests, self.closed = io.BytesIO(payload), [], [], False
        self.slow = slow
    def settimeout(self, value):
        self.timeout = value
    def connect(self, address):
        self.connections.append(address)
    def sendall(self, value):
        self.requests.append(value)
    def recv_into(self, buffer):
        if self.slow:
            time.sleep(.01)
        chunk = self.data.read(1 if self.slow else len(buffer))
        buffer[:len(chunk)] = chunk
        return len(chunk)
    def close(self):
        self.closed = True

def _wire(monkeypatch, payload, *, slow=False):
    made = []
    def make(*a, **k):
        sock = WireSocket(payload, slow=slow)
        made.append(sock)
        return sock
    monkeypatch.setattr(socket, "socket", make)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2,1,6,"",("93.184.216.34",0))])
    return made

def test_address_is_pinned_and_tls_uses_original_hostname(monkeypatch):
    made = _wire(monkeypatch, b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 2\r\nConnection: close\r\n\r\nOK")
    lookups, names = [], []
    def resolve(*args, **kwargs):
        lookups.append(args[0])
        # A second lookup would rebind to loopback. There must not be one.
        return [(2,1,6,"",("93.184.216.34" if len(lookups) == 1 else "127.0.0.1",0))]
    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    class TLSContext:
        def wrap_socket(self, sock, server_hostname):
            names.append(server_hostname)
            return sock
    monkeypatch.setattr(ssl, "create_default_context", TLSContext)
    result = SafeHttpClient().get("https://public.test/")
    assert not result.error and result.text == "OK"
    assert made[0].connections == [("93.184.216.34", 443)]
    assert lookups == ["public.test"] and names == ["public.test"]
    assert made[0].closed

def test_redirect_private_destination_never_opens_second_socket(monkeypatch):
    made = _wire(monkeypatch, b"HTTP/1.1 302 Found\r\nLocation: http://169.254.169.254/latest/meta-data/\r\nContent-Length: 0\r\n\r\n")
    result = SafeHttpClient().get("http://public.test/")
    assert result.error and "Non-public" in result.error
    assert len(made) == 1 and result.redirects[0]["status_code"] == 302

def test_redirect_robots_guard_prevents_destination_request(monkeypatch):
    made = _wire(monkeypatch, b"HTTP/1.1 302 Found\r\nLocation: /private\r\nContent-Length: 0\r\n\r\n")
    result = SafeHttpClient().get("http://public.test/", redirect_policy=lambda url: False)
    assert result.error and "robots" in result.error
    assert len(made) == 1

def test_response_byte_limit_and_no_ambient_credentials(monkeypatch):
    made = _wire(monkeypatch, b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 10000\r\n\r\n" + b"x"*10000)
    result = SafeHttpClient(max_bytes=1024).get("http://public.test/")
    assert result.truncated and result.bytes_received == 1024 and len(result.text) == 1024
    request = b"".join(made[0].requests).lower()
    assert request.startswith(b"get ") and b"cookie:" not in request and b"authorization:" not in request
    assert made[0].closed

def test_slow_headers_obey_global_deadline_and_cleanup(monkeypatch):
    made = _wire(monkeypatch, b"HTTP/1.1 200 OK\r\n" + b"X-Header: padding\r\n"*20 + b"\r\n", slow=True)
    budget = AuditBudget(seconds=.1, report_reserve=0)
    started = time.monotonic()
    result = SafeHttpClient(budget=budget).get("http://public.test/")
    assert result.error and budget.stop_reason == "deadline"
    assert time.monotonic() - started < .5 and made[0].closed

def test_cancelled_transport_performs_no_network(monkeypatch):
    made = _wire(monkeypatch, b"")
    event = threading.Event()
    event.set()
    result = SafeHttpClient(budget=AuditBudget(cancel_event=event)).get("http://public.test/")
    assert "cancelled" in result.error and not made

def test_compressed_response_is_declined_without_decompression(monkeypatch):
    _wire(monkeypatch, b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 2\r\n\r\nxx")
    result = SafeHttpClient().get("http://public.test/")
    assert result.error and "Compressed" in result.error and not result.text

@pytest.mark.parametrize("url", ["https://public.test/logout", "https://public.test/%64elete/item", "https://public.test/?action=delete", "https://public.test/oauth/authorize", "https://public.test/?access_token=x"])
def test_state_changing_or_authenticated_urls_not_explored(url):
    assert not safe_navigation(url)

def test_normal_pricing_query_is_safe():
    assert safe_navigation("https://public.test/pricing?plan=pro&region=IN")
