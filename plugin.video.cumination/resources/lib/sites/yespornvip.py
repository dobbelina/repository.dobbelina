# -*- coding: utf-8 -*-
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

import re
import time
from six.moves import urllib_parse
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('yespornvip', '[COLOR hotpink]YesPorn.vip[/COLOR]', 'https://yesporn.vip/', 'yespornvip.webp', 'yespornvip')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Channels[/COLOR]', site.url + 'channels/', 'Channels', site.img_cat)
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/', 'Search', site.img_search)

    List(site.url)
    utils.eod()


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    if 'There is no data in this list' in listhtml:
        utils.notify('Oh oh', 'Nothing found!')
        return
    # note: the site really does misspell the quality div as "qualtiy" - do not fix it
    match = re.compile(
        r'<div[^>]*class="thumb thumb_rel item(?![^"]*item--adv-thumb)[^"]*"[^>]*>.*?'
        r'<a\s+href="([^"]+)"\s+title="([^"]+)"[^>]*>.*?'
        r'(?:data-original|data-webp)="([^"]+)"[^>]*>.*?'
        r'<div class="qualtiy">\s*([^<]+)\s*</div>.*?'
        r'<div class="time">\s*([^<]+)\s*</div>',
        re.DOTALL | re.IGNORECASE
    ).findall(listhtml)
    for videopage, name, img, quality, duration in match:
        name = utils.cleantext(name)
        # the video page carries every quality, the /embed/ page only ever offers 480p
        videopage = urllib_parse.urljoin(site.url, videopage)
        site.add_download_link(name + u' [COLOR yellow]({0})[/COLOR][COLOR hotpink] [{1}][/COLOR]'.format(duration, quality), videopage, 'Playvid', img, name)

    add_next_page(listhtml, url)
    utils.eod()


@site.register()
def Channels(url):
    list_tiles(url, 'Channels')


@site.register()
def Categories(url):
    list_tiles(url, 'Categories')


def list_tiles(url, action):
    listhtml = utils.getHtml(url)
    tiles = []
    for tileurl, block in re.compile(r'<a class="yp-ctile" href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE).findall(listhtml):
        name = re.search(r'<strong[^>]*>([^<]+)</strong>', block)
        if not name:
            continue
        img = re.search(r'data-original="([^"]+)"', block) or re.search(r'src="(https?://[^"]+)"', block)
        tiles.append((utils.cleantext(name.group(1)), tileurl, img.group(1) if img else site.img_cat))
    # the tile opens a normal video list, so it must route to List, not back to this directory
    if action == 'Channels':
        tiles.sort(key=lambda tile: tile[0].lower())
    for name, tileurl, img in tiles:
        site.add_dir(name, tileurl, 'List', img)
    add_next_page(listhtml, url, action)
    utils.eod()


def add_next_page(listhtml, url, action='List'):
    # the server rendered next anchor is single quoted on channel/category lists and missing
    # entirely on search lists, so match the quotes loosely and keep a numbered pager fallback
    nxt = re.search(r'''<a[^>]*class=['"]next['"][^>]*>''', listhtml, re.DOTALL | re.IGNORECASE)
    if nxt:
        href = re.search(r'''href=['"]([^'"]+)['"]''', nxt.group(0))
        # pager with a real path, e.g. <a class='next' href="/channels/bang-sl1rz5/2/">
        if href and not href.group(1).startswith('#'):
            nexturl = urllib_parse.urljoin(url, href.group(1))
            pagenum = re.search(r'/(\d+)/?$', nexturl)
            site.add_dir('Next Page... ({0})'.format(pagenum.group(1) if pagenum else '?'), nexturl, action, site.img_next)
            return

    # search, categories and the home feed page through the async get_block endpoint.
    # the page number lives in data-parameters, so take the anchor for the page after this one
    current = re.search(r'[?&]from[a-z_]*=(\d+)', url)
    current = int(current.group(1)) if current else 1
    tags = re.findall(r'''<a\b[^>]*data-container-id=['"][^'"]*_pagination['"][^>]*>''', listhtml, re.DOTALL | re.IGNORECASE)
    for tag in tags:
        blockid = re.search(r'''data-block-id=['"]([^'"]+)['"]''', tag)
        params = re.search(r'''data-parameters=['"]([^'"]+)['"]''', tag)
        if not blockid or not params:
            continue
        pagenum = 0
        for param in params.group(1).split(';'):
            key, _, value = param.partition(':')
            if key.split('+')[0].startswith('from') and value.isdigit():
                pagenum = int(value)
        if pagenum != current + 1:
            continue
        query = []
        for param in params.group(1).split(';'):
            if not param:
                continue
            key, _, value = param.partition(':')
            # "+" joins params sharing a value, e.g. from_videos+from_albums:2
            for subkey in key.split('+'):
                query.append('{0}={1}'.format(subkey, value))
        nexturl = '{0}?mode=async&function=get_block&block_id={1}&{2}&_={3}'.format(url.split('?')[0], blockid.group(1), '&'.join(query), int(time.time() * 1000))
        site.add_dir('Next Page... ({0})'.format(pagenum), nexturl, action, site.img_next)
        return


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url += keyword.replace(' ', '+')
        List(url + '/')


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    html = utils.getHtml(url)

    # the video page lists video_url/video_alt_url/video_alt_url2 with *_text labels
    # (480p/720p/1080p); play_from_kt_player picks the best one the quality setting allows
    if not re.search(r"video(?:_|_alt_)url\d?:\s*'", html, flags=re.DOTALL | re.IGNORECASE):
        vp.play_from_site_link(url + ('' if url.endswith('/') else '/'))
        return
    vp.play_from_kt_player(html, referer=url)
