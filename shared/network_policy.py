"""Public destination policy. No user-configurable local-network bypass."""
from __future__ import annotations
import ipaddress
import queue
import re
import socket
import threading
from urllib.parse import parse_qsl, unquote, urlsplit, urlunsplit

class DestinationBlocked(ValueError):
    pass

_DNS_SLOTS = threading.BoundedSemaphore(4)
_ACTION = re.compile(r"(?:^|[/_.-])(logout|logoff|signout|login|signin|sign-in|sign-out|delete|remove|unsubscribe|checkout|purchase|buy|pay|submit|send|add-to-cart|cart|admin|wp-admin|oauth|authorize|account)(?:$|[/_.-])", re.I)
_ACTION_VALUES = re.compile(r"^(delete|remove|logout|unsubscribe|submit|send|purchase|buy|pay|checkout|add|update|create|reset)$", re.I)

def normalize_url(url):
    if not isinstance(url, str) or len(url) > 4096 or re.search(r"[\x00-\x20\\\x7f]", url):
        raise DestinationBlocked("URL malformed or exceeds 4096 characters")
    try:
        p = urlsplit(url)
        if p.scheme.lower() not in ("http", "https") or not p.hostname:
            raise DestinationBlocked("Only absolute public HTTP(S) URLs are supported")
        if p.username is not None or p.password is not None:
            raise DestinationBlocked("URLs containing credentials are not permitted")
        host = p.hostname.encode("idna").decode("ascii").lower().rstrip(".")
        if "%" in host:
            raise DestinationBlocked("Scoped or percent-encoded host excluded")
        port = p.port
        if port is not None and port not in (80, 443):
            raise DestinationBlocked("Only HTTP(S) ports 80 and 443 are supported")
        if host in {"localhost", "metadata.google.internal", "metadata", "instance-data"} or host.endswith((".localhost", ".local", ".internal")):
            raise DestinationBlocked("Local or metadata hostname excluded")
        if ":" in host:
            host = f"[{host}]"
        default_port = 443 if p.scheme.lower() == "https" else 80
        netloc = host + (f":{port}" if port and port != default_port else "")
        # Preserve content-selecting query parameters, order, duplicates and encoding.
        return urlunsplit((p.scheme.lower(), netloc, p.path or "/", p.query, ""))
    except (ValueError, UnicodeError) as exc:
        if isinstance(exc, DestinationBlocked):
            raise
        raise DestinationBlocked("Malformed URL host or port") from exc

def public_address(value):
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    if not address.is_global or address.is_multicast or address.is_reserved or address.is_unspecified or address.is_loopback or address.is_link_local:
        return False
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped or address.sixtofour or address.teredo:
            return False
        if address in ipaddress.ip_network("64:ff9b::/96") or address in ipaddress.ip_network("64:ff9b:1::/48"):
            return False
    return True

def resolve_public(host, timeout=3):
    """Validate every DNS answer; bounded daemon resolution avoids endless waits."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        if not public_address(str(address)):
            raise DestinationBlocked("Non-public destination address excluded")
        return [str(address)]
    if not _DNS_SLOTS.acquire(blocking=False):
        raise DestinationBlocked("DNS worker limit reached")
    results = queue.Queue(maxsize=1)
    def lookup():
        try:
            results.put(socket.getaddrinfo(host, None, type=socket.SOCK_STREAM))
        except OSError as exc:
            results.put(exc)
        finally:
            _DNS_SLOTS.release()
    threading.Thread(target=lookup, daemon=True, name="brandlens-dns").start()
    try:
        answer = results.get(timeout=max(.01, timeout))
    except queue.Empty as exc:
        raise DestinationBlocked("DNS lookup timed out") from exc
    if isinstance(answer, Exception):
        raise DestinationBlocked("DNS resolution failed") from answer
    addresses = list(dict.fromkeys(item[4][0] for item in answer))
    if not addresses or any(not public_address(item) for item in addresses):
        raise DestinationBlocked("DNS returned a non-public destination; entire answer rejected")
    return addresses

def safe_navigation(url):
    p = urlsplit(url)
    if _ACTION.search(unquote(unquote(p.path)).lower()):
        return False
    for key, value in parse_qsl(p.query, keep_blank_values=True):
        if key.lower() in {"token", "password", "secret", "access_token", "auth", "session", "csrf", "nonce"}:
            return False
        if key.lower() in {"action", "do", "cmd", "operation", "method"} and _ACTION_VALUES.match(value):
            return False
    return True
