"""
Cumination
Copyright (C) 2023 Team Cumination

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
"""

import base64
import os
import json
import re
import hashlib
import time
import zlib
import xbmc
from six import string_types
from six.moves import urllib_parse, http_cookiejar as cookiejar
from six.moves import urllib_request as request, urllib_error as error
from resources.lib import utils
from resources.lib.adultsite import AdultSite


# ---------------------------------------------------------------------------
# Site registration
# ---------------------------------------------------------------------------

site = AdultSite(
    "hanime",
    "[COLOR hotpink]hanime.tv[/COLOR]",
    "https://hanime.tv",
    "hanime.png",
    "hanime",
)

AUTH_BASE = "https://auth.hanime.tv"
CSRF_URL = "https://ct.hanime.tv/csrf-token"
_CSRF_ERRORS = {"CSRF_ERROR_1", "CSRF_ERROR_2", "CSRF_ERROR_3", "CSRF_ERROR_4"}
_HANDSHAKE_KEY = hashlib.sha256(b"htv-insecure-handshake-v1").digest()
_HANDSHAKE_AAD = b"htv-insecure-v1"
SESSIONS_URL = AUTH_BASE + "/api/v11/login"
SEARCH_URL = "https://guest.freeanimehentai.net/api/v11/search_hvs"
SEARCH_PAGE_SIZE = 24

_UA_SEARCH = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
getinput = utils._get_keyboard


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _log(msg, level=xbmc.LOGDEBUG):
    xbmc.log("[hanime] " + str(msg), level)


def is_logged_in():
    if utils.addon.getSetting("htvauthversion") != "11":
        return False
    try:
        expires = int(utils.addon.getSetting("htvsessionexpires") or 0)
    except ValueError:
        return False
    return (utils.addon.getSetting("htvlogged") == "true"
            and (not expires or time.time() < expires)
            and any(_is_hanime_cookie(cookie) and not cookie.is_expired()
                    for cookie in utils.cj))


def _strip_html(text):
    return _HTML_TAG_RE.sub("", text).strip()


def sha256(s):
    return hashlib.sha256(s.encode()).hexdigest()


def _build_context_url(mode, **kwargs):
    params = dict(kwargs, mode="hanime." + mode)
    return utils.addon_sys + "?" + urllib_parse.urlencode(params)


def _is_uncensored(video):
    censored = video.get("is_censored")
    return censored is False or (censored is None and any(
        tag.lower() == "uncensored" for tag in (video.get("tags") or [])))


# ---------------------------------------------------------------------------
# Handshake token encoding
# ---------------------------------------------------------------------------


def _encode_handshake_bytes(data):
    return base64.b64encode(data).decode("ascii")


def _decode_handshake_bytes(data):
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _seal_handshake(payload):
    from resources.lib.jscrypto import aesgcm

    iv = os.urandom(12)
    ciphertext, tag = aesgcm.encrypt(_HANDSHAKE_KEY, iv, json.dumps(payload).encode("utf-8"), _HANDSHAKE_AAD)
    envelope = dict(v=1, alg="AES-256-GCM", iv=_encode_handshake_bytes(iv),
                    tag=_encode_handshake_bytes(tag), data=_encode_handshake_bytes(ciphertext))
    return _encode_handshake_bytes(json.dumps(envelope).encode("utf-8"))


def _open_handshake(token):
    from resources.lib.jscrypto import aesgcm

    envelope = json.loads(_decode_handshake_bytes(token).decode("utf-8"))
    if envelope.get("v") != 1 or envelope.get("alg") != "AES-256-GCM":
        raise ValueError("Unsupported handshake token format")
    plaintext = aesgcm.decrypt(_HANDSHAKE_KEY, _decode_handshake_bytes(envelope["iv"]), _decode_handshake_bytes(envelope["data"]),
                        _decode_handshake_bytes(envelope["tag"]), _HANDSHAKE_AAD)
    return json.loads(plaintext.decode("utf-8"))

# ---------------------------------------------------------------------------
# Cookie authentication
# ---------------------------------------------------------------------------


