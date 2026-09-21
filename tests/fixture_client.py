"""Test-only in-memory transport. No test destination can open a socket."""
import hashlib
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from shared.http_client import FetchResult

class FixtureClient:
    def __init__(self, resources=None, origin="https://fixture.test"):
        self.resources, self.origin = resources or {}, origin
        self.requests, self.delays = [], {}

    @classmethod
    def from_directory(cls, directory, origin="https://fixture.test"):
        resources = {}
        for path in Path(directory).iterdir():
            if path.is_file():
                resources["/" + path.name] = path.read_text(encoding="utf-8")
        return cls(resources, origin)

    def set_host_delay(self, host, seconds):
        self.delays[host] = seconds

    def get(self, url, *, redirect_policy=None):
        self.requests.append(url)
        parsed = urlsplit(url)
        if f"{parsed.scheme}://{parsed.netloc}" != self.origin:
            return FetchResult(url, url, 0, "", "", error="Fixture transport cannot access another origin")
        key = (parsed.path or "/") + ("?" + parsed.query if parsed.query else "")
        resource = self.resources.get(key, (404, "", "text/plain"))
        if isinstance(resource, FetchResult):
            return resource
        if isinstance(resource, tuple):
            status, body, content_type = resource
        else:
            status, body, content_type = 200, resource, "text/plain" if key.endswith(".txt") else "application/xml" if key.endswith(".xml") else "text/html"
        if status in (301, 302, 303, 307, 308):
            destination = urljoin(url, body)
            if redirect_policy and not redirect_policy(destination):
                return FetchResult(url, url, status, "", content_type, error="Fixture redirect blocked by policy")
            response = self.get(destination, redirect_policy=redirect_policy)
            response.redirects.insert(0, {"url": url, "status_code": status, "location": destination})
            return response
        return FetchResult(url, url, status, body, content_type, bytes_received=len(body.encode()),
                           content_hash=hashlib.sha256(body.encode()).hexdigest())

    head = get
