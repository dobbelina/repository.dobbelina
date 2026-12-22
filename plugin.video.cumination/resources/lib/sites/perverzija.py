'''
    Cumination
    Copyright (C) 2021 Team Cumination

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

import re
from six.moves import urllib_parse
from resources.lib import utils
from resources.lib.adultsite import AdultSite
import json
import xbmc
import xbmcgui

site = AdultSite('perverzija', '[COLOR hotpink]Perverzija[/COLOR]', 'https://tube.perverzija.com/', 'https://tube.perverzija.com/wp-content/uploads/2018/12/favico2.ico', 'perverzija')
site1 = AdultSite('pervtube', '[COLOR hotpink]PervTube[/COLOR]', 'https://pervtube.net/', 'https://pervtube.net/wp-content/uploads/2018/12/cropped-perverzija-usne-192x192.jpg', 'pervtube')
site2 = AdultSite('milftube', '[COLOR hotpink]MilfTube[/COLOR]', 'https://milftube.video/', 'milftube.png', 'milftube')
site3 = AdultSite('feettube', '[COLOR hotpink]FeetTube[/COLOR]', 'https://feettube.net/', 'feettube.png', 'feettube')
site4 = AdultSite('cucktube', '[COLOR hotpink]CuckTube[/COLOR]', 'https://cucktube.net/', 'cucktube.png', 'cucktube')
site5 = AdultSite('femboytube', '[COLOR hotpink]FemboyTube[/COLOR]', 'https://femboytube.net/', 'femboytube.png', 'femboytube')
site6 = AdultSite('fantasytube', '[COLOR hotpink]FantasyTube[/COLOR]', 'https://fantasytube.net/', 'fantasytube.png', 'fantasytube')


_SITE_USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:146.0) Gecko/20100101 Firefox/146.0'


def getBaselink(url):
    if 'perverzija' in url:
        siteurl = site.url
    elif 'pervtube' in url:
        siteurl = site1.url
    elif 'milftube' in url:
        siteurl = site2.url
    elif 'feettube' in url:
        siteurl = site3.url
    elif 'cucktube' in url:
        siteurl = site4.url
    elif 'femboytube' in url:
        siteurl = site5.url
    elif 'fantasytube' in url:
        siteurl = site6.url
    else:
        return ''
    return siteurl


@site.register(default_mode=True)
@site1.register(default_mode=True)
@site2.register(default_mode=True)
@site3.register(default_mode=True)
@site4.register(default_mode=True)
@site5.register(default_mode=True)
@site6.register(default_mode=True)
def Main(url):
    siteurl = getBaselink(url)
    site.add_dir('[COLOR hotpink]Tags[/COLOR]', siteurl + 'tags/', 'Tag', site.img_tags)
    site.add_dir('[COLOR hotpink]Studios[/COLOR]', siteurl + 'studios/', 'Studios', site.img_cat)
    site.add_dir('[COLOR hotpink]Stars[/COLOR]', siteurl + 'stars/', 'Stars', site.img_star)
    if 'feettube' in url or 'femboytube' in url:
        site.add_dir('[COLOR hotpink]Full Movies[/COLOR]', siteurl + 'studio/full-porn-movies/', 'List', site.img_tags)
    else:
        site.add_dir('[COLOR hotpink]Full Movies[/COLOR]', siteurl + 'full-movie/', 'List', site.img_movies)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', siteurl + '?s=', 'Search', site.img_search)
    List(siteurl + 'page/1/')


@site.register()
def List(url):
    siteurl = getBaselink(url)
    listhtml = utils.getHtml(url, headers={'User-Agent': _SITE_USER_AGENT})
    if 'class="no-results">No results found<' in listhtml:
        utils.notify('Perverzija', 'No results found')
        utils.eod()
        return

    match = re.compile(r'<div id="post-(\d+)"', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if not match:
        match = re.compile(r'data-pid="(\d+)"', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if not match:
        utils.notify('Perverzija', 'No videos found')
        utils.eod()
        return

    ids = ','.join(match)
    jsonurl = urllib_parse.urljoin(siteurl, 'wp-admin/admin-ajax.php?action=wpfp_meta&full=1&ids={}'.format(ids))
    jsondata = utils.getHtml(jsonurl, headers={'User-Agent': _SITE_USER_AGENT})
    jdata = json.loads(jsondata)

    for video in jdata:
        videourl = urllib_parse.urljoin(siteurl, video.get('url', ''))
        name = utils.cleantext(video.get('title', ''))
        img = video.get('thumb', '')
        duration = video.get('d', '')

        cm = []
        cm_lookup = (utils.addon_sys + "?mode=perverzija.Lookupinfo&url=" + urllib_parse.quote_plus(videourl))
        cm.append(('[COLOR deeppink]Lookup info[/COLOR]', 'RunPlugin(' + cm_lookup + ')'))
        cm_related = (utils.addon_sys + "?mode=perverzija.Related&url=" + urllib_parse.quote_plus(videourl))
        cm.append(('[COLOR deeppink]Related videos[/COLOR]', 'RunPlugin(' + cm_related + ')'))

        site.add_download_link(name, videourl, 'Play', img, name, contextm=cm, duration=duration)

    re_npurl = r'''class='current'.+?title="Page\s+[^"]+"\s+href="([^"]+)"'''
    re_npnr = r'''class='current'.+?title="Page\s+([^"]+)"'''
    re_lpnr = r"class='pages'>Page\s+[^<]+\s+of\s+([^<]+)<"
    utils.next_page(site, 'perverzija.List', listhtml, re_npurl, re_npnr, re_lpnr=re_lpnr, contextm='perverzija.GotoPage')
    utils.eod()


