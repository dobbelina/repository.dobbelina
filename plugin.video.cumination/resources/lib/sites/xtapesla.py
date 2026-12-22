'''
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
'''

import base64
import xbmc
import xbmcgui
import json
import random
import re
import string
import time
from resources.lib import utils
from resources.lib.adultsite import AdultSite
import threading
from six.moves.BaseHTTPServer import BaseHTTPRequestHandler, HTTPServer
from six.moves import urllib_error, urllib_parse
from resources.lib.jsunpack import unpack


site = AdultSite('xtapes', '[COLOR hotpink]XTapes.la[/COLOR]', 'https://xtapes.la/', 'xtapes.png', 'xtapes', extract_meta=False)

addon = utils.addon
PROXY_PORT = '8787'
_proxy_servers = {}
_proxy_threads = {}
_proxy_monitors = {}
url = site.url + '?display=tube&filtre=date'


def _gf_mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        a = ((a << 1) ^ 0x11B) & 0xFF if a & 0x80 else (a << 1)
        b >>= 1
    return p


def _gf_inv(a):
    if a == 0:
        return 0
    res, base, exp = 1, a, 254
    while exp:
        if exp & 1:
            res = _gf_mul(res, base)
        base = _gf_mul(base, base)
        exp >>= 1
    return res


def _build_sboxes():
    sbox, inv_sbox = [0] * 256, [0] * 256
    for i in range(256):
        x = y = _gf_inv(i)
        for _ in range(4):
            x = ((x << 1) | (x >> 7)) & 0xFF
            y ^= x
        y ^= 0x63
        sbox[i] = y
        inv_sbox[y] = i
    return sbox, inv_sbox


_SBOX, _INV_SBOX = _build_sboxes()


def _aes_expand_key(key):
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rcon = 1
    for i in range(4, 44):
        temp = w[i - 1][:]
        if i % 4 == 0:
            temp = [_SBOX[b] for b in temp[1:] + temp[:1]]
            temp[0] ^= rcon
            rcon = _gf_mul(rcon, 2)
        w.append([a ^ b for a, b in zip(w[i - 4], temp)])
    return [sum(w[r * 4:(r + 1) * 4], []) for r in range(11)]


def _aes_encrypt_block(block, rks):
    s = [a ^ b for a, b in zip(block, rks[0])]
    for r in range(1, 11):
        s = [_SBOX[b] for b in s]
        s[1], s[5], s[9], s[13] = s[5], s[9], s[13], s[1]
        s[2], s[6], s[10], s[14] = s[10], s[14], s[2], s[6]
        s[3], s[7], s[11], s[15] = s[15], s[3], s[7], s[11]
        if r < 10:
            for c in range(0, 16, 4):
                a0, a1, a2, a3 = s[c], s[c + 1], s[c + 2], s[c + 3]
                s[c] = _gf_mul(a0, 2) ^ _gf_mul(a1, 3) ^ a2 ^ a3
                s[c + 1] = a0 ^ _gf_mul(a1, 2) ^ _gf_mul(a2, 3) ^ a3
                s[c + 2] = a0 ^ a1 ^ _gf_mul(a2, 2) ^ _gf_mul(a3, 3)
                s[c + 3] = _gf_mul(a0, 3) ^ a1 ^ a2 ^ _gf_mul(a3, 2)
        s = [a ^ b for a, b in zip(s, rks[r])]
    return bytes(s)