class _HanimeApiError(Exception):
    def __init__(self, status, data):
        self.status = status
        self.error_id = data.get("error_id") if isinstance(data, dict) else None
        message = data.get("message") if isinstance(data, dict) else None
        super(_HanimeApiError, self).__init__(message or "Hanime returned HTTP {0}".format(status))


def _is_hanime_cookie(cookie):
    domain = cookie.domain.lstrip(".").lower()
    return domain == "hanime.tv" or domain.endswith(".hanime.tv")


def _merge_solver_cookies(jar, cookies):
    for item in cookies:
        domain = item.get("domain", "")
        if not domain or not item.get("name") or item.get("value") is None:
            continue
        expires = item.get("expires", item.get("expiry"))
        expires = int(expires) if expires and float(expires) > 0 else None
        cookie = cookiejar.Cookie(
            0, item["name"], item["value"], None, False,
            domain, domain.startswith("."), domain.startswith("."),
            item.get("path") or "/", True, bool(item.get("secure", True)),
            expires, expires is None, None, None,
            {"HttpOnly": None} if item.get("httpOnly") else {}, False,
        )
        if _is_hanime_cookie(cookie) and not cookie.is_expired():
            jar.set_cookie(cookie)


def _solver_identity(solution, jar):
    if not isinstance(solution, dict) or solution.get("status") != 200:
        raise ValueError("Solver could not open the Hanime sign-in page")
    page = solution.get("response") or ""
    # FlareSolverr can report HTTP 200 even when the rendered page is a 404.
    if (re.search(r"<title\b[^>]*>\s*Page not found\s*</title>", page, re.I)
            or re.search(r"<h1\b[^>]*>\s*404\s*</h1>", page, re.I)):
        raise ValueError("Solver loaded a Page not found page instead of Hanime login")
    token = solution.get("turnstile_token")
    if not token:
        # Some compatible solvers return the rendered input instead of a token field.
        for tag in re.findall(r"<input\b[^>]*>", page, re.I):
            if re.search(r'''name\s*=\s*["']cf-turnstile-response["']''', tag, re.I):
                value = re.search(r'''value\s*=\s*["']([^"']+)["']''', tag, re.I)
                if value:
                    token = value.group(1)
                    break
    if not token:
        if re.search(r'''name\s*=\s*["']cf-turnstile-response["']''', page, re.I):
            raise ValueError("Turnstile widget loaded but was not completed. Check the Hanime Turnstile Tab setting and solver log.")
        raise ValueError("Login page returned no Turnstile token. Check solver widget support and the Hanime Turnstile Tab setting.")
    agent = solution.get("userAgent")
    if not agent:
        raise ValueError("Solver returned no browser User-Agent")
    _merge_solver_cookies(jar, solution.get("cookies") or [])
    return agent, token