@site.register()
def GotoPage(list_mode, url, np, lp):
    dialog = xbmcgui.Dialog()
    pg = dialog.numeric(0, 'Enter Page number')
    if pg:
        url = url.replace('/page/{}/'.format(np), '/page/{}/'.format(pg))
        if int(lp) > 0 and int(pg) > int(lp):
            utils.notify(msg='Out of range!')
            return
        contexturl = (utils.addon_sys + "?mode=" + str(list_mode) + "&url=" + urllib_parse.quote_plus(url))
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Tag(url):
    siteurl = getBaselink(url)
    cathtml = utils.getHtml(url, headers={'User-Agent': _SITE_USER_AGENT})
    match = re.compile(r'(tag/[^"]+)">\s+([^\)]+\))', re.IGNORECASE | re.DOTALL).findall(cathtml)
    for caturl, name in match:
        name = utils.cleantext(name)
        site.add_dir(name, siteurl + caturl, 'List', '')
    utils.eod()


@site.register()
def Studios(url):
    siteurl = getBaselink(url)
    cathtml = utils.getHtml(url, headers={'User-Agent': _SITE_USER_AGENT})
    match = re.compile(r'(studio/[^"]+)">\s+([^\)]+\))', re.IGNORECASE | re.DOTALL).findall(cathtml)
    for caturl, name in match:
        name = utils.cleantext(name)
        site.add_dir(name, siteurl + caturl, 'List', '')
    utils.eod()


@site.register()
def Stars(url):
    siteurl = getBaselink(url)
    cathtml = utils.getHtml(url, headers={'User-Agent': _SITE_USER_AGENT})
    match = re.compile(r'(stars/[^"]+)">\s+([^\)]+\))', re.IGNORECASE | re.DOTALL).findall(cathtml)
    for caturl, name in match:
        name = utils.cleantext(name)
        site.add_dir(name, siteurl + caturl, 'List', '')
    utils.eod()


@site.register()
def Lookupinfo(url):
    class PerverzijaLookup(utils.LookupInfo):
        def getinfo(self):
            return utils.LookupInfo.getinfo(self, headers={'User-Agent': _SITE_USER_AGENT})

        def url_constructor(self, url):
            if 'studio/' in url:
                return url
            if any(x in url for x in ['stars/', 'tag/']):
                return site.url + url

    lookup_list = [
        ("Studio", 'href="([^"]+)" rel="category tag">([^<]+)', ''),
        ("Tag", '(tag/[^"]+)" rel="tag">([^<]+)', ''),
        ("Actor", '(stars/[^"]+)" rel="tag">([^<]+)', ''),
    ]

    lookupinfo = PerverzijaLookup(site.url, url, 'perverzija.List', lookup_list)
    lookupinfo.getinfo()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url = "{0}{1}".format(url, keyword.replace(' ', '%20'))
        List(url)


@site.register()
def Related(url):
    contexturl = (utils.addon_sys + "?mode=" + str('perverzija.List') + "&url=" + urllib_parse.quote_plus(url))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Play(url, name, download=None):
    vp = utils.VideoPlayer(name, download=download, IA_check='skip')

    videohtml = utils.getHtml(url, headers={'User-Agent': _SITE_USER_AGENT})
    match = re.search(r'''["']player-embed["'][^>]*>\s*<iframe\b[^>]*?\ssrc\s*=\s*["']([^"']+)''', videohtml, re.IGNORECASE | re.DOTALL)
    if not match:
        utils.notify('Perverzija', 'No video player found')
        return
    iframeurl = urllib_parse.urljoin(url, match.group(1).replace('&amp;', '&'))
    host = (urllib_parse.urlsplit(iframeurl).hostname or '').lower()
    if 'xtremestream' in host:
        vp.progress.update(25, "[CR]Loading video page[CR]")
        iframehtml = _fresh_player_text(iframeurl, url)
        vp.progress.update(50, "[CR]Looking for qualities[CR]")
        videourl = _xtremestream_hls(iframeurl, iframehtml)
        if not videourl or vp.progress.iscanceled():
            return
        vp.progress.update(75, "[CR]Loading selected quality[CR]")
        # These are standard AES-128 HLS playlists supplied by the site's
        # Chromecast API. InputStream Adaptive handles PHP segment/key URLs,
        # decryption, audio and the complete VOD seek timeline directly.
        # A native enabled-state check preserves clear prerequisite errors;
        # Cumination performs the full InputStream Helper setup once below.
        vp.IA_check = 'IA'
        vp.play_from_direct_link(_hls_play_url(videourl, iframeurl))
    elif vp.resolveurl.HostedMediaFile(iframeurl).valid_url():
        vp.play_from_link_to_resolve(iframeurl)
    else:
        utils.notify('Perverzija', 'This video host is not supported')


