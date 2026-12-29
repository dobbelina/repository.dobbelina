# -*- coding: utf-8 -*-
"""Relay Chaturbate's live video to Kodi through a browser-like client.

Since 2026-12-11 Chaturbate's video CDN (``*.live.mmcdn.com``) answers
``403 w3: Forbidden`` to every request (master playlist, the per-quality
playlists that are re-read every couple of seconds, and every segment) unless
the TLS handshake looks like a browser's and ``Referer``/``Origin`` name
chaturbate.com. Kodi's player (ffmpeg / inputstream.adaptive) and urllib
cannot pass that.

So the addon fetches on the player's behalf. ``ChaturbateRelay`` runs a small
HTTP server on 127.0.0.1. ``open()`` asks Chaturbate for the room's playlist
URL, fetches that playlist once (its token is single-use) with curl_cffi
impersonating Chrome, and returns a local URL to hand to the player. Every
playlist that passes through is rewritten so its links point back at the
relay; segments are passed through as they are.

The relay is not an open proxy: each stream gets an unguessable session id,
and a session only ever forwards to the one CDN host Chaturbate named for it.

Adapted from livestream.list.qt (chaturbate_relay.py) for Cumination:
Python 3.8 compatible, plus HEAD support and an atomic "shut down if idle".
Uses ``curl_cffi`` (a real Chrome TLS fingerprint) when it happens to be installed;
otherwise falls back to a stdlib-only client that imitates Chrome as closely as
Python's ``ssl`` module allows. No extra package is required.
"""

from __future__ import annotations

import gzip
import json
import logging
import queue
import re
import secrets
import ssl
import sys
import threading
import time
import zlib
from dataclasses import dataclass, field
from six.moves.BaseHTTPServer import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, NamedTuple
from six.moves import urllib_parse
from six.moves import http_client

logger = logging.getLogger(__name__)

CONTEXT_URL = "https://chaturbate.com/api/chatvideocontext/{room}/"
# Which browser curl_cffi imitates. Plain clients (curl, ffmpeg, urllib) get 403.
IMPERSONATE = "chrome"
BROWSER_HEADERS = {
    "Referer": "https://chaturbate.com/",
    "Origin": "https://chaturbate.com",
}
FETCH_TIMEOUT = 15.0
# How long a session survives without a request. A playing player asks every
# ~2 s; a long pause (player cache full) beyond this ends the session.
IDLE_TIMEOUT = 60.0

_ROOM_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_URI_ATTR_RE = re.compile(r'URI="([^"]*)"')

_ROOM_STATUS_TEXT = {
    "offline": "{room} is offline on Chaturbate.",
    "private": "{room} is in a private show.",
    "hidden": "{room} is in a hidden show.",
    "group": "{room} is in a group show.",
    "away": "{room} is away.",
    "password protected": "{room}'s room is password protected.",
}


class RelayError(Exception):
    """A Chaturbate stream could not be opened; the message is for the user."""


class FetchResult(NamedTuple):
    status: int
    content_type: str
    body: bytes
    location: str = ""  # Location header of a redirect, if any


# fetch(url, extra_headers=None) -> FetchResult. Redirects are NOT followed.
Fetcher = Callable[..., FetchResult]


def _now():
    # type: -> float
    return time.monotonic()


def _new_browser_session():
    # type: -> Any
    from curl_cffi import requests as curl_requests
    try:
        # One curl handle per session, not per thread (newer curl_cffi only).
        return curl_requests.Session(impersonate=IMPERSONATE, use_thread_local_curl=False)
    except TypeError:
        return curl_requests.Session(impersonate=IMPERSONATE)


class CurlFetcher(object):
    """GETs a URL the way Chrome on chaturbate.com would. Thread-safe.

    A curl_cffi session is used by one thread at a time, so idle ones wait in
    a pool and each request borrows one; a session keeps its connection to the
    CDN open, which saves a TLS handshake per segment.
    """

    def __init__(self):
        # type:  -> None
        self._idle = queue.SimpleQueue()

    def __call__(self, url, extra_headers=None):
        # type: (str, dict) -> FetchResult
        try:
            session = self._idle.get_nowait()
        except queue.Empty:
            session = _new_browser_session()
        try:
            headers = dict(BROWSER_HEADERS)
            headers.update(extra_headers or {})
            resp = session.get(url, headers=headers, timeout=FETCH_TIMEOUT, allow_redirects=False)
            result = FetchResult(
                int(resp.status_code),
                str(resp.headers.get("content-type") or ""),
                bytes(resp.content),
                str(resp.headers.get("location") or ""),
            )
        except Exception:
            close = getattr(session, "close", None)
            if close is not None:
                try:
                    close()
                except Exception:
                    pass
            raise
        self._idle.put(session)
        return result


CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
# Chrome's TLS 1.2 cipher order (TLS 1.3 suites are fixed by OpenSSL, in Chrome's order).
CHROME_CIPHERS = ":".join([
    "ECDHE-ECDSA-AES128-GCM-SHA256", "ECDHE-RSA-AES128-GCM-SHA256",
    "ECDHE-ECDSA-AES256-GCM-SHA384", "ECDHE-RSA-AES256-GCM-SHA384",
    "ECDHE-ECDSA-CHACHA20-POLY1305", "ECDHE-RSA-CHACHA20-POLY1305",
    "ECDHE-RSA-AES128-SHA", "ECDHE-RSA-AES256-SHA",
    "AES128-GCM-SHA256", "AES256-GCM-SHA384", "AES128-SHA", "AES256-SHA",
])


def _chrome_like_context():
    # type: -> aal.SSLContext
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        ctx.set_ciphers(CHROME_CIPHERS)
    except ssl.SSLError:
        pass  # keep the library default
    try:
        ctx.set_alpn_protocols(["http/1.1"])
    except (NotImplementedError, ssl.SSLError):
        pass
    ctx.load_default_certs()  # the system store (custom/corporate CAs included)
    try:
        import certifi  # often present on Kodi (script.module.certifi): add its bundle too
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


class StdlibFetcher(object):
    """Best-effort Chrome imitation with only the standard library. Thread-safe.

    It cannot reproduce Chrome's exact TLS ClientHello (extension order, GREASE,
    HTTP/2 settings), but it changes the cipher list, drops Python's default
    request headers and sends Chrome's header set in Chrome's order, which is
    enough for servers that only reject recognisably non-browser clients.
    """

    def __init__(self):
        # type: -> None
        self._ctx = _chrome_like_context()
        self._pool = {}  # host -> queue of idle HTTPSConnection
        self._lock = threading.Lock()

    def _headers(self, host, extra=None):
        # type: (str, dict) -> list
        same = host == "chaturbate.com" or host.endswith(".chaturbate.com")
        return [
            ("Connection", "keep-alive"),
            ("sec-ch-ua", '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"'),
            ("sec-ch-ua-mobile", "?0"),
            ("sec-ch-ua-platform", '"Windows"'),
            ("User-Agent", CHROME_UA),
            ("Accept", "*/*"),
            ("Origin", BROWSER_HEADERS["Origin"]),
            ("Sec-Fetch-Site", "same-origin" if same else "cross-site"),
            ("Sec-Fetch-Mode", "cors"),
            ("Sec-Fetch-Dest", "empty"),
            ("Referer", BROWSER_HEADERS["Referer"]),
            ("Accept-Encoding", "gzip, deflate"),
            ("Accept-Language", "en-US,en;q=0.9"),
        ] + list((extra or {}).items())

    def _borrow(self, host, fresh):
        # type: (str, bool) -> Any
        if not fresh:
            with self._lock:
                idle = self._pool.get(host)
            if idle is not None:
                try:
                    return idle.get_nowait()
                except queue.Empty:
                    pass
        return http_client.HTTPSConnection(host, context=self._ctx, timeout=FETCH_TIMEOUT)

    def _give_back(self, host, conn):
        # type: (str, Any) -> None
        with self._lock:
            self._pool.setdefault(host, queue.Queue()).put(conn)

    def __call__(self, url, extra_headers=None):
        # type: (str, dict) -> FetchResult
        parts = urllib_parse.urlsplit(url)
        host = parts.netloc
        target = parts.path or "/"
        if parts.query:
            target += "?" + parts.query
        last_error = None
        for fresh in (False, True):  # a pooled connection may have gone stale: retry once
            conn = self._borrow(host, fresh)
            try:
                conn.putrequest("GET", target, skip_host=False, skip_accept_encoding=True)
                for name, value in self._headers(host, extra_headers):
                    conn.putheader(name, value)
                conn.endheaders()
                resp = conn.getresponse()
                body = resp.read()
                encoding = (resp.getheader("Content-Encoding") or "").lower()
                if encoding == "gzip":
                    body = gzip.decompress(body)
                elif encoding == "deflate":
                    try:
                        body = zlib.decompress(body)
                    except zlib.error:
                        body = zlib.decompress(body, -zlib.MAX_WBITS)
                result = FetchResult(
                    resp.status,
                    resp.getheader("Content-Type") or "",
                    body,
                    resp.getheader("Location") or "",
                )
                if resp.will_close:
                    conn.close()
                else:
                    self._give_back(host, conn)
                return result
            except Exception as e:
                last_error = e
                try:
                    conn.close()
                except Exception:
                    pass
        raise last_error


