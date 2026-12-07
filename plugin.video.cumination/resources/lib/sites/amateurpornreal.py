'''
    Cumination
    Copyright (C) 2025 Team Cumination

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
import xbmc
import xbmcgui
import json
from resources.lib import utils
from six.moves import urllib_parse
import base64
from urllib.parse import parse_qs, unquote, urlparse, urlunparse
from resources.lib.sites.xvideos import Playvid as XvideosPlayvid

from resources.lib.adultsite import AdultSite

site = AdultSite('amateurpornreal', '[COLOR hotpink]AmateurPornReal[/COLOR]', 'https://amateurpornreal.com/', 'https://amateurpornreal.com/wp-content/uploads/2020/12/AmateurPornReal.png', 'amateurpornreal')

addon = utils.addon


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/page/1/', 'Categories', site.img_cat)
    # site.add_dir('[COLOR hotpink]Tags[/COLOR]', site.url + 'tags/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Studios[/COLOR]', site.url + 'studios/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Pornstars[/COLOR]', site.url + 'pornstars/', 'Categories', site.img_star)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    List(site.url + 'page/1?filter=latest')


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    if 'Nothing found' in listhtml:
        utils.notify('No results found', 'Try a different search term')
        return
    match = re.compile(r'<main id="main"(.+?)</main>', re.IGNORECASE | re.DOTALL).findall(listhtml)
    if not match: return
    container = match[0]

    delimiter = '<article id="post-'
    re_videopage = 'href="([^"]+)"'
    re_name = 'title="([^"]+)"'
    re_img = '<img.+?src="([^"]+)"'
    re_duration = 'clock-o"></i>([^<]+)<'
    re_quality = 'class="hd-video">([^>]+)</span>'
    skip = 'class="no-thumb"'

    cm = []
    cm_lookupinfo = (utils.addon_sys + "?mode=amateurpornreal.Lookupinfo&url=")
    cm.append(('[COLOR deeppink]Lookup info[/COLOR]', 'RunPlugin(' + cm_lookupinfo + ')'))
    cm_related = (utils.addon_sys + "?mode={}.Related&url=".format(site.name))
    cm.append(('[COLOR deeppink]Related videos[/COLOR]', 'RunPlugin(' + cm_related + ')'))

    utils.videos_list(site, '{}.Playvid'.format(site.name), container, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, re_quality=re_quality, contextm=cm, skip=skip)
    container = re.compile(r'class="pagination"(.+?)</div', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if container:
        html = container[0]
        re_npurl = r'class="current".+?href="([^"]+)"'
        re_npnr = r'class="current".+?href=".+?(\d+).+?"'
        re_lpnr = r'(?<=/page/)\d+(?=/[^"]*">Last<)'
        utils.next_page(site, '{}.List'.format(site.name), html, re_npurl, re_npnr, re_lpnr=re_lpnr, contextm='{}.GotoPage'.format(site.name))
    utils.eod()


@site.register()
def Categories(url):
    cathtml = utils.getHtml(url, site.url)
    if '/tags/' in url:
        delimiter = '<a class="btn btn-ghost"'
        xbmcgui.Dialog().textviewer(url, url)
        re_name = '">#(.+?)</a'
    else:
        delimiter = 'article id="post'
        re_name = '(?:data-title|\stitle)="([^"]+)"'
    re_videopage = 'href="([^"]+)"'
    re_img = '<img.+?src="([^"]+)"'
    utils.videos_list(site, '{}.List'.format(site.name), cathtml, delimiter, re_videopage, re_name, re_img, Folder=True)

    re_npurl = r'class="current">\d+</a>.*?href="([^"]+)"'
    re_npnr = r'class="current">\d+</a>.*?href=".*?>(\d+)</a>'
    utils.next_page(site, '{}.Categories'.format(site.name),  cathtml, re_npurl, re_npnr)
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
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url += keyword.replace(' ', '+')
        List(url)


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    try:
        html = utils.getHtml(url)
    except:
        utils.notify(name, utils.i18n('not_found'))
        return
    links = re.compile(r'<iframe src="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(html)
    if links:
        parsed_url = urlparse(links[0])
        query_params = parse_qs(parsed_url.query)
        try:
            encoded_val = query_params["q"][0]
        except: return
        base64_decoded = base64.b64decode(encoded_val).decode("utf-8")
        fully_decoded_value = unquote(base64_decoded)
        new_query_parts = []
        for k, v in query_params.items():
            if k == "q":
                new_query_parts.append(f"{k}={fully_decoded_value}")
            else:
                new_query_parts.append(f"{k}={v[0]}")

        new_query_string = "&".join(new_query_parts)

        rebuilt_url = urlunparse((
            parsed_url.scheme,
            parsed_url.netloc,
            parsed_url.path,
            parsed_url.params,
            new_query_string,
            parsed_url.fragment,
        ))
        match = re.search(r'src=["\']([^"\']+)["\']', rebuilt_url)
        if match:
            url = match.group(1)

        if 'xvideos' in url:
            XvideosPlayvid(url, name, download=download)
            return
        html = utils.getHtml(url)
        vp.play_from_link_to_resolve(url)
        return
    else:
        utils.notify(name, utils.i18n('not_found'))


@site.register()
def Related(url):
    contexturl = (utils.addon_sys + "?mode={}.List&url=".format(site.name) + urllib_parse.quote_plus(url))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')
