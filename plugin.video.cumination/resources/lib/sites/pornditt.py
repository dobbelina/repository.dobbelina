"""
	Cumination site scraper
	Copyright (C) 2026 Team Cumination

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

import re
from six.moves import urllib_parse

import xbmc
import xbmcgui

from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('pornditt', '[COLOR hotpink]Pornditt[/COLOR]', 'https://v.pornditt.com/', 'https://v.pornditt.com/images/logo.png', 'pornditt')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/{0}/', 'Search', site.img_search)
    List(site.url + 'latest-updates/')
    utils.eod()


@site.register()
def List(url):
    listhtml = utils.getHtml(url, site.url)

    if 'There is no data in this list.' in listhtml.split('class="thumbs albums-thumbs')[0]:
        utils.notify(msg='No videos found!')
        return
    delimiter = r'<div class="item '
    re_videopage = 'href="([^"]+)"'
    re_name = 'title="([^"]+)"'
    re_img = r'data-original="([^"]+)"'
    re_duration = r'class="duration">([\d:]+)<'
    re_quality = r'class="is-hd">([^<]+)<'

    cm = []
    cm_lookupinfo = (utils.addon_sys + "?mode=pornditt.Lookupinfo&url=")
    cm.append(('[COLOR deeppink]Lookup info[/COLOR]', 'RunPlugin({})'.format(cm_lookupinfo)))
    cm_related = (utils.addon_sys + "?mode=pornditt.Related&url=")
    cm.append(('[COLOR deeppink]Related videos[/COLOR]', 'RunPlugin({})'.format(cm_related)))
    utils.videos_list(site, 'pornditt.Playvid', listhtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, re_quality=re_quality, contextm=cm)

    re_npurl = 'class="next"><a href="([^"]+)"'
    re_npnr = r'from:(\d+)">Next<'
    re_lpnr = r'from:(\d+)">Last<'
    utils.next_page(site, 'pornditt.List', listhtml, re_npurl, re_npnr, re_lpnr=re_lpnr, contextm='pornditt.GotoPage')
    utils.eod()


@site.register()
def GotoPage(url, np, lp=None):
    dialog = xbmcgui.Dialog()
    pg = dialog.numeric(0, 'Enter Page number')
    if pg:
        if int(lp) > 0 and int(pg) > int(lp):
            utils.notify(msg='Out of range!')
            return
        url = re.sub(r'/0*{}/'.format(np), r'/{}/'.format(pg), url, re.IGNORECASE)
        contexturl = (utils.addon_sys + "?mode=" + "pornditt.List&url=" + urllib_parse.quote_plus(url))
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')


def _add_rnd(html):
    # Pornditt's kt_player requires &rnd=<flashvars.rnd * 1000> on every get_file url
    match = re.search(r"rnd:\s*'(\d+)'", html, re.DOTALL | re.IGNORECASE)
    if not match:
        utils.kodilog('pornditt: NO rnd found in video page')
        return html
    rnd = int(match.group(1))
    if rnd < 1000000000000:
        rnd *= 1000

    def _repl(m):
        url = m.group(1)
        sep = '&' if '?' in url else '?'
        return "{0}{1}rnd={2}'".format(url, sep, rnd)

    new_html = re.sub(r"(video(?:_alt)?_url\d?:\s*'[^']+)'", _repl, html)
    utils.kodilog('pornditt: rnd={0} appended={1}'.format(rnd, new_html != html))
    return new_html


def _stream_url(vpage):
    match = re.compile(r"video(?:_|_alt_)url\d?:\s*'([^']+)[^;]+?video(?:_|_alt_)url\d?_text:\s*'([^']+)'", re.DOTALL | re.IGNORECASE).findall(vpage)
    if not match:
        return None
    sources = {qual: videourl for videourl, qual in match}
    if len(sources) == 1:
        return list(sources.values())[0]
    try:
        return utils.prefquality(sources, sort_by=lambda x: 2160 if x == '4k' else int(x.split('p')[0]), reverse=True)
    except ValueError:
        return list(sources.values())[0]


def _cookie_header(url):
    # the get_file links are only valid with the session cookies the video page just set
    host = urllib_parse.urlparse(url).hostname or ''
    items = []
    for cookie in utils.cj:
        domain = (cookie.domain or '').lstrip('.')
        if domain and (host == domain or host.endswith('.' + domain)):
            items.append('{0}={1}'.format(cookie.name, cookie.value))
    utils.kodilog('pornditt: forwarding cookies {0}'.format(', '.join(i.split('=')[0] for i in items)))
    return '; '.join(items)


def _stream_ok(videourl, referer):
    # the site occasionally hands out a v-acctoken its own get_file endpoint rejects,
    # refetching the video page produces a working one
    req = utils.Request(videourl, headers={'User-Agent': utils.USER_AGENT, 'Referer': referer, 'Range': 'bytes=0-1023'})
    try:
        response = utils.urlopen(req, timeout=20)
    except utils.urllib_error.HTTPError:
        return False
    except utils.urllib_error.URLError:
        return False
    code = response.getcode()
    response.close()
    return code in (200, 206)


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    stream = None
    for attempt in range(1, 4):
        # _getHtml instead of getHtml: the cached page carries an old v-acctoken/rnd that
        # no longer matches the cookies, which makes the stream links return 403
        vpage = utils._getHtml(url, site.url)
        if "kt_player('kt_player'" not in vpage:
            utils.notify(msg='No playable video found')
            return
        vp.progress.update(60, "[CR]{0}[CR]".format("kt_player detected"))
        videourl = _stream_url(_add_rnd(vpage))
        if not videourl:
            utils.notify(msg='No video source found')
            return
        headers = '|User-Agent={0}&Referer={1}'.format(urllib_parse.quote(utils.USER_AGENT), url)
        cookie = _cookie_header(videourl)
        if cookie:
            headers += '&Cookie=' + cookie
        if _stream_ok(videourl, url):
            stream = videourl + headers
            break
        utils.kodilog('pornditt: stream link rejected by site, retrying with a new token (attempt {0})'.format(attempt))
        xbmc.sleep(500)
    if not stream:
        vp.progress.close()
        utils.notify(msg='Video link rejected by site')
        return
    vp.play_from_direct_link(stream)


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        List(url.format(keyword.replace(' ', '-')))


@site.register()
def Related(url):
    contexturl = (utils.addon_sys + "?mode=" + str('pornditt.List') + "&url=" + urllib_parse.quote_plus(url))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Lookupinfo(url):
    lookup_list = [
        ("Actor", r'class="btn gold" href="{}(models/[^"]+)">.+?</svg></i>([^<]+)<'.format(site.url), ''),
        ("Tag", r'<a href="{}(tags/[^"]+)">([^<]+)</a>'.format(site.url), '')]
    lookupinfo = utils.LookupInfo(site.url, url, 'pornditt.List', lookup_list)
    lookupinfo.getinfo()