def curl_cffi_available():
    # type: -> bool
    try:
        import curl_cffi  # noqa: F401
        return True
    except Exception:
        return False


def default_fetcher():
    # type: -> Fetcher
    """curl_cffi (true Chrome fingerprint) if installed, else the stdlib imitation."""
    return CurlFetcher() if curl_cffi_available() else StdlibFetcher()


def _origin(url):
    # type: (str) -> str
    parts = urllib_parse.urlsplit(url)
    return "{}://{}".format(parts.scheme, parts.netloc)


def rewrite_playlist(text, playlist_url, prefix):
    # type: (str, str, str) -> str
    """Point every link in an HLS playlist that leads to ``playlist_url``'s host at ``prefix``.

    Links are resolved against ``playlist_url`` first, so relative and
    absolute-path forms both work. Links to any other host are left alone:
    the relay would not fetch them anyway.
    """
    origin = _origin(playlist_url)

    def local(uri):
        # type: (str) -> str
        resolved = urllib_parse.urljoin(playlist_url, uri)
        parts = urllib_parse.urlsplit(resolved)
        if _origin(resolved) != origin or parts.scheme != "https":
            return uri
        return prefix + parts.path + ("?" + parts.query if parts.query else "")

    lines = []
    for line in text.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        ending = line[len(stripped):]
        if not stripped:
            lines.append(line)
        elif stripped.startswith("#"):
            lines.append(
                _URI_ATTR_RE.sub(lambda m: 'URI="{}"'.format(local(m.group(1))), stripped) + ending
            )
        else:
            lines.append(local(stripped.strip()) + ending)
    return "".join(lines)


def _sid_of(url):
    # type: (str) -> str
    """The session id in a URL ``open()`` returned."""
    return urllib_parse.urlsplit(url).path.lstrip("/").partition("/")[0]


def _is_playlist(url, content_type, body):
    # type: (str, str, bytes) -> bool
    return (
        "mpegurl" in content_type.lower()
        or urllib_parse.urlsplit(url).path.endswith(".m3u8")
        or body[:7] == b"#EXTM3U"
    )


def _playlist_with_endlist(playlist):
    # type: (bytes) -> bytes
    if b"#EXT-X-ENDLIST" in playlist:
        return playlist
    if not playlist:
        return b"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXT-X-ENDLIST\n"
    return playlist.rstrip(b"\r\n") + b"\n#EXT-X-ENDLIST\n"


@dataclass
class _Session:
    sid: str
    owner_key: str
    room: str
    edge_origin: str
    master: bytes
    prefix: str = ""  # absolute local base, e.g. http://127.0.0.1:54835/<sid>
    media_playlists: dict = field(default_factory=dict)
    ended_media_playlists: dict = field(default_factory=dict)
    last_used: float = field(default_factory=_now)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keep-alive: the player fetches a segment every second

    def _respond(self, send_body):
        # type: (bool) -> None
        result = self.server.relay._serve(self.path)
        body = result.body
        self.send_response(result.status)
        self.send_header("Content-Type", result.content_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def do_GET(self):
        # type: -> None
        self._respond(True)

    def do_HEAD(self):
        # type: -> None
        self._respond(False)

    def log_message(self, format, *args: Any):
        # type: (str) -> None
        logger.debug("relay: " + format, *args)


class _RelayServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, relay):
        # type: (ChaturbateRelay) -> None
        self.relay = relay
        super().__init__(("127.0.0.1", 0), _Handler)

    def handle_error(self, request, client_address):
        # type: (Any, Any) -> None
        error = sys.exc_info()[1]
        if isinstance(error, (BrokenPipeError, ConnectionResetError)):
            logger.debug("Chaturbate relay: player disconnected (%s)", error)
            return
        logger.warning("Chaturbate relay request failed", exc_info=True)