class _HanimeClient(object):
    def __init__(self, jar, header_factory, opener=None):
        self.header_factory = header_factory
        self.opener = opener or request.build_opener(request.HTTPCookieProcessor(jar))
        self.csrf = None

    def _send(self, url, payload=None):
        headers = self.header_factory()
        headers["x-csrf-token"] = self.csrf or "null"
        body = None
        if payload is not None:
            payload = dict(payload)
            if "csrf_token" in payload:
                payload["csrf_token"] = self.csrf
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(url, body, headers)
        try:
            response = self.opener.open(req, timeout=30)
        except error.HTTPError as failure:
            try:
                try:
                    data = json.loads(failure.read().decode("utf-8"))
                except (ValueError, UnicodeError):
                    data = {}
                raise _HanimeApiError(failure.code, data)
            finally:
                failure.close()
        try:
            data = json.loads(response.read().decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Hanime returned invalid account data")
            return data
        finally:
            response.close()

    def refresh_csrf(self):
        self.csrf = None
        data = self._send(CSRF_URL)
        token = data.get("csrf_token")
        if not isinstance(token, type(u"")) or not token:
            raise ValueError("Hanime returned no CSRF token")
        self.csrf = token

    def call(self, path, payload=None):
        if path not in ("login", "keep-alive", "logout"):
            raise ValueError("Unsupported Hanime auth operation")
        if not self.csrf:
            self.refresh_csrf()
        for attempt in range(3):
            try:
                return self._send(AUTH_BASE + "/api/v11/" + path, payload)
            except _HanimeApiError as failure:
                if attempt == 2 or failure.error_id not in _CSRF_ERRORS:
                    raise
                self.refresh_csrf()


def _validate_session(data):
    user = data.get("user")
    if not isinstance(user, dict) or not user.get("id"):
        raise ValueError("Hanime did not return a signed-in user")
    expires = int(data.get("session_expire_at_unix") or 0)
    if expires and expires <= time.time():
        raise ValueError("The Hanime session has expired")
    return user, expires


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------


@site.register(default_mode=True)
def hanime_main():
    site.add_dir("[COLOR hotpink]Uncensored[/COLOR]", "uncensored",
                 "hanime_list", site.img_cat, 0)
    site.add_dir("[COLOR hotpink]Filter by tags[/COLOR]", site.url,
                 "hanime_filter", site.img_search)
    site.add_dir("[COLOR hotpink]Search[/COLOR]", site.url,
                 "hanime_search", site.img_search)
    action = "Logout" if is_logged_in() else "Login"
    site.add_dir("[COLOR hotpink]{0}[/COLOR]".format(action), SESSIONS_URL,
                 "hanime_login", site.img_search, Folder=False)
    hanime_list()


# ---------------------------------------------------------------------------
# Video listing
# ---------------------------------------------------------------------------


def _make_web_headers():
    # Signature format from yuzono/anime-extensions' NativeSignatureProvider.
    timestamp = str(int(time.time()))
    headers = {
        "User-Agent": utils.addon.getSetting("htvbrowserua") or _UA_SEARCH,
        "Accept": "application/json",
        "Origin": site.url,
        "Referer": site.url + "/",
        "x-time": timestamp,
        "x-signature": sha256("{0},Xkdi29,https://hanime.tv,mn2,{0}".format(timestamp)),
        "x-signature-version": "web2",
        "x-csrf-token": "",
    }
    return headers


def _get_hanime_catalog_data():
    data = json.loads(utils._getHtml(SEARCH_URL, headers=_make_web_headers()))
    videos = data.get("data") if isinstance(data, dict) else None
    if not isinstance(videos, list):
        raise ValueError("Invalid catalogue response")
    videos = [video for video in videos if isinstance(video, dict) and video.get("slug")]
    # StorageServer transfers results in small socket chunks and parses Python
    # literals. Keep the large catalogue in one compressed, ASCII-safe value.
    payload = json.dumps(videos, separators=(",", ":")).encode("utf-8")
    return {"zlib": base64.b64encode(zlib.compress(payload)).decode("ascii")}


def _get_hanime_catalog():
    data = utils.cache.cacheFunction(_get_hanime_catalog_data)
    return json.loads(zlib.decompress(base64.b64decode(data["zlib"])).decode("utf-8"))


def _get_hanime_tags():
    catalogue = _get_hanime_catalog()
    return sorted({tag.strip().lower() for video in catalogue
                   for tag in (video.get("tags") or [])
                   if isinstance(tag, string_types) and tag.strip()})


def _filter_search_catalog(videos, search, tags, uncensored_only):
    query = search.strip().lower()
    required_tags = set(tag.lower() for tag in tags)
    matches = []
    for video in videos:
        if required_tags and not required_tags.issubset(
            tag.lower() for tag in (video.get("tags") or [])
        ):
            continue
        if uncensored_only and not _is_uncensored(video):
            continue
        if query:
            fields = [video.get(key) or "" for key in ("name", "search_titles", "brand")]
            fields.extend(video.get("tags") or [])
            if not any(query in field.lower() for field in fields):
                continue
        matches.append(video)
    return sorted(matches, key=lambda video: int(video.get("created_at_unix") or 0), reverse=True)


def _get_hanime_page(url, search, page):
    # Keep both cache layers keyed by stable arguments, without signed headers.
    # Reopening a page then reads only 24 records, not the entire catalogue.
    uncensored_only = url == "uncensored"
    tags = url.split("|") if url and not uncensored_only else []
    catalogue = _get_hanime_catalog()
    matches = _filter_search_catalog(catalogue, search, tags, uncensored_only)
    start = page * SEARCH_PAGE_SIZE
    return {"videos": matches[start:start + SEARCH_PAGE_SIZE],
            "has_next": start + SEARCH_PAGE_SIZE < len(matches)}


def _video_date(video, field):
    value = video.get(field)
    if value:
        try:
            return time.strftime("%Y-%m-%d", time.strptime(str(value)[:10], "%Y-%m-%d"))
        except (ValueError, TypeError):
            pass
    try:
        timestamp = float(video.get(field + "_unix") or 0)
        return time.strftime("%Y-%m-%d", time.gmtime(timestamp)) if timestamp > 0 else ""
    except (ValueError, TypeError, OverflowError, OSError):
        return ""


@site.register()
def hanime_list(url="", search="", page=0, keyword=None):
    if keyword is not None:
        search = keyword

    try:
        page = max(0, int(page))
        listing = utils.cache.cacheFunction(_get_hanime_page, url, search, page)
        videos = listing["videos"]
    except Exception as e:
        _log("hanime_list error: " + str(e), xbmc.LOGERROR)
        utils.notify("Error", "Search failed: " + str(e))
        utils.eod()
        return

    logged_in = is_logged_in()
    tags_label = utils.i18n("video_tags")
    date_fields = (("created_at", utils.i18n("added")),
                   ("released_at", utils.i18n("date_released")))

    for video in videos:
        name = video.get("name", "Unknown")
        if _is_uncensored(video):
            name += " [COLOR hotpink][I]Uncensored[/I][/COLOR]"

        videoid = video["slug"]

        img = (video.get("cover_url") or "") + "|Referer=https://hanime.tv/"
        fanart = (video.get("poster_url") or "") + "|Referer=https://hanime.tv/"

        raw_plot = _strip_html(video.get("description") or "")
        if utils.PY2:
            raw_plot = raw_plot.encode("ascii", "ignore")
        video_tags = ", ".join(sorted(video.get("tags") or []))
        details = ["[COLOR hotpink][I]{0}: {1}[/I][/COLOR]".format(tags_label, video_tags)]
        for field, label in date_fields:
            date = _video_date(video, field)
            if date:
                details.append("{0}: {1}".format(label, date))
        plot = "\n".join(details) + "\n\n" + raw_plot

        contextmenu = [
            (
                "[COLOR deeppink]Check other episodes[/COLOR]",
                "RunPlugin({0})".format(_build_context_url("hanime_eps", url=videoid)),
            ),
            (
                "[COLOR deeppink]Choose stream...[/COLOR]",
                "RunPlugin({0})".format(
                    _build_context_url("hanime_choose_stream", url=videoid, name=name)
                ),
            ),
        ]

        site.add_download_link(
            name,
            videoid,
            "hanime_play_combined",
            img,
            plot,
            noDownload=not logged_in,
            contextm=contextmenu,
            fanart=fanart,
        )

    if listing["has_next"]:
        site.add_dir("Next Page", url, "hanime_list", site.img_next, page + 1, keyword=search)

    utils.eod()


# ---------------------------------------------------------------------------
# Search & filter
# ---------------------------------------------------------------------------


@site.register()
def hanime_search(url, keyword=None):
    if not keyword:
        site.search_dir(url, "hanime_search")
    else:
        hanime_list("", keyword, 0)


@site.register()
def hanime_filter():
    try:
        tags = utils.cache.cacheFunction(_get_hanime_tags)
    except Exception as error:
        _log("Tag catalogue failed: " + type(error).__name__, xbmc.LOGERROR)
        utils.notify(utils.i18n("error"), utils.i18n("catalogue_tags_failed"))
        return
    if not tags:
        utils.notify("Hanime", utils.i18n("no_catalogue_tags"))
        return
    selected = utils.dialog.multiselect(utils.i18n("select_tags"), tags)
    if selected:
        hanime_list("|".join(tags[index] for index in selected), "", 0)


# ---------------------------------------------------------------------------
# Stream resolution
# ---------------------------------------------------------------------------


def _player_headers():
    return {"User-Agent": utils.addon.getSetting("htvbrowserua") or _UA_SEARCH, "Referer": "https://player.hanime.tv/",
            "Origin": "https://player.hanime.tv"}


def _stream_url(url):
    return url + "|" + urllib_parse.urlencode(_player_headers())


def _source_height(stream):
    value = stream.get("height") or stream.get("label") or ""
    match = re.search(r"\d+", str(value))
    return int(match.group()) if match else 0


def _handshake_sources(data):
    streams = data.get("sources") or []
    # Log only metadata: no URLs, credentials, cookies or encrypted tokens.
    summary = [{"kind": stream.get("kind"), "height": _source_height(stream),
                "has_src": bool(stream.get("src")), "has_url": bool(stream.get("url"))}
               for stream in streams if isinstance(stream, dict)]
    _log("Handshake source metadata: " + json.dumps(summary), utils.LOGINFO)
    return [stream for stream in streams if isinstance(stream, dict)
            and stream.get("kind") == "normal" and (stream.get("src") or stream.get("url"))]


def _playlist_streams(url, height=0):
    """Expand a master playlist; keep media playlists playable as a single source."""
    playlist = utils._getHtml(url, headers=_player_headers())
    if not playlist or not playlist.lstrip().startswith("#EXTM3U"):
        raise ValueError("The stream server did not return an HLS playlist")
    sources = {}
    pending_height = None
    for line in playlist.splitlines():
        line = line.strip()
        if line.startswith("#EXT-X-STREAM-INF:"):
            resolution = re.search(r"RESOLUTION=\d+x(\d+)", line)
            pending_height = int(resolution.group(1)) if resolution else height
        elif line and not line.startswith("#") and pending_height is not None:
            sources[pending_height] = (_stream_url(urllib_parse.urljoin(url, line)), None)
            pending_height = None
    return sources or {height: (_stream_url(url), None)}


def get_videos(slug):
    """Obtain fresh streams from the v11 handshake, including its response header."""
    try:
        client = _auth_client()
        # Warm up website cookies before signing the auth-host request.
        try:
            utils._getHtml(site.url + "/videos/hentai/" + urllib_parse.quote(slug),
                           headers=_make_web_headers())
        except Exception:
            _log("Video page warmup failed", xbmc.LOGWARNING)
        headers = _make_web_headers()
        headers.update({"Content-Type": "application/json", "x-csrf-token": "null"})
        if is_logged_in():
            try:
                _store_session(client.call("keep-alive"))
            except _HanimeApiError as error:
                if error.status == 401:
                    clear_login()
                    utils.notify("Hanime", "Session expired; please log in again")
                raise
            _log("Server account premium: " + utils.addon.getSetting("htvpremium"), utils.LOGINFO)
            headers = _make_web_headers()
            headers.update({"Content-Type": "application/json", "x-csrf-token": client.csrf})
        payload = {"timestamp_unix": int(headers["x-time"]),
                   "directive": "htv_player_handshake", "slug": slug}
        body = json.dumps({"token": _seal_handshake(payload)}).encode("utf-8")
        request = utils.Request("https://auth.hanime.tv/api/v11/handshake", body, headers)
        # Do not use the body-only HTML cache: x-token is in the response headers,
        # and both the request token and returned stream URLs expire.
        # Use the same cookie-aware opener as keep-alive. Player/ResolveURL
        # initialization may replace urllib's process-wide default opener.
        response = client.opener.open(request, timeout=30)
        try:
            token = response.info().get("x-token")
        finally:
            response.close()
        if not token:
            raise ValueError("The playback server did not return a handshake token")
        data = _open_handshake(token)
        sources = {}
        for stream in _handshake_sources(data):
            url = urllib_parse.urljoin(site.url + "/", stream.get("src") or stream["url"])
            if urllib_parse.urlsplit(url).scheme not in ("http", "https"):
                continue
            try:
                variants = _playlist_streams(url, _source_height(stream))
            except Exception as error:
                _log("Playlist failed for {0}p: {1}".format(_source_height(stream), type(error).__name__), xbmc.LOGWARNING)
                continue
            for height, entry in variants.items():
                sources.setdefault(height, entry)
        _log("Resolved stream heights: " + str(sorted(sources)), utils.LOGINFO)
        return sources
    except Exception as error:
        # Never log tokens, credentials or signed stream URLs.
        _log("Playback failed: " + type(error).__name__, xbmc.LOGERROR)
        utils.notify("Error", "Hanime playback failed: " + type(error).__name__)
        return {}


# ---------------------------------------------------------------------------
# Playback
# ---------------------------------------------------------------------------


def _play_video(url, name, download=False, choose_stream=False):
    # Resolve before loading VideoPlayer/ResolveURL, using the account's opener.
    streams = get_videos(url)
    if not streams:
        utils.notify("Error", "Could not retrieve any video streams")
        return
    prefix = "HLS " if choose_stream else ""
    options = {"{0}{1}p".format(prefix, height): entry
               for height, entry in streams.items()}
    quality_key = lambda label: int(label.split()[-1][:-1])
    _log("Playback quality options: " + str(sorted(streams)), utils.LOGINFO)
    if choose_stream:
        selected = utils.selector("Choose stream", options, sort_by=quality_key, reverse=True)
    else:
        selected = utils.prefquality(options, sort_by=quality_key, reverse=True)
    if selected:
        vp = utils.VideoPlayer(name, download or False, IA_check="IA")
        vp.play_from_direct_link(selected[0])


@site.register()
def hanime_play_combined(url, name, download=False, only_m3u8=False):
    # Keep the legacy plugin argument; v11 always returns HLS streams.
    _play_video(url, name, download=download)


@site.register()
def hanime_choose_stream(url, name):
    _play_video(url, name, choose_stream=True)


# ---------------------------------------------------------------------------
# Episodes
# ---------------------------------------------------------------------------


@site.register()
def hanime_eps(url):
    try:
        videos = _get_hanime_catalog()
        current = next((video for video in videos if video["slug"] == url), None)
        if not current:
            utils.notify("Notify", "No other episodes found")
            return
        def series_name(video):
            return re.sub(r"(?: Ep\.? )?\s*\d{1,3}$", "", video.get("name") or "").strip()
        episodes = {video["name"]: video["slug"] for video in videos
                    if series_name(video) == series_name(current)
                    and video.get("brand") == current.get("brand")}
        if len(episodes) < 2:
            utils.notify("Notify", "No other episodes found")
            return
        selected = utils.selector("Choose episode", episodes)
        if selected:
            name = next(name for name, slug in episodes.items() if slug == selected)
            hanime_play_combined(selected, name)
    except Exception as error:
        utils.notify("Error", "Could not load episodes: " + type(error).__name__)


# ---------------------------------------------------------------------------
# Login / logout
# ---------------------------------------------------------------------------


def _auth_client():
    return _HanimeClient(utils.cj, _make_web_headers)


def _store_session(data):
    user, expires = _validate_session(data)
    # Persist browser session cookies too (some have no explicit expiry).
    utils.cj.save(utils.cookiePath, ignore_discard=True, ignore_expires=False)
    utils.addon.setSetting("htvauthversion", "11")
    utils.addon.setSetting("htvsessionexpires", str(expires))
    utils.addon.setSetting("htvpremium", "true" if user.get("is_able_to_access_premium") else "false")
    utils.addon.setSetting("htvlogged", "true")


def _solve_login_identity():
    endpoint = (utils.addon.getSetting("fs_host") or "").strip().rstrip("/")
    if not endpoint:
        raise ValueError("Configure the FlareSolverr/Byparr server in Cumination settings first")
    if not endpoint.endswith("/v1"):
        endpoint += "/v1"
    # A standalone GET avoids the shared manager, which destroys all solver sessions.
    # Credentials are sent directly to Hanime, never included in this solver request.
    payload = {"cmd": "request.get", "url": site.url + "/login",
               "maxTimeout": 60000, "waitInSeconds": 3}
    tabs = int(utils.addon.getSetting("htvturnstiletabs") or 0)
    if tabs < 0:
        raise ValueError("Hanime Turnstile Tab setting must be zero or a positive number")
    # Hanime focuses Email on mount. The expected next stops are Password,
    # Show password, and Turnstile. Keep this count configurable for layout changes.
    # Omitting this parameter disables FlareSolverr's form-token solver entirely.
    payload["tabs_till_verify"] = tabs or 3
    body = json.dumps(payload).encode("utf-8")
    response = utils.urlopen(utils.Request(endpoint, body, {"Content-Type": "application/json"}), timeout=70)
    try:
        result = json.loads(response.read().decode("utf-8"))
    finally:
        response.close()
    if result.get("status") != "ok":
        raise ValueError("The configured solver could not prepare Hanime login")
    return _solver_identity(result.get("solution"), utils.cj)


@site.register()
def hanime_login(action="login"):
    if is_logged_in() and action != "refresh":
        try:
            _auth_client().call("logout", {"csrf_token": None})
        except Exception as error:
            _log("Server logout failed: " + type(error).__name__, xbmc.LOGWARNING)
            utils.dialog.ok("Hanime logout", "Server logout could not be confirmed. The local session will be removed.")
        clear_login()
        xbmc.executebuiltin("Container.Refresh")
        return True
    if action == "refresh":
        try:
            _store_session(_auth_client().call("keep-alive"))
            return True
        except Exception as error:
            utils.notify("Error", "Hanime session refresh failed: " + type(error).__name__)
            return False

    email = utils.addon.getSetting("htvuser") or ""
    password = utils.addon.getSetting("htvpass") or ""
    if not email:
        email = getinput(heading="Hanime email")
    if not password:
        password = getinput(heading="Hanime password", hidden=True)
    if not email or not password:
        return False
    previous_cookies = list(utils.cj)
    previous_agent = utils.addon.getSetting("htvbrowserua") or ""
    try:
        xbmc.executebuiltin("ActivateWindow(busydialognocancel)")
        try:
            utils.notify("Hanime", "Preparing login with the configured solver...")
            agent, challenge = _solve_login_identity()
            utils.addon.setSetting("htvbrowserua", agent)
            client = _auth_client()
            data = client.call("login", {"email": email, "password": password,
                                        "csrf_token": None, "turnstile_token": challenge})
            _store_session(data)
        finally:
            xbmc.executebuiltin("Dialog.Close(busydialognocancel)")
    except Exception as error:
        utils.cj.clear()
        for cookie in previous_cookies:
            utils.cj.set_cookie(cookie)
        utils.addon.setSetting("htvbrowserua", previous_agent)
        # Show a persistent error; never log credentials, cookies or challenge tokens.
        _log("Login failed: " + type(error).__name__, xbmc.LOGERROR)
        message = str(error) if isinstance(error, (ValueError, _HanimeApiError)) else type(error).__name__
        utils.dialog.ok("Hanime login failed", message)
        return False
    utils.notify("Hanime", "Login successful")
    xbmc.executebuiltin("Container.Refresh")
    return True


def clear_login(clear_user=False):
    for cookie in list(utils.cj):
        if _is_hanime_cookie(cookie):
            utils.cj.clear(cookie.domain, cookie.path, cookie.name)
    utils.cj.save(utils.cookiePath, ignore_discard=True, ignore_expires=False)
    for key in ("session_token", "user_license", "htvauthversion", "htvsessionexpires", "htvbrowserua"):
        utils.addon.setSetting(key, "")
    for key in ("htvlogged", "htvpremium"):
        utils.addon.setSetting(key, "false")
    if clear_user:
        utils.addon.setSetting("htvuser", "")
        utils.addon.setSetting("htvpass", "")
