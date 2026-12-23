"""
    Cumination
    Copyright (C) 2022 Team Cumination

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
import re
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('hentaihavenc', '[COLOR hotpink]Hentaihaven[/COLOR][COLOR yellow] Broken[/COLOR]', 'https://hentaihaven.co/', 'hh.png', 'hentaihavenco')


def _abs(path):
    return path if path.startswith('http') else site.url[:-1] + path


def _next_page(html):
    for anchor in re.findall(r'<a[^>]*class="page-link"[^>]*>.*?</a>', html, re.DOTALL | re.IGNORECASE):
        if not re.search(r'>\s*Next\s*<', anchor, re.IGNORECASE):
            continue
        href = re.search(r'href="([^"]+)"', anchor, re.IGNORECASE)
        if not href or 'page=' not in href.group(1):
            continue
        page = re.search(r'[?&]page=(\d+)', href.group(1))
        if page:
            return _abs(href.group(1).replace('&amp;', '&')), page.group(1)
    return None, None



@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Genres[/COLOR]', site.url, 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Series[/COLOR]', site.url + 'series/', 'Series', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/?q=', 'Search', site.img_search)
    List(site.url)
    utils.eod()


@site.register()
def List(url):
    listhtml = utils.getHtml(url, site.url)
    for chunk in listhtml.split('<a class="a_item"')[1:]:
        chunk = chunk.split('</a>')[0]
        link = re.search(r'href="([^"]+)"', chunk)
        img = re.search(r'<img[^>]+src="([^"]+)"', chunk)
        name = re.search(r'<div class="video_title"[^>]*>([^<]+)<', chunk)
        if not link or not name:
            continue
        title = utils.cleantext(name.group(1))
        site.add_download_link(title, _abs(link.group(1)), 'Playvid', _abs(img.group(1)) if img else '', title)

    nexturl, page = _next_page(listhtml)
    if nexturl:
        site.add_dir('[COLOR hotpink]Next Page[/COLOR] ({0})'.format(page), nexturl, 'List', site.img_next)
    utils.eod()


@site.register()
def Categories(url):
    cathtml = utils.getHtml(url, site.url)
    match = re.compile(r'href="/genre/([^"/]+)/" class="genre_chip[^"]*">([^<]+)<', re.DOTALL | re.IGNORECASE).findall(cathtml)
    for slug, name in match:
        site.add_dir(utils.cleantext(name), site.url[:-1] + '/genre/' + slug + '/', 'List', '')
    utils.eod()


@site.register()
def Series(url):
    listhtml = utils.getHtml(url, site.url)
    for chunk in listhtml.split('<a class="vc_item"')[1:]:
        chunk = chunk.split('</a>')[0]
        link = re.search(r'href="([^"]+)"', chunk)
        img = re.search(r'<img[^>]*vcover[^>]*src="([^"]+)"', chunk) or re.search(r'<img[^>]+src="([^"]+)"', chunk)
        name = re.search(r'<div class="vcat_title">([^<]+)<', chunk)
        if not link or not name:
            continue
        title = utils.cleantext(name.group(1))
        site.add_dir(title, _abs(link.group(1)), 'List', _abs(img.group(1)) if img else site.img_cat)

    nexturl, page = _next_page(listhtml)
    if nexturl:
        site.add_dir('[COLOR hotpink]Next Page[/COLOR] ({0})'.format(page), nexturl, 'Series', site.img_next)
    utils.eod()


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    videopage = utils.getHtml(url, site.url)
    iframe = re.compile(r'<iframe[^>]+allowfullscreen[^>]+src="([^"]+)"', re.DOTALL | re.IGNORECASE).search(videopage)
    if not iframe:
        vp.progress.close()
        utils.notify('Oh oh', 'Couldn\'t find a playable link')
        return
    surl = iframe.group(1).replace('&amp;', '&')
    if 'nhplayer.com' not in surl:
        vp.play_from_link_to_resolve(surl)
        return
    playerhtml = utils.getHtml(surl, site.url)
    server = re.compile(r'<li data-id="([^"]+)', re.DOTALL | re.IGNORECASE).search(playerhtml)
    if not server:
        vp.progress.close()
        utils.notify('Oh oh', 'Couldn\'t find a playable link')
        return
    surl = server.group(1).replace('&amp;', '&')
    if not surl.startswith('http'):
        surl = 'https://nhplayer.com' + surl
    videohtml = utils.getHtml(surl, site.url)
    if re.compile(r'window\._pV\s*=|player-core-v2\.php', re.DOTALL | re.IGNORECASE).search(videohtml):
        vp.progress.close()
        utils.notify('Oh oh', 'nhplayer now uses a JS challenge, no playable link')
        return
    vp.direct_regex = r'file:\s*"([^"]+)"'
    vp.play_from_html(videohtml, surl)
    vp.progress.close()
    return




@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        List(url + keyword.replace(' ', '+'))