class ChaturbateRelay(object):
    """Serves Chaturbate streams to a local player. One instance serves every stream."""

    def __init__(self, fetch=None):
        # type: (Optional[Fetcher]) -> None
        self._fetch = fetch if fetch is not None else default_fetcher()
        self._lock = threading.Lock()
        self._sessions = {}
        self._server = None

    # --- streams ---------------------------------------------------------------------------

    def open(self, room, owner_key="default", cookie_header=""):
        # type: (str, str, str) -> str
        """Start relaying ``room``; return the URL to give the player.

        Blocks for two requests to Chaturbate. A session already open for
        ``owner_key`` is replaced. A session ends once nothing has asked for it
        in ``IDLE_TIMEOUT``, or on ``close()``/``shutdown()``.
        ``cookie_header`` (``"sessionid=...; csrftoken=..."``) is sent to
        chaturbate.com only, on the room API request - never to the video CDN.
        Raises ``RelayError`` with a message for the user.
        """
        if not _ROOM_RE.fullmatch(room):
            raise RelayError('"{}" is not a Chaturbate username.'.format(room))

        master_url = self._playlist_url(room, cookie_header)
        try:
            result = self._fetch(master_url)
        except RelayError:
            raise
        except Exception as e:
            raise RelayError("Could not reach Chaturbate's video server: {}".format(e))
        if result.status != 200:
            hint = ""
            if result.status == 403 and isinstance(self._fetch, StdlibFetcher):
                hint = (" The built-in browser imitation was not accepted; installing "
                        "the curl_cffi Python package would give a real Chrome fingerprint.")
            raise RelayError(
                "Chaturbate's video server refused the stream for {} (HTTP {}). "
                "Try again in a moment; if it keeps happening, Chaturbate may have "
                "changed how its player connects.{}".format(room, result.status, hint)
            )

        sid = secrets.token_urlsafe(16)
        port = self._ensure_server()
        # Absolute links (with the port): some players, e.g. inputstream.adaptive on
        # Kodi 21, drop the port when resolving "/path" links against the playlist URL.
        prefix = "http://127.0.0.1:{}/{}".format(port, sid)
        master = rewrite_playlist(result.body.decode("utf-8", "replace"), master_url, prefix)
        session = _Session(sid, owner_key, room, _origin(master_url), master.encode(), prefix)
        with self._lock:
            self._drop_idle()
            for old in [s for s in self._sessions.values() if s.owner_key == owner_key]:
                del self._sessions[old.sid]
            self._sessions[sid] = session
        logger.info("Relaying Chaturbate stream for %s", room)
        return "http://127.0.0.1:{}/{}/master.m3u8".format(port, sid)

    def close(self, url):
        # type: (str) -> None
        """Stop relaying the session behind ``url`` now."""
        with self._lock:
            self._sessions.pop(_sid_of(url), None)

    def shutdown_if_idle(self):
        # type: -> bool
        """Stop the server if no session is left. Returns True when it was stopped."""
        with self._lock:
            self._drop_idle()
            if self._sessions:
                return False
            server, self._server = self._server, None
        if server is not None:
            server.shutdown()
            server.server_close()
        return True

    def shutdown(self):
        # type: -> None
        """End every session and stop the server."""
        with self._lock:
            self._sessions.clear()
            server, self._server = self._server, None
        if server is not None:
            server.shutdown()
            server.server_close()

    # --- internals -------------------------------------------------------------------------

    def _playlist_url(self, room, cookie_header=""):
        # type: (str, str) -> str
        """Ask Chaturbate's room API for the room's (single-use) playlist URL."""
        extra = {"Cookie": cookie_header} if cookie_header else None
        try:
            result = self._fetch(CONTEXT_URL.format(room=room), extra)
        except RelayError:
            raise
        except Exception as e:
            raise RelayError("Could not reach Chaturbate: {}".format(e))
        if 300 <= result.status < 400:
            where = urllib_parse.urlsplit(result.location).path.lower()
            if any(k in where for k in ("age", "verif", "login", "auth")):
                hint = (
                    "Chaturbate wants you to sign in / verify your age from your location "
                    "(for example UK or Germany). Log in with a verified account in a browser "
                    "and put its sessionid in the Chaturbate Authentication Cookie setting."
                    if not cookie_header else
                    "Chaturbate redirected to a sign-in / age verification page even though a "
                    "session cookie was sent. The sessionid may be expired or from an account "
                    "that is not age-verified for your location."
                )
            else:
                hint = "Chaturbate redirected the request (HTTP {}).".format(result.status)
            raise RelayError("{} ({})".format(hint, room))
        if result.status != 200:
            raise RelayError("Chaturbate did not answer for {} (HTTP {}).".format(room, result.status))
        try:
            data = json.loads(result.body)
        except ValueError:
            raise RelayError("Chaturbate sent something unexpected for {}.".format(room))
        if not isinstance(data, dict):
            raise RelayError("Chaturbate sent something unexpected for {}.".format(room))

        status = str(data.get("room_status") or "")
        url = data.get("hls_source")
        if status != "public" or not isinstance(url, str) or not url:
            template = _ROOM_STATUS_TEXT.get(
                status, "Chaturbate did not offer a stream for {room} (room status: {status})."
            )
            raise RelayError(template.format(room=room, status=status or "unknown"))
        if urllib_parse.urlsplit(url).scheme != "https":
            raise RelayError("Chaturbate sent an unexpected stream address for {}.".format(room))
        return url

    def _ensure_server(self):
        # type: -> int
        with self._lock:
            if self._server is None:
                self._server = _RelayServer(self)
                threading.Thread(
                    target=self._server.serve_forever,
                    daemon=True,
                    name="chaturbate-relay",
                ).start()
            return int(self._server.server_address[1])

    def _drop_idle(self):
        # type:  -> None
        """Forget sessions nothing has asked for lately. Caller holds the lock."""
        now = _now()
        for stale in [s for s in self._sessions.values() if now - s.last_used > IDLE_TIMEOUT]:
            logger.info("Chaturbate relay session for %s ended (idle)", stale.room)
            del self._sessions[stale.sid]

    def _serve(self, path):
        # type: (str) -> FetchResult
        """Answer one request from the player."""
        sid, _, rest = path.lstrip("/").partition("/")
        resource_path = urllib_parse.urlsplit(rest).path
        is_media_playlist = resource_path.lower().endswith(".m3u8") and resource_path != "master.m3u8"
        with self._lock:
            self._drop_idle()
            session = self._sessions.get(sid)
            if session is not None:
                session.last_used = _now()
                ended_playlist = session.ended_media_playlists.get(resource_path) if is_media_playlist else None
        if session is None:
            return FetchResult(404, "text/plain", b"no such stream")
        if rest == "master.m3u8":
            return FetchResult(200, "application/vnd.apple.mpegurl", session.master)
        if ended_playlist:
            return FetchResult(200, "application/vnd.apple.mpegurl", ended_playlist)

        upstream = "{}/{}".format(session.edge_origin, rest)
        if _origin(upstream) != session.edge_origin or any(c in rest for c in "\\\r\n"):
            return FetchResult(404, "text/plain", b"not relayed")
        try:
            result = self._fetch(upstream)
        except Exception as e:
            logger.warning("Chaturbate relay fetch failed: %s", e)
            return FetchResult(502, "text/plain", b"upstream fetch failed")
        if result.status != 200:
            logger.debug("Chaturbate relay: upstream answered %d", result.status)
            if is_media_playlist and 400 <= result.status < 500 and result.status not in (408, 429):
                with self._lock:
                    ended_playlist = _playlist_with_endlist(session.media_playlists.get(resource_path, b""))
                    session.ended_media_playlists[resource_path] = ended_playlist
                logger.info("Chaturbate stream for %s ended (playlist HTTP %d)", session.room, result.status)
                return FetchResult(200, "application/vnd.apple.mpegurl", ended_playlist)
            return result
        if _is_playlist(upstream, result.content_type, result.body):
            text = rewrite_playlist(result.body.decode("utf-8", "replace"), upstream, session.prefix or "/" + sid)
            playlist = text.encode()
            if is_media_playlist:
                if b"#EXT-X-ENDLIST" in playlist:
                    with self._lock:
                        session.ended_media_playlists[resource_path] = playlist
                else:
                    with self._lock:
                        session.media_playlists[resource_path] = playlist
            return FetchResult(200, "application/vnd.apple.mpegurl", playlist)
        return result