def _aes_decrypt_block(block, rks):
    s = [a ^ b for a, b in zip(block, rks[10])]
    for r in range(9, -1, -1):
        s[1], s[5], s[9], s[13] = s[13], s[1], s[5], s[9]
        s[2], s[6], s[10], s[14] = s[10], s[14], s[2], s[6]
        s[3], s[7], s[11], s[15] = s[7], s[11], s[15], s[3]
        s = [_INV_SBOX[b] for b in s]
        s = [a ^ b for a, b in zip(s, rks[r])]
        if r > 0:
            for c in range(0, 16, 4):
                a0, a1, a2, a3 = s[c], s[c + 1], s[c + 2], s[c + 3]
                s[c] = _gf_mul(a0, 14) ^ _gf_mul(a1, 11) ^ _gf_mul(a2, 13) ^ _gf_mul(a3, 9)
                s[c + 1] = _gf_mul(a0, 9) ^ _gf_mul(a1, 14) ^ _gf_mul(a2, 11) ^ _gf_mul(a3, 13)
                s[c + 2] = _gf_mul(a0, 13) ^ _gf_mul(a1, 9) ^ _gf_mul(a2, 14) ^ _gf_mul(a3, 11)
                s[c + 3] = _gf_mul(a0, 11) ^ _gf_mul(a1, 13) ^ _gf_mul(a2, 9) ^ _gf_mul(a3, 14)
    return bytes(s)


def _aes_128_cbc_encrypt(data, key, iv):
    rks = _aes_expand_key(key)
    pad = 16 - (len(data) % 16)
    data = data + bytes([pad]) * pad
    out, prev = bytearray(), iv
    for i in range(0, len(data), 16):
        x = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        enc = _aes_encrypt_block(x, rks)
        out.extend(enc)
        prev = enc
    return bytes(out)


def _aes_128_cbc_decrypt(data, key, iv):
    rks = _aes_expand_key(key)
    out, prev = bytearray(), iv
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _aes_decrypt_block(blk, rks)
        out.extend(bytes(a ^ b for a, b in zip(dec, prev)))
        prev = blk
    if out:
        pad = out[-1]
        if 1 <= pad <= 16 and out[-pad:] == bytes([pad]) * pad:
            out = out[:-pad]
    return bytes(out)


def _fix_mojibake(s):
    if any(ord(ch) > 127 for ch in s) and all(ord(ch) < 256 for ch in s):
        try:
            return s.encode('latin-1').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def _extract_stream_urls(obj):
    urls = []
    if isinstance(obj, str) and obj.startswith(('http://', 'https://', '//')):
        return [obj]
    if isinstance(obj, dict):
        for k in ('hls', 'hls2', 'hls3', 'hls4', 'tiktok', 'tiktok_alt', 'file', 'url', 'src'):
            val = obj.get(k)
            if isinstance(val, str) and val.startswith(('http://', 'https://', '//')) and val not in urls:
                urls.append(val)
        for k in ('stream', 'sources', 'data', 'streams', 'video'):
            if k in obj:
                for u in _extract_stream_urls(obj.get(k)):
                    if u not in urls:
                        urls.append(u)
    elif isinstance(obj, list):
        for item in obj:
            for u in _extract_stream_urls(item):
                if u not in urls:
                    urls.append(u)
    return urls


