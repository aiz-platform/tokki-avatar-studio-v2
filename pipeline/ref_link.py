"""A link the designer attaches as a reference for a v2 motion (POST /api/motion-v2/link): what is there, read by this Mac.

fetch(url) -> {"kind": "image", "mediaType", "data" (base64)} | {"kind": "lottie", "lottie"} |
{"kind": "page", "title", "text", "image"?: {"mediaType", "data"}} (a web page: its title, its description, its picture).
The address and all that comes back are input from outside: http(s) on its usual port and public addresses only (the one looked
up is the one connected to, each redirect looked at anew), no cookies, a size and a time limit, ValueError (Korean) otherwise.
"""
import base64
import http.client
import ipaddress
import json
import socket
import ssl
import time
from html.parser import HTMLParser
from urllib.parse import quote, urljoin, urlsplit

import ai_client

URL_MAX = 2000
BYTES_MAX = 10 << 20
SECONDS = 20
REDIRECTS = 5
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; reference-reader)", "Accept": "*/*", "Accept-Encoding": "identity"}


def _connect(host, port, timeout):
    """A socket to `host`, only when every address of it is a public one."""
    try:
        found = [row[4][0] for row in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError):
        raise ValueError("링크의 주소를 찾지 못했습니다") from None
    for address in found:
        ip = ipaddress.ip_address(address.split("%")[0])
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if not ip.is_global or ip.is_multicast:
            raise ValueError("이 맥이나 사내망의 주소는 첨부할 수 없습니다. 파일로 저장해 끌어다 놓아 주세요")
    return socket.create_connection((found[0], port), timeout=timeout)


def _get(url, until):
    """(status, headers, body, the redirect's address or None) of one GET."""
    at = urlsplit(url)
    try:
        port = at.port
    except ValueError:
        port = -1
    if at.scheme not in ("http", "https") or not at.hostname or at.username or port not in (None, {"http": 80, "https": 443}[at.scheme]):
        raise ValueError("http나 https 링크만 첨부할 수 있습니다")
    port, left = {"http": 80, "https": 443}[at.scheme], max(1, until - time.monotonic())
    con = http.client.HTTPConnection(at.hostname, port, timeout=left)
    con.sock = _connect(at.hostname, port, left)
    try:
        if at.scheme == "https":
            con.sock = ssl.create_default_context().wrap_socket(con.sock, server_hostname=at.hostname)
        safe = "/%:@!$&'()*+,;=~-._?"
        con.request("GET", quote(at.path or "/", safe=safe) + (f"?{quote(at.query, safe=safe)}" if at.query else ""), headers=HEADERS)
        res = con.getresponse()
        if res.status in (301, 302, 303, 307, 308) and res.headers.get("Location"):
            return res.status, res.headers, b"", urljoin(url, res.headers["Location"])
        body = b""
        while chunk := res.read1(1 << 16):
            body += chunk
            if len(body) > BYTES_MAX:
                raise ValueError(f"링크의 내용이 너무 큽니다 (최대 {BYTES_MAX >> 20} MB)")
            if time.monotonic() > until:
                raise TimeoutError
        return res.status, res.headers, body, None
    finally:
        con.close()


def _read(url, until):
    """(headers, body, the address it ended at), redirects followed."""
    try:
        for _ in range(REDIRECTS + 1):
            status, headers, body, to = _get(url, until)
            if to is None:
                if status != 200:
                    raise ValueError(f"링크를 열지 못했습니다 (HTTP {status}). 로그인이 필요한 페이지면 화면을 캡처해 붙여 주세요")
                return headers, body, url
            url = to
    except (OSError, http.client.HTTPException) as e:  # (a time-out and a certificate that does not hold are OSErrors)
        raise ValueError(f"링크를 열지 못했습니다 ({type(e).__name__})") from None
    raise ValueError("링크가 다른 주소로 너무 여러 번 넘어갑니다")


def _image(body):
    """The picture as the page takes it, by what its bytes are; None when they are none it can."""
    kind = ("image/png" if body.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg" if body.startswith(b"\xff\xd8\xff") else
            "image/gif" if body.startswith((b"GIF87a", b"GIF89a")) else "image/webp" if body[:4] == b"RIFF" and body[8:12] == b"WEBP" else None)
    return kind and {"mediaType": kind, "data": base64.b64encode(body).decode()}


class _Head(HTMLParser):
    """A page's <title> and <meta> texts."""
    def __init__(self):
        super().__init__()
        self.meta, self.title, self.in_title = {}, "", False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self.in_title = not self.title
        elif tag == "meta" and a.get("content"):
            self.meta.setdefault((a.get("property") or a.get("name") or "").lower(), a["content"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


def fetch(url):
    if not isinstance(url, str) or not url.strip() or len(url) > URL_MAX:
        raise ValueError("링크를 적어 주세요")
    until = time.monotonic() + SECONDS
    headers, body, at = _read(url.strip(), until)
    if image := _image(body):
        return {"kind": "image", **image}
    if body.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"{"):
        try:
            lottie = json.loads(body)
        except (ValueError, RecursionError):
            lottie = None
        if not isinstance(lottie, dict) or not isinstance(lottie.get("layers"), list):
            raise ValueError("링크의 JSON이 Lottie가 아닙니다")
        return {"kind": "lottie", "lottie": lottie}
    if headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
        raise ValueError("이미지, Lottie(.json), 웹 페이지 링크만 첨부할 수 있습니다")
    try:
        text = body.decode(headers.get_content_charset() or "utf-8", "replace")
    except LookupError:
        text = body.decode("utf-8", "replace")
    head = _Head()
    head.feed(text)
    say = lambda *names: next((" ".join(head.meta[n].split()) for n in names if head.meta.get(n)), "")  # noqa: E731
    got = {"kind": "page", "title": say("og:title", "twitter:title") or " ".join(head.title.split()), "text": say("og:description", "description")}
    if picture := say("og:image", "og:image:url", "twitter:image"):
        try:
            image = _image(_read(urljoin(at, picture), until)[1])
        except ValueError:
            image = None  # (the words all the same)
        if image and len(image["data"]) * 3 // 4 <= ai_client.IMAGE_MAX:
            got["image"] = image
    if not (got["title"] or got["text"] or got.get("image")):
        raise ValueError("이 페이지에서 참고할 내용을 찾지 못했습니다. 화면을 캡처해 붙여 주세요")
    return got
