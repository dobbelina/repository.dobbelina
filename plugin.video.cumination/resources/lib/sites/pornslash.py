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
import binascii
import re
import threading
import time
import xbmc
import xbmcgui
from resources.lib import utils
from resources.lib.adultsite import AdultSite
from six.moves import urllib_error, urllib_parse
from six.moves.BaseHTTPServer import BaseHTTPRequestHandler, HTTPServer
from six.moves.socketserver import ThreadingMixIn

site = AdultSite('pornslash', '[COLOR hotpink]PornSlash[/COLOR]', 'https://www.pornslash.com/', 'pornslash.png', 'pornslash')

_proxy_server = None
_proxy_thread = None
_proxy_monitor = None


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink](Porn)Stars[/COLOR]', site.url + 'pornstars', 'Stars', site.img_star)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/', 'Search', site.img_search)
    List(site.url + 'videos/new?p=1')


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    match = re.compile(r'class="video-item".+?href="([^"]+)".+?src="([^"]+)".+?quality">([^>]+)<.+?duration">([^>]+)<.+?data-title="([^"]+)".+?data-encid="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(listhtml)
    for videopage, img, resolution, duration, name, encid in match:
        name = utils.cleantext(name) + ' [COLOR yellow]{}[/COLOR]'.format(resolution)
        videopage = site.url.rstrip("/") + videopage
        site.add_download_link(name, videopage, 'Playvid', img, name, duration=duration)

    np = re.search(r"<a\s+href='([^']+)'>[^<]*<span[^>]*nav-btn[^>]*>Next</span>", listhtml)
    if np:
        np_url = site.url.rstrip("/") + np.group(1)
        np_num = re.search(r'\?p=(\d+)', np_url)
        if np_num:
            nextpage = np_num.group(1)
            cm_page = utils.addon_sys + "?mode=pornslash.GotoPage&url=" + urllib_parse.quote_plus(np_url) + "&np=" + str(nextpage)
            cm = [('[COLOR violet]Goto Page #[/COLOR]', 'RunPlugin(' + cm_page + ')')]
            site.add_dir('[COLOR hotpink]Next Page...({0})[/COLOR]'.format(nextpage), np_url, 'List', site.img_next, contextm=cm)
    utils.eod()


@site.register()
def Categories(url):
    cathtml = utils.getHtml(url)
    match = re.compile(r'class="cat-item"\shref="([^"]+)".*?src="([^"]+)".*?"cat-name">([^>]+)<', re.DOTALL | re.IGNORECASE).findall(cathtml)
    if match:
        for videourl, img, cat in match:
            site.add_dir(cat, site.url.rstrip("/") + videourl + "?p=1", 'List', img)
        utils.eod()


@site.register()
def Stars(url):
    starshtml = utils.getHtml(url)
    site.add_download_link('Filters', url, 'filters', site.img_filters, '', noDownload=True)

    match = re.compile(r'<a[^>]+class="poster-wrapper"[^>]+href="([^"]+)".*?<img[^>]+src="([^"]+)"[^>]+alt="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(starshtml)
    if match:
        for videourl, img, name in match:
            site.add_dir(name, site.url.rstrip("/") + videourl, 'List', img)
        np = re.search(r"<a\s+href='([^']+)'>[^<]*<span[^>]*nav-btn[^>]*>Next</span>", starshtml)
        if np:
            np_url = site.url.rstrip("/") + np.group(1)
            np_num = re.search(r'[\?\&]p=(\d+)', np_url)
            if np_num:
                site.add_dir('Next Page... ({0})'.format(np_num.group(1)), np_url, 'Stars', site.img_next)
        utils.eod()


@site.register()
def GotoPage(url, np, lp=None):
    dialog = xbmcgui.Dialog()
    pg = dialog.numeric(0, 'Enter Page number')
    if pg:
        if lp and int(lp) > 0 and int(pg) > int(lp):
            utils.notify(msg='Out of range!')
            return
        url = url.replace('p={}'.format(np), 'p={}'.format(pg))
        contexturl = utils.addon_sys + "?mode=pornslash.List&url=" + urllib_parse.quote_plus(url)
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url += keyword.replace(' ', '+')
        List(url)


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class HLSProxy(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        parsed = urllib_parse.urlparse(self.path)
        if parsed.path == '/playlist.m3u8':
            self.send_response(200)
            self.send_header('Content-Type', 'application/vnd.apple.mpegurl')
            self.send_header('Content-Length', str(len(self.server.playlist)))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Connection', 'close')
            self.end_headers()
            try:
                self.wfile.write(self.server.playlist)
            except OSError:
                pass
            return

        if parsed.path == '/seg.ts':
            target = urllib_parse.parse_qs(parsed.query).get('u', [''])[0]
            if not target:
                self.send_error(400)
                return
            self._serve_segment(target)
            return

        self.send_error(404)

    def _serve_segment(self, target):
        tp = urllib_parse.urlparse(target)
        orig_host = '{}://{}'.format(tp.scheme, tp.netloc)
        suffix = tp.path + (('?' + tp.query) if tp.query else '')
        with self.server.lock:
            offset = self.server.retry_offsets.get(suffix, 0)
            bad = set(self.server.bad_hosts)
            times = dict(self.server.host_times)
        others = sorted([h for h in self.server.hosts if h != orig_host], key=lambda h: times.get(h, 999))
        ordered = [orig_host] + others
        pool = [h for h in ordered if h not in bad]
        if not pool:
            pool = ordered
            with self.server.lock:
                self.server.bad_hosts.clear()
        start = offset % len(pool)
        rotated = pool[start:] + pool[:start]

        req_hdrs = {'User-Agent': utils.USER_AGENT, 'Accept': '*/*', 'Referer': site.url}
        rng = self.headers.get('Range')
        if rng:
            req_hdrs['Range'] = rng

        deadline = time.monotonic() + 4.0
        tried = 0
        for idx, host in enumerate(rotated):
            if idx:
                if deadline - time.monotonic() <= 0.8:
                    break
                time.sleep(0.25)
            tried += 1
            candidate_url = host + suffix
            t0 = time.monotonic()
            timeout = max(1.5, min(3.0, deadline - t0))
            try:
                resp = utils.urlopen(utils.Request(candidate_url, headers=req_hdrs), timeout=timeout)
            except urllib_error.HTTPError as e:
                e.close()
                if e.code >= 500:
                    with self.server.lock:
                        self.server.bad_hosts.add(host)
                continue
            except (urllib_error.URLError, OSError):
                with self.server.lock:
                    self.server.bad_hosts.add(host)
                continue

            elapsed = time.monotonic() - t0
            with self.server.lock:
                self.server.host_times[host] = elapsed
            try:
                self.send_response(resp.getcode())
                for hdr in ('Content-Type', 'Content-Length', 'Content-Range', 'Accept-Ranges'):
                    val = resp.headers.get(hdr)
                    if val:
                        self.send_header(hdr, val)
                self.send_header('Connection', 'close')
                self.end_headers()
                while True:
                    chunk = resp.read(16384)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            except OSError:
                pass
            finally:
                resp.close()
            return

        with self.server.lock:
            self.server.retry_offsets[suffix] = offset + tried
        self.send_response(502)
        self.send_header('Content-Length', '0')
        self.send_header('Connection', 'close')
        self.end_headers()


class ProxyMonitor(xbmc.Monitor):
    def onPlayBackStopped(self):
        stop_proxy()

    def onPlayBackEnded(self):
        stop_proxy()


def _build_vod_playlist(m3u, base_url, port):
    hosts = []
    out = []
    has_endlist = '#EXT-X-ENDLIST' in m3u
    has_type = '#EXT-X-PLAYLIST-TYPE:' in m3u
    for line in m3u.splitlines():
        s = line.strip()
        if not s:
            continue
        out.append(s)
        if s == '#EXTM3U' and has_endlist and not has_type:
            out.append('#EXT-X-PLAYLIST-TYPE:VOD')
        elif not s.startswith('#'):
            full = urllib_parse.urljoin(base_url, s)
            p = urllib_parse.urlparse(full)
            host = '{}://{}'.format(p.scheme, p.netloc)
            if p.scheme and p.netloc and host not in hosts:
                hosts.append(host)
            out[-1] = 'http://127.0.0.1:{}/seg.ts?u={}'.format(port, urllib_parse.quote_plus(full))
    return '\n'.join(out) + '\n', hosts


def start_proxy(m3u, base_url):
    global _proxy_server, _proxy_thread, _proxy_monitor
    stop_proxy()
    server = ThreadedHTTPServer(('127.0.0.1', 0), HLSProxy)
    port = server.server_address[1]
    playlist_text, hosts = _build_vod_playlist(m3u, base_url, port)
    server.playlist = playlist_text.encode('utf-8')
    server.hosts = hosts
    server.bad_hosts = set()
    server.host_times = {}
    server.retry_offsets = {}
    server.lock = threading.Lock()
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    _proxy_server = server
    _proxy_thread = thread
    _proxy_monitor = ProxyMonitor()
    return 'http://127.0.0.1:{}/playlist.m3u8'.format(port)


def stop_proxy():
    global _proxy_server, _proxy_thread, _proxy_monitor
    srv = _proxy_server
    _proxy_server = None
    _proxy_thread = None
    _proxy_monitor = None
    if srv:
        srv.shutdown()
        srv.server_close()


def _get_master_url(html):
    match = re.search(r'fetch\("(https?://[^"]+)"', html)
    if match:
        return match.group(1)

    obf = re.search(r'atob\(\[\.\.\.(\w+)\]\.reverse\(\)\.join\(""\)\)\s*\+\s*"([^"]+)"', html)
    if not obf:
        return None

    b64 = re.search(r'\b{0}\s*=\s*"([^"]+)"'.format(re.escape(obf.group(1))), html)
    if not b64:
        return None

    try:
        host = base64.b64decode(b64.group(1)[::-1]).decode('utf-8')
    except (binascii.Error, ValueError):
        return None

    return host + obf.group(2)


@site.register()
def Playvid(url, name):
    vp = utils.VideoPlayer(name, IA_check='IA')
    vp.progress.update(25, "[CR]{}[CR]".format(utils.i18n('load_vpage')))
    embed = utils._getHtml(url, site.url)
    if not embed:
        utils.notify(name, 'No page found!')
        vp.progress.close()
        return

    master = _get_master_url(embed)
    if not master:
        utils.notify(name, 'No stream found!')
        vp.progress.close()
        return

    m3u = utils._getHtml(master, site.url)
    if not m3u:
        vp.progress.close()
        return

    variants = re.findall(r'#EXT-X-STREAM-INF:.*?RESOLUTION=(\d+x\d+).*?\n([^\r\n]+)', m3u)
    if not variants:
        utils.notify(name, 'No HLS sources')
        vp.progress.close()
        return

    sources = {res: urllib_parse.urljoin(master, stream_url.strip()) for res, stream_url in variants}
    videourl = utils.selector(utils.i18n('pick_qual'), sources, setting_valid='qualityask', sort_by=lambda x: int(x.split('x')[1]), reverse=True)
    if not videourl:
        vp.progress.close()
        return

    variant = utils._getHtml(videourl, site.url)
    if not variant:
        vp.progress.close()
        return

    vp.progress.update(75, "[CR]{}[CR]".format(utils.i18n('play_dlink')))
    proxy_url = start_proxy(variant, videourl)
    vp.play_from_direct_link(proxy_url)


@site.register()
def filters(url):
    cathtml = utils.getHtml(url)
    filter_dict = [
        {'display': 'Tits Size', 'name': 'tits_size'},
        {'display': 'Tits Type', 'name': 'tits_type'},
        {'display': 'Ass Size', 'name': 'ass'},
        {'display': 'Age Group', 'name': 'age'},
        {'display': 'Ethnicity', 'name': 'ethnicity'},
        {'display': 'Country', 'name': 'country'}
    ]
    names = [s["display"] for s in filter_dict]
    selected_filter = xbmcgui.Dialog().select('Select filter', names)
    if selected_filter == -1:
        return
    utils.notify('Selected Filter', str(selected_filter))
    filter_name = filter_dict[selected_filter]['name']
    item_dict = extract_select_items(cathtml, filter_name)
    items = list(item_dict.keys())
    keys = list(item_dict.values())
    idx = xbmcgui.Dialog().select('Select {}'.format(filter_dict[selected_filter]['display']), items)
    if idx == -1:
        return
    key = keys[idx]

    new_url = site.url.rstrip('/') + str(key)
    contexturl = utils.addon_sys + "?mode=pornslash.Stars&url=" + urllib_parse.quote_plus(new_url)
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')


def extract_select_items(html, name):
    block = re.search(rf'<div class="select-menu" data-name={name}>(.*?</a>)</div>', html, re.DOTALL | re.IGNORECASE)
    if not block:
        return {}
    items = re.compile(r"<a class='select-item[^']*' href='([^']+)'[^>]*>([^<]+)</a>", re.IGNORECASE).findall(block.group(1))
    return {title.strip(): url.strip() for url, title in items}