def _resolve_tracking_streams(iframe, raw, host, origin, slug):
    js_urls = re.findall(r'<script[^>]+src=["\']([^"\']+\.js[^"\']*)["\']', raw, re.IGNORECASE)
    for js_path in js_urls:
        js_url = urllib_parse.urljoin(iframe, js_path)
        try:
            js_code = utils._getHtml(js_url, iframe)
        except urllib_error.URLError as e:
            utils.kodilog('xtapes js fetch failed ({}): {}'.format(js_url, e))
            continue
        m_key = re.search(r'this\.keyChars\s*=\s*(\[[^\]]+\])', js_code)
        m_salt = re.search(r'this\.saltChars\s*=\s*(\[[^\]]+\])', js_code)
        if not m_key or not m_salt:
            continue
        try:
            key_chars = [_fix_mojibake(s) for s in json.loads(m_key.group(1))]
            salt_chars = [_fix_mojibake(s) for s in json.loads(m_salt.group(1))]
        except ValueError as e:
            utils.kodilog('xtapes keyChars parse failed ({}): {}'.format(js_url, e))
            continue
        key_hex = (''.join(format(ord(s[0]), 'x') for s in key_chars if s) + format(int(time.time() * 1000) // 86400000, 'x'))[:32].ljust(32, '0')
        iv_hex = (''.join(format(ord(s[0]), 'x') for s in salt_chars if s) + host.encode('utf-8').hex())[:32].ljust(32, '0')
        key_bytes, iv_bytes = bytes.fromhex(key_hex), bytes.fromhex(iv_hex)
        enc_slug = _aes_128_cbc_encrypt(slug.encode('utf-8'), key_bytes, iv_bytes).hex()
        hdrs = {'User-Agent': utils.USER_AGENT, 'Accept': 'application/json, text/plain, */*', 'Referer': iframe, 'Origin': origin}
        for qs in ('?c={}&transport=body'.format(enc_slug), '?c={}&ld=1&transport=body'.format(enc_slug)):
            track_url = '{}/api/stream/tracking{}'.format(origin, qs)
            req = utils.Request(track_url, headers=hdrs)
            try:
                r = utils.urlopen(req, timeout=15)
                resp_hdrs = r.headers
                raw_bytes = r.read()
                r.close()
            except urllib_error.HTTPError as e:
                resp_hdrs = e.headers
                raw_bytes = e.read()
            except urllib_error.URLError as e:
                utils.kodilog('xtapes tracking URLError ({}): {}'.format(track_url, e))
                continue
            enc_resp = resp_hdrs.get('x-tracking') if resp_hdrs else None
            resp = raw_bytes.decode('utf-8', 'ignore')
            if not enc_resp:
                stripped = resp.strip()
                if re.fullmatch(r'[0-9a-fA-F]+', stripped) and len(stripped) >= 32:
                    enc_resp = stripped
                elif stripped:
                    try:
                        resp_json = json.loads(stripped)
                    except ValueError:
                        resp_json = {}
                    enc_resp = resp_json.get('tracking') or (resp_json.get('data') or {}).get('tracking')
                    if not enc_resp:
                        found = [urllib_parse.urljoin(iframe, u) for u in _extract_stream_urls(resp_json)]
                        if found:
                            return found
                if not enc_resp:
                    continue
            try:
                dec_text = _aes_128_cbc_decrypt(bytes.fromhex(enc_resp.strip()), key_bytes, iv_bytes).decode('utf-8')
                dec_json = json.loads(dec_text)
            except ValueError as e:
                utils.kodilog('xtapes tracking decrypt failed ({}): {}'.format(track_url, e))
                continue
            found = [urllib_parse.urljoin(iframe, u) for u in _extract_stream_urls(dec_json)]
            if found:
                return found
    return []


@site.register(default_mode=True)
def List(url=None):
    network_setting = utils.addon.getSetting('xtapes_network')
    networkname_setting = utils.addon.getSetting('xtapes_networkname')
    filter_setting = utils.addon.getSetting('xtapes_filter')
    if not network_setting:
        networkname_setting = 'ALL'
        network_setting = site.url  # + '?display=tube&filtre=date'
        utils.addon.setSetting('xtapes_network', network_setting)
        utils.addon.setSetting('xtapes_networkname', 'ALL')
        filter_setting = '?display=tube&filtre=date'
        utils.addon.setSetting('xtapes_filter', filter_setting)
    if url == site.url:  # or ('/search/' in url):
        url = network_setting + filter_setting

    # filter_setting = utils.addon.getSetting('xtapes_filter')
    # if not filter_setting:
    #     filter_setting = '?display=tube&filtre=date'
    #     utils.addon.setSetting('xtapes_filter', filter_setting)
    #     url = url + filter_setting
    # url = re.sub(r"#038;filtre=[^&]+", "", url) if '?' in url else url
    # url = parse_qs(urlparse(url).query)
    # if '/search/' in url:
    #     # url = url.replace('?display', '&display')
    #     networkname_setting = (parse_qs(urlparse(url).query)).get("s", [""])[0]
    #     networkname_setting = (url.split('/search/')[1]).split('/')[0]

    try:
        current_filter = filter_setting.split('filtre=')[1]
    except:
        current_filter = 'date'
    site.add_dir(
        '[COLOR hotpink]Filters[/COLOR] Sort by: [COLOR yellow][{}][/COLOR] '.format(current_filter) + ('Search:' if '/search/' in url else 'Network/Tag:') + ' [COLOR yellow][{}][/COLOR]'.format(networkname_setting),
        url,
        'filters',
        site.img_filters,
        Folder=False
    )

    # site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/', 'Search', site.img_search)
    url = url.replace('&#038;', '&')       # .replace('&&', '&')
    url = url.replace('#038;', '&')

    html = utils.getHtml(url)
    if 'Sorry, but nothing matched your search criteria.' in html:
        utils.notify(networkname_setting, 'Sorry, but nothing matched your search criteria.')

    delimiter = '<li class="border-radius'
    re_videopage = 'href="([^"]+)"'
    re_name = 'title="([^"]+)"'
    re_img = 'src="([^"]+)"'
    re_duration = r'class="time-infos[^"]*"[^>]*>([^<]+)<'

    utils.videos_list(
        site, 'xtapes.Playvid', html, delimiter,
        re_videopage, re_name, re_img,
        re_duration=re_duration,
        contextm='xtapes.Related'
    )

    re_npurl = r'class="next page-numbers" href="([^"]+)">Next videos'
    # re_npurl = r'<link rel="next" href="([^"]+)" />'
    re_npnr = r'class="next page-numbers" href="[^"]+/(\d+)'
    re_lpnr = r"<a class='page-numbers' href='[^']*/(\d+)[^']*'>\s*[\d,]+\s*</a>(?!.*<a class='page-numbers')"

    utils.next_page(
        site, 'xtapes.List', html,
        re_npurl, re_npnr, re_lpnr=re_lpnr,
        contextm='xtapes.GotoPage'
    )

    utils.eod()


@site.register()
def filters(url):
    html = utils.getHtml(url + '?display=tube&filtre=date')
    container = re.compile(
        r'<li id="menu-item-.+?href="([^"]+)">([^>]+)</a>\s<ul class="sub-menu">',
        re.DOTALL | re.IGNORECASE
    ).findall(html)
    container.append((site.url + "porn-movies-hd/", "Full Movies"))
    container.append(("", "Sort by"))
    if not container:
        return
    labels = [label for url, label in container]
    urls = [url for url, label in container]
    selection = xbmcgui.Dialog().select('Select', labels)
    if selection == 0:
        container = re.compile(
            r'<ul class="sub-menu">(.+?)\s</ul>',
            re.DOTALL | re.IGNORECASE
        ).findall(html)
        if container:
            filters = re.compile(
                r'<li.+?href="([^"]+)">([^<]+)<',
                re.DOTALL | re.IGNORECASE
            ).findall(container[0])
            filters.insert(0, (site.url, "ALL"))
            labels = [label for url, label in filters]
            urls = [url for url, label in filters]
            selection = xbmcgui.Dialog().select('Select filter', labels)
            if selection != -1:
                filter_value = urls[selection].replace('&amp;', '&')
                utils.addon.setSetting('xtapes_network', filter_value)
                utils.addon.setSetting('xtapes_networkname', labels[selection])
                utils.refresh()

    elif selection == 1:
        container = re.compile(
            r'<ul class="sub-menu">(.+?)\s</ul>',
            re.DOTALL | re.IGNORECASE
        ).findall(html)
        if container:
            filters = re.compile(
                r'<li.+?href="([^"]+)">([^<]+)<',
                re.DOTALL | re.IGNORECASE
            ).findall(container[1])
            filters.insert(0, (site.url, "ALL"))
            labels = [label for url, label in filters]
            urls = [url for url, label in filters]
            selection = xbmcgui.Dialog().select('Select filter', labels)
            if selection != -1:
                filter_value = urls[selection].replace('&amp;', '&')
                utils.addon.setSetting('xtapes_network', filter_value)
                utils.addon.setSetting('xtapes_networkname', labels[selection])
                utils.refresh()
    elif selection == 2:
        filter_value = urls[selection]
        utils.addon.setSetting('xtapes_network', filter_value)
        utils.addon.setSetting('xtapes_networkname', labels[selection])
        utils.refresh()
    elif selection == 3:
        container = re.compile(
            r'<ul class="filtre-list">(.+?)\s</ul>',
            re.DOTALL | re.IGNORECASE
        ).findall(html)

        if container:
            filters = re.compile(
                r'<li.+?href="([^"]+)">([^<]+)<',
                re.DOTALL | re.IGNORECASE
            ).findall(container[0])

            labels = [label for url, label in filters]
            urls = [url for url, label in filters]

            selection = xbmcgui.Dialog().select('Select filter', labels)

            if selection != -1:
                filter_value = urls[selection].replace('&amp;', '&')
                utils.addon.setSetting('xtapes_filter', filter_value)
                utils.refresh()

    return


@site.register()
def Related(url):
    contexturl = (utils.addon_sys + "?mode=" + str('xtapes.List') + "&url=" + urllib_parse.quote_plus(url))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url += keyword.replace(' ', '+') + '/page/1/'
        utils.addon.setSetting('xtapes_network', url)
        utils.addon.setSetting('xtapes_networkname', keyword)
        List(url + utils.addon.getSetting("xtapes_filter"))


class HLSProxy(BaseHTTPRequestHandler):
    def do_HEAD(self):
        clean = self.path.lstrip("/")
        self.send_response(200)
        self.send_header("Content-Type", "application/vnd.apple.mpegurl" if clean.startswith("proxy.m3u8") else "application/octet-stream")
        self.end_headers()

    def do_GET(self):
        import requests

        path = self.path
        clean = path.lstrip("/")

        # --- MANIFEST ---
        if clean.startswith("proxy.m3u8"):
            qs = urllib_parse.urlparse(path).query
            params = urllib_parse.parse_qs(qs)
            real_url = params.get("u", [""])[0]
            ref = params.get("ref", [""])[0]
            ua = params.get("ua", ["Mozilla/5.0"])[0]
            q_filter = params.get("q", [""])[0]

            hdrs = {"User-Agent": ua, "Accept": "*/*"}
            if ref:
                rp = urllib_parse.urlparse(ref)
                hdrs["Origin"] = "{}://{}".format(rp.scheme, rp.netloc)
            try:
                text = utils._getHtml(real_url, ref, headers=hdrs, error='raise')
            except urllib_error.URLError as e:
                utils.kodilog('xtapes proxy manifest error ({}): {}'.format(real_url, e))
                self.send_error(502, str(e))
                return
            if '#EXTM3U' not in text:
                utils.kodilog('xtapes proxy non-m3u8 ({})'.format(real_url))
                self.send_error(502, 'Invalid HLS manifest')
                return

            ref_qs = '&ref={}'.format(urllib_parse.quote_plus(ref)) if ref else ''
            ua_qs = '&ua={}'.format(urllib_parse.quote_plus(ua))
            seg_tok = base64.urlsafe_b64encode(json.dumps({'r': ref, 'u': ua}).encode('utf-8')).decode('ascii')

            is_master = '#EXT-X-STREAM-INF' in text
            lines = []
            skip_next = False
            for line in text.splitlines():
                sline = line.strip()
                if not sline:
                    continue
                if is_master:
                    if sline.startswith('#'):
                        if sline.startswith('#EXT-X-STREAM-INF') and q_filter:
                            rez = re.search(r'RESOLUTION=\d+x(\d+)', sline)
                            if rez and rez.group(1) != q_filter:
                                skip_next = True
                                continue
                        if sline.startswith('#EXT-X-MEDIA') and 'URI="' in sline:
                            sline = re.sub(r'URI="([^"]+)"', lambda m: 'URI="/proxy.m3u8?u={}{}{}"'.format(urllib_parse.quote_plus(urllib_parse.urljoin(real_url, m.group(1))), ref_qs, ua_qs), sline)
                        lines.append(sline)
                    else:
                        if skip_next:
                            skip_next = False
                            continue
                        lines.append('/proxy.m3u8?u={}{}{}'.format(urllib_parse.quote_plus(urllib_parse.urljoin(real_url, sline)), ref_qs, ua_qs))
                else:
                    if sline.startswith('#'):
                        if 'URI="' in sline:
                            sline = re.sub(r'URI="([^"]+)"', lambda m: 'URI="/__p/{}/{}"'.format(seg_tok, urllib_parse.urljoin(real_url, m.group(1))), sline)
                        lines.append(sline)
                    else:
                        lines.append('/__p/{}/{}'.format(seg_tok, urllib_parse.urljoin(real_url, sline)))

            payload = ('\n'.join(lines) + '\n').encode('utf-8')
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.apple.mpegurl")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        # --- SEGMENTE ---
        ua = utils.USER_AGENT
        ref = ""
        target = clean
        if clean.startswith("__p/"):
            parts = clean.split("/", 2)
            if len(parts) == 3:
                try:
                    meta = json.loads(base64.urlsafe_b64decode(parts[1].encode('ascii')).decode('utf-8'))
                except (ValueError, TypeError):
                    meta = {}
                target = parts[2]
                ua = meta.get("u") or ua
                ref = meta.get("r") or ""
        hdrs = {"User-Agent": ua, "Range": self.headers.get("Range") or "bytes=0-"}
        if ref:
            rp = urllib_parse.urlparse(ref)
            hdrs["Referer"] = ref
            hdrs["Origin"] = "{}://{}".format(rp.scheme, rp.netloc)
        r = requests.get(target, stream=True, headers=hdrs, timeout=15)

        self.send_response(r.status_code)
        for k, v in r.headers.items():
            if k.lower() in ["content-type", "content-length", "accept-ranges", "content-range"]:
                self.send_header(k, v)
        self.end_headers()

        try:
            for chunk in r.iter_content(chunk_size=8192):
                if chunk:
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            return


def start_generic_proxy(port):
    global _proxy_servers, _proxy_threads

    if port in _proxy_servers:
        return

    server = HTTPServer(('127.0.0.1', port), HLSProxy)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()

    _proxy_servers[port] = server
    _proxy_threads[port] = thread


def stop_generic_proxy(port):
    global _proxy_servers, _proxy_threads, _proxy_monitors

    if port in _proxy_servers:
        try:
            _proxy_servers[port].shutdown()
            _proxy_servers[port].server_close()
        except Exception as e:
            utils.logger.error("Proxy stop error on port {}: {}".format(port, e))

        del _proxy_servers[port]
        del _proxy_threads[port]
    if port in _proxy_monitors:
        del _proxy_monitors[port]


class ProxyMonitor(xbmc.Monitor):
    def __init__(self, port):
        super().__init__()
        self.port = port

    def onPlayBackStopped(self):
        stop_generic_proxy(self.port)

    def onPlayBackEnded(self):
        stop_generic_proxy(self.port)


@site.register()
def Playvid(url, name, download=None):
    global PROXY_PORT

    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]{}[CR]".format(utils.i18n('load_vpage')))
    videohtml = utils.getHtml(url, site.url, ignoreCertificateErrors=True)
    iframes = re.findall(r'<iframe[^>]*\s(?:data-)?src=["\']([^"\']+)["\']', videohtml, re.IGNORECASE | re.DOTALL)
    if not iframes:
        utils.kodilog('xtapes no iframes found on: {}'.format(url))
        utils.notify(name, utils.i18n('not_found'))
        vp.progress.close()
        return

    master = None
    referer = None
    direct_sources = {}
    direct_origin = None
    pre_resolved = None
    master_data = None
    for iframe in iframes:
        iframe = urllib_parse.urljoin(url, iframe)
        p = urllib_parse.urlparse(iframe)
        origin = '{}://{}'.format(p.scheme, p.netloc)
        try:
            raw = utils._getHtml(iframe, url)
        except urllib_error.URLError as e:
            utils.kodilog('xtapes iframe fetch failed ({}): {}'.format(iframe, e))
            continue
        if not raw:
            continue

        m_md5 = re.search(r"['\"](/pass_md5/[^'\"]+)['\"]", raw)
        if m_md5:
            pass_md5 = m_md5.group(1)
            m_tok = re.search(r'token=([^&\'"]+)', raw)
            token = m_tok.group(1) if m_tok else pass_md5.rstrip('/').split('/')[-1]
            md5_url = urllib_parse.urljoin(iframe, pass_md5)
            try:
                md5_data = utils._getHtml(md5_url, iframe).strip()
            except (urllib_error.URLError, TimeoutError) as e:
                utils.kodilog('xtapes pass_md5 failed ({}): {}'.format(md5_url, e))
                continue
            if md5_data.startswith('http'):
                rand_str = ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(10))
                stream_url = '{}{}?token={}&expiry={}'.format(md5_data, rand_str, token, int(time.time() * 1000))
                hdr_suffix = 'User-Agent={}&Referer={}'.format(urllib_parse.quote(utils.USER_AGENT, safe=''), urllib_parse.quote(iframe, safe=''))
                vp.play_from_direct_link('{}|{}'.format(stream_url, hdr_suffix))
                vp.progress.close()
                return
            continue

        scripts = re.findall(r'>(eval.+?)</script>', raw, re.DOTALL | re.IGNORECASE)
        if not scripts:
            slug = p.path.strip('/').split('/')[-1]
            if not slug:
                continue
            tiers_url = '{}/api/download/tiers?s={}'.format(origin, urllib_parse.quote(slug, safe=''))
            try:
                tiers_raw = utils._getHtml(tiers_url, iframe, headers={'Accept': 'application/json', 'Origin': origin})
                tiers_json = json.loads(tiers_raw)
            except (urllib_error.URLError, ValueError) as e:
                utils.kodilog('xtapes tiers failed ({}): {}'.format(tiers_url, e))
                tiers_json = {}
            tiers = (tiers_json.get('data') or {}).get('tiers') or []
            candidate_sources = {}
            for tier in tiers:
                tfile = tier.get('file') or ''
                label = tier.get('label') or tfile
                if tfile:
                    candidate_sources[label] = '{}/api/download/get?s={}&t={}'.format(origin, urllib_parse.quote(slug, safe=''), urllib_parse.quote(tfile, safe=''))
            if candidate_sources:
                test_label = max(candidate_sources.keys(), key=lambda x: int(re.sub(r'\D', '', x) or 0))
                test_url = candidate_sources[test_label]
                test_resolved = urllib_parse.urljoin(test_url, utils.getVideoLink(test_url, iframe, headers={'Accept': '*/*', 'Origin': origin}))
                if not re.search(r'/download/[^/?#]+$', test_resolved):
                    direct_sources = candidate_sources
                    pre_resolved = (test_url, test_resolved)
                    referer = iframe
                    direct_origin = origin
                    break
                test_ab = urllib_parse.urljoin(test_url + '&ab=1', utils.getVideoLink(test_url + '&ab=1', iframe, headers={'Accept': '*/*', 'Origin': origin}))
                if not re.search(r'/download/[^/?#]+$', test_ab):
                    direct_sources = {k: v + '&ab=1' for k, v in candidate_sources.items()}
                    pre_resolved = (test_url + '&ab=1', test_ab)
                    referer = iframe
                    direct_origin = origin
                    break
            cands = _resolve_tracking_streams(iframe, raw, p.netloc, origin, slug)
            for cand in cands:
                try:
                    cand_data = utils._getHtml(cand, iframe, headers={'User-Agent': utils.USER_AGENT, 'Accept': '*/*', 'Origin': origin})
                except (urllib_error.URLError, TimeoutError) as e:
                    utils.kodilog('xtapes cand fetch failed ({}): {}'.format(cand, e))
                    continue
                if '#EXTM3U' in cand_data:
                    master = cand
                    master_data = cand_data
                    referer = iframe
                    break
            if master:
                break
            continue
        for script in scripts:
            if 'function(p,a,c,k,e,' not in script:
                continue
            unpacked = unpack(script)
            m = re.search(r'var\s+links\s*=\s*(\{.*?\});', unpacked, re.DOTALL)
            if not m:
                continue
            try:
                parsed = json.loads(m.group(1))
            except ValueError as e:
                utils.kodilog('xtapes links JSON parse failed ({}): {}'.format(iframe, e))
                continue
            master = parsed.get('hls2') or next((v for k, v in parsed.items() if k.startswith('hls') and v), None)
            if master:
                referer = iframe
                break
        if master:
            break

    if direct_sources:
        dl_url = utils.selector(utils.i18n('pick_qual'), direct_sources, setting_valid='qualityask', sort_by=lambda x: int(re.sub(r'\D', '', x) or 0), reverse=True)
        if not dl_url:
            vp.progress.close()
            return
        if pre_resolved and dl_url == pre_resolved[0]:
            resolved = pre_resolved[1]
        else:
            resolved = urllib_parse.urljoin(dl_url, utils.getVideoLink(dl_url, referer, headers={'Accept': '*/*', 'Origin': direct_origin}))
        if re.search(r'/download/[^/?#]+$', resolved):
            utils.notify('Oh oh', utils.i18n('not_found'))
            vp.progress.close()
            return
        hdr_suffix = 'User-Agent={}&Referer={}'.format(urllib_parse.quote(utils.USER_AGENT, safe=''), urllib_parse.quote(referer, safe=''))
        if resolved == dl_url:
            hdr_suffix += '&Origin={}'.format(urllib_parse.quote(direct_origin, safe=''))
        vp.play_from_direct_link('{}|{}'.format(resolved, hdr_suffix))
        vp.progress.close()
        return

    if not master:
        utils.notify('Oh oh', utils.i18n('not_found'))
        vp.progress.close()
        return

    if master_data is None:
        try:
            master_data = utils._getHtml(master)
        except (urllib_error.URLError, TimeoutError) as e:
            utils.kodilog('xtapes master fetch failed ({}): {}, trying direct playback'.format(master, e))
            vp.play_from_direct_link('{}|User-Agent={}'.format(master, urllib_parse.quote(utils.USER_AGENT, safe='')))
            vp.progress.close()
            return

    master_data = master_data.replace('\r', '\n')
    master_data = re.sub(r'\s*#', '\n#', master_data)
    master_data = re.sub(r'\s*(index[^ \n]+\.m3u8)', r'\n\1', master_data)
    master_data = re.sub(r'\n+', '\n', master_data).strip()

    sources = {}
    has_media = '#EXT-X-MEDIA' in master_data
    for block in re.findall(r'(#EXT-X-STREAM-INF[^\n]+)\n([^\n#]+)', master_data):
        inf_line, url_line = block
        rez = re.search(r'RESOLUTION=\d+x(\d+)', inf_line)
        if rez:
            height = rez.group(1)
            variant_url = urllib_parse.urljoin(master, url_line.strip())
            sources[height] = (height, variant_url) if has_media else variant_url

    if not sources and '#EXTINF' in master_data:
        sources['Default'] = master

    if not sources:
        utils.kodilog('xtapes no quality options ({})'.format(master))
        utils.notify("Playvid", "No quality options")
        vp.progress.close()
        return

    picked = utils.selector(utils.i18n('pick_qual'), sources, setting_valid='qualityask', sort_by=lambda x: int(re.sub(r'\D', '', x) or 0), reverse=True)

    if not picked:
        utils.notify("Playvid", "Nothing selected")
        vp.progress.close()
        return

    PROXY_PORT = 8787
    ref_qs = '&ref={}'.format(urllib_parse.quote_plus(referer)) if referer else ''
    ua_qs = '&ua={}'.format(urllib_parse.quote_plus(utils.USER_AGENT))
    if isinstance(picked, tuple):
        q_height, _ = picked
        proxy_url = "http://127.0.0.1:{}/proxy.m3u8?u={}&q={}{}{}".format(PROXY_PORT, urllib_parse.quote_plus(master), q_height, ref_qs, ua_qs)
    else:
        proxy_url = "http://127.0.0.1:{}/proxy.m3u8?u={}{}{}".format(PROXY_PORT, urllib_parse.quote_plus(picked), ref_qs, ua_qs)

    start_generic_proxy(PROXY_PORT)
    _proxy_monitors[PROXY_PORT] = ProxyMonitor(PROXY_PORT)

    vp.play_from_direct_link(proxy_url)
    vp.progress.close()