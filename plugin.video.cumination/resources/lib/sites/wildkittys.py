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

from http import client
import re
import sys
import xbmc
import xbmcgui
import xbmcplugin
import json
from resources.lib import utils
from six.moves import urllib_parse
from urllib.parse import parse_qs, unquote, urlparse, urlunparse
from resources.lib.sites.xvideos import Playvid as XvideosPlayvid

from resources.lib.adultsite import AdultSite

site = AdultSite('wildkittys', '[COLOR hotpink]WildKittys[/COLOR]', 'https://wildkittys.com/', 'wildkittys.png', 'wildkittys')

addon = utils.addon

@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Models[/COLOR]', site.url + 'models/', 'Models', site.img_models)
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    List(site.url)



@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    delimiter = 'class="card"'
    re_videopage = 'href="([^"]+)"'
    re_name = '"title">([^>]+)<'
    re_img = 'src="([^"]+)"'
    re_duration = 'class="dur">([^<]+)<'
    re_quality = 'class="hd-video">([^>]+)</span>'
    # skip = 'class="no-thumb"'

    cm = []
    cm_lookupinfo = (utils.addon_sys + "?mode={}.Lookupinfo&url=".format(site.name))
    cm.append(('[COLOR deeppink]Lookup info[/COLOR]', 'RunPlugin(' + cm_lookupinfo + ')'))
    cm_related = (utils.addon_sys + "?mode={}.Related&url=".format(site.name))
    cm.append(('[COLOR deeppink]Related videos[/COLOR]', 'RunPlugin(' + cm_related + ')'))

    utils.videos_list(site, '{}.Playvid'.format(site.name), listhtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, re_quality=re_quality, contextm=cm)  #, skip=skip)
    container = re.compile(r'<nav class="catalog-pagination"(.+?)</nav', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if container:
        html = container[0]
        re_npurl = r'aria-current="page".+?href.+?href="([^"]+)"'
        re_npnr = r'aria-current="page".+?href.+?href="/\?page=(\d+)"'
        re_lpnr = r'aria-current="page".+?href.+?href=".*?=([^"]\d+)"'
        utils.next_page(site, '{}.List'.format(site.name), html, re_npurl, re_npnr, re_lpnr=re_lpnr, contextm='{}.GotoPage'.format(site.name))
    utils.eod()


@site.register()
def Models(url):
    html = utils.getHtml(url, site.url)
    delimiter = '<a class="model-card"'
    re_videopage = 'href="([^"]+)"'
    re_name = 'class="model-card-name">([^>]+)</span>'
    re_img = 'src="([^"]+)"'
    re_duration = 'class="model-card-stats"><span>([^<]+)</span>'
    utils.videos_list(site, '{}.List'.format(site.name), html, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, Folder=True)  #, skip=skip)
    pagination = re.compile(r'<nav class="catalog-pagination(.+?)</nav', re.DOTALL | re.IGNORECASE).findall(html)
    re_npurl = r'aria-current="page".+?href.+?href="([^"]+)"'
    re_npnr = r'aria-current="page".+?href.+?href=".+?\?page=(\d+)"'
    re_lpnr = r'href="https://xsharings\.com/(?:actors|categories)/page/(\d+)/">Last<'
    utils.next_page(site, '{}.Models'.format(site.name), pagination[0], re_npurl, re_npnr, re_lpnr=re_lpnr)
    utils.eod()

@site.register()
def Categories(url):
    html = utils.getHtml(url, site.url)
    container = re.search('<div class="stack"(.+?)</main', html, flags=re.DOTALL | re.IGNORECASE)
    if not container:
        return
    delimiter = '<a class="row"'
    # re_name = '<div[^>]*font-weight:\s*500;?[^>]*>(.*?)</div>'
    re_name = '500">([^>]+)</div>'
    re_videopage = 'href="([^"]+)"'
    utils.videos_list(site, '{}.List'.format(site.name), container.group(1), delimiter, re_videopage, re_name, Folder=True)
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
    html = utils.getHtml(url)

    html = html.replace('\\u0026', '&')
    html = html.replace('\\"', '"')

    m = re.search(r'"sources"\s*:\s*(\[[^\]]+\])', html, re.DOTALL)
    if m:
        try:
            sources_json = json.loads(m.group(1))
            for item in sources_json:
                utils.kodilog('@@@@ ITEM=%r' % item)
            sources = {}
            for item in sources_json:
                quality = item.get('quality')
                stream = item.get('url')

                if quality and stream:
                    sources['%sp' % quality] = stream

            if sources:
                videourl = utils.selector(
                    utils.i18n('pick_qual'),
                    sources,
                    setting_valid='qualityask',
                    sort_by=lambda x: int(x[0].replace('p', '')),
                    reverse=False
                )
                headers = (
                    'Accept=*/*&'
                    'Accept-Language=en-US,en;q=0.9&'
                    'DNT=1&'
                    'Origin=https://wildkittys.com&'
                    'Referer=https://wildkittys.com/&'
                    'Sec-Fetch-Dest=empty&'
                    'Sec-Fetch-Mode=cors&'
                    'Sec-Fetch-Site=cross-site&'
                    'User-Agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0'
                )

                li = xbmcgui.ListItem(path=videourl)
                li.setProperty('inputstream', 'inputstream.adaptive')
                li.setProperty('inputstreamaddon', 'inputstream.adaptive')
                li.setProperty(
                    'inputstream.adaptive.manifest_type', 'hls')

                li.setMimeType('application/vnd.apple.mpegurl')
                li.setContentLookup(False)
                li.setProperty(
                    'inputstream.adaptive.manifest_headers', headers)

                li.setProperty(
                    'inputstream.adaptive.stream_headers', headers)

                if int(sys.argv[1]) == -1:
                    xbmc.Player().play(videourl, li)
                else:
                    xbmcplugin.setResolvedUrl(utils.addon_handle, True, li)

        except Exception as e:
            utils.kodilog('@@@@ PLAYVID sources error: %s' % e)
    return None


@site.register()
def Related(url):
    contexturl = (utils.addon_sys + "?mode={}.List&url=".format(site.name) + urllib_parse.quote_plus(url))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Lookupinfo(url):
    lookup_list = [
        ("Actors", r'<a href="(https://xsharings.com/actor/[^"]+)" title="([^"]+)">', ''),
        ("Categories", r'<a href="(https://xsharings.com/category/[^/]+/)" class="label" title="([^"]+)">', ''),
    ]
    lookupinfo = utils.LookupInfo('', url, 'List', lookup_list)
    lookupinfo.getinfo()
