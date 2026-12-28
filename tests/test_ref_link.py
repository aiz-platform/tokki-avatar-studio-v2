"""A link attached as a reference (pipeline/ref_link.py): public addresses only, and what is there told by its bytes. No network:
the connection is made to a server of the test's own."""
import base64
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import ref_link  # noqa: E402

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg==")
PAGES = {
    "/a.png": ("text/plain", PNG),  # (said to be something else)
    "/l.json": ("application/json", b'{"w": 1, "layers": []}'),
    "/x.json": ("application/json", b'{"a": 1}'),
    "/page": ("text/html; charset=utf-8", '<title>제목</title><meta property="og:description" content="천천히 &amp; 크게"><meta property="og:image" content="/a.png">'.encode()),
    "/lost": ("text/html", b'<title>t</title><meta property="og:image" content="http://inside.test/a.png">'),
    "/empty": ("text/html", b"<p>x</p>"),
    "/v.mp4": ("video/mp4", b"\0\0\0\x18ftyp"),
}


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        to = {"/go": "/a.png", "/round": "/round", "/in": "http://inside.test/a.png", "/file": "file:///etc/hosts"}.get(self.path)
        kind, body = PAGES.get(self.path, ("text/html", b""))
        self.send_response(302 if to else 200 if self.path in PAGES else 404)
        if to:
            self.send_header("Location", to)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def site(monkeypatch):
    http = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    look = socket.getaddrinfo
    monkeypatch.setattr(ref_link.socket, "getaddrinfo", lambda host, port, *a, **k: look(host, port, *a, **k) if host == "127.0.0.1" else [
        (0, 0, 0, "", ("10.0.0.5" if host == "inside.test" else "93.184.216.34", port))])
    real, went = socket.create_connection, []
    monkeypatch.setattr(ref_link.socket, "create_connection", lambda at, timeout=None: went.append(at) or real(http.server_address, timeout))
    yield went
    http.shutdown()
    http.server_close()


def test_what_is_at_a_link_is_told_by_its_bytes(site):
    image = {"mediaType": "image/png", "data": base64.b64encode(PNG).decode()}
    assert ref_link.fetch("http://site.test/a.png") == {"kind": "image", **image} == ref_link.fetch(" http://site.test/go ")
    assert ref_link.fetch("http://site.test/l.json") == {"kind": "lottie", "lottie": {"w": 1, "layers": []}}
    assert ref_link.fetch("http://site.test/page") == {"kind": "page", "title": "제목", "text": "천천히 & 크게", "image": image}
    assert ref_link.fetch("http://site.test/lost") == {"kind": "page", "title": "t", "text": ""}  # (its picture is on an inside address)
    assert set(site) == {("93.184.216.34", 80)}  # (the address that was looked at)


@pytest.mark.parametrize("path", ["x.json", "empty", "v.mp4", "none", "round", "in", "file"])
def test_what_cannot_be_taken_is_refused(site, path):
    with pytest.raises(ValueError):
        ref_link.fetch(f"http://site.test/{path}")
    assert ("10.0.0.5", 80) not in site


def test_a_body_too_large_is_refused(site, monkeypatch):
    monkeypatch.setattr(ref_link, "BYTES_MAX", 10)
    with pytest.raises(ValueError, match="너무 큽니다"):
        ref_link.fetch("http://site.test/a.png")


@pytest.mark.parametrize("url", ["", None, "file:///etc/hosts", "ftp://a.test/", "http://127.0.0.1/", "http://localhost/", "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://10.1.2.3/",
                                 "http://169.254.169.254/latest", "http://192.168.0.1/", "http://0.0.0.0/", "http://a.test:8765/", "http://me@a.test/", "http://a.test:x/"])
def test_only_public_web_addresses_are_read(url, monkeypatch):
    monkeypatch.setattr(ref_link.socket, "create_connection", lambda *a, **k: pytest.fail("it connected"))
    with pytest.raises(ValueError):
        ref_link.fetch(url)