class _PlaybackError(Exception):
    pass


def _fresh_player_text(url, referer, api=False):
    headers = {'User-Agent': utils.USER_AGENT, 'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache'}
    if api:
        headers['X-XS-P'] = '1'
    # getHtml caches responses; player and cast tokens must be fetched afresh.
    result = utils._getHtml(url, referer, headers=headers)
    return result.decode('utf-8') if isinstance(result, bytes) else result


def _xtremestream_hls(iframeurl, iframehtml):
    boot = re.search(r'''\bXSFTK\s*\.\s*boot\s*\(\s*['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]''', iframehtml)
    if boot:
        video_id, video_token = boot.groups()
        api_url = urllib_parse.urljoin(iframeurl, '/player/proto_api.php')
        # XtremeStream only issues a cast playlist after its normal player
        # key and manifest requests establish the playback proof.
        query = {'data': video_id, 'vt': video_token, 'op': 'key'}
        player_key = _fresh_player_text(api_url + '?' + urllib_parse.urlencode(query), iframeurl, api=True)
        if len(player_key) != 16:
            utils.kodilog('Perverzija: _xtremestream_hls() player_key={}'.format(player_key))
        query.update(op='manifest')
        if not _fresh_player_text(api_url + '?' + urllib_parse.urlencode(query), iframeurl):
            utils.kodilog('Perverzija: _xtremestream_hls() manifest request failed')
        query = {'data': video_id, 'vt': video_token, 'op': 'castsign'}
        cast_token = _fresh_player_text(api_url + '?' + urllib_parse.urlencode(query), iframeurl, api=True).strip()
        if not re.fullmatch(r'[B-Zb-z5-9_+./=-]{16,512}(?:~(?:\d{1,3}\.){2,3}\d{1,3})?', cast_token):
            utils.kodilog('Perverzija: _xtremestream_hls() cast_token={}'.format(cast_token))

        query.update(op='castmaster', ct=cast_token)
        playlist_url = api_url + '?' + urllib_parse.urlencode(query)
    else:
        # Keep older XtremeStream player pages working without indexing an
        # unchecked regex result (the cause of the original IndexError).
        video_id = re.search(r'''\bvar\s+video_id\s*=\s*[`'"]([^`'"]+)''', iframehtml, re.IGNORECASE)
        loader = re.search(r'''\bvar\s+m3u8_loader_url\s*=\s*[`'"]([^`'"]+)''', iframehtml, re.IGNORECASE)
        if not video_id or not loader:
            utils.kodilog(iframehtml)
            raise _PlaybackError('Unsupported XtremeStream player layout')
        playlist_url = urllib_parse.urljoin(iframeurl, loader.group(1)) + video_id.group(1)

    playlist = _fresh_player_text(playlist_url, iframeurl)
    if not playlist.lstrip('\ufeff \t\r\n').startswith('#EXTM3U'):
        utils.kodilog('Perverzija: _xtremestream_hls() playlist={}'.format(playlist))
        raise _PlaybackError('XtremeStream did not return a playable HLS playlist')

    # Retain the complete master when it declares separate audio renditions.
    # Selecting only a video child in that case would discard its audio group.
    if re.search(r'^#EXT-X-MEDIA:.*TYPE=AUDIO', playlist, re.IGNORECASE | re.MULTILINE):
        return playlist_url

    links = {}
    stream_info = None
    for line in playlist.splitlines():
        line = line.strip()
        if line.upper().startswith('#EXT-X-STREAM-INF:'):
            stream_info = line
        elif line and not line.startswith('#') and stream_info:
            resolution = re.search(r'RESOLUTION=\d+x(\d+)', stream_info, re.IGNORECASE)
            if resolution:
                links[resolution.group(1)] = urllib_parse.urljoin(playlist_url, line)
            stream_info = None
    if links:
        return utils.prefquality(links, sort_by=lambda x: int(x), reverse=True)
    if '#EXTINF:' in playlist:
        return playlist_url
    raise _PlaybackError('No playable XtremeStream qualities found')


def _hls_play_url(url, referer):
    if urllib_parse.urlsplit(url).scheme not in ('http', 'https') or any(c in url for c in '|\r\n'):
        utils.kodilog('Perverzija: _hls_play_url() invalid URL={}'.format(url))
        raise _PlaybackError('Invalid XtremeStream stream URL')
    # The PHP API accepts this filename hint. Cumination uses the .m3u8 marker
    # to configure InputStream Adaptive with the HLS MIME type and headers.
    if '.m3u8' not in url.lower():
        url += ('&' if '?' in url else '?') + 'filename=stream.m3u8'
    headers = {'User-Agent': utils.USER_AGENT, 'Referer': referer}
    return url + '|' + urllib_parse.urlencode(headers)
