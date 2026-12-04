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

import json
import re
import xbmc, xbmcgui
import urllib.error as urllib_error
import urllib.parse as urllib_parse
from resources.lib import utils, jsunpack
from six.moves.urllib.parse import urljoin, urlparse
from resources.lib.adultsite import AdultSite
from resources.lib.sites.yespornvip import Playvid as YespornvipPlayvid


site = AdultSite('xfantazy', '[COLOR hotpink]xfantazy[/COLOR]', 'https://xfantazy.org/', 'xfantazy.png', 'xfantazy')

addon = utils.addon


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/?sort_by=title', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Models[/COLOR]', site.url + 'models/?sort_by=total_videos&from=1', 'Categories', site.img_models)  #sort_by=title, total_video, avg_video_rating
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/?q=', 'Search', site.img_search)
    List('https://xfantazy.org/latest-updates/?block_id=list_videos_latest_videos_list&sort_by=post_date&from=1')


@site.register()
def List(url):
    if not '&from=' in url:
        url += '?block_id=list_videos_latest_videos_list&sort_by=post_date&from=1'
    listhtml = utils.getHtml(url)
    delimiter = r'class="thumb\s'
    re_videopage = 'href="([^"]+)"'
    re_name = 'title="([^"]+)"'
    re_img = r'(?:class="lazy-load"\ssrc|data-webp)="([^"]+jpg)"'
    re_duration = r'class="time">([^>]+)</div>'
    skip = r'class="thumb thumb_rel'

    cm = []
    cm_lookupinfo = (utils.addon_sys + "?mode=" + str('{}.Lookupinfo'.format(site.name)) + "&url=")
    cm.append(('[COLOR deeppink]Lookup info[/COLOR]', 'RunPlugin(' + cm_lookupinfo + ')'))
    cm_related = (utils.addon_sys + "?mode=" + str('{}.Related'.format(site.name)) + "&url=")
    cm.append(('[COLOR deeppink]Related videos[/COLOR]', 'RunPlugin(' + cm_related + ')'))

    utils.videos_list(site, '{}.Playvid'.format(site.name), listhtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, contextm=cm, skip=skip)
    container = re.compile(r'<div class="pagination"(.+?)</div', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if container:
        np = re.findall(r'class="active[^"]*".*?data-parameters="[^"]*from:(\d+)"', container[0], re.DOTALL | re.IGNORECASE)
        if  np:
            np = np[0]
            nextpage = re.sub(r'from=\d+', f'from={np}', url)
            pages = [int(x) for x in re.findall(r'data-parameters="[^"]*from:(\d+)"', listhtml)]
            lpnr = max(pages)
            cm_page = (utils.addon_sys + "?mode={}.GotoPage".format(site.name) + "&url=" + urllib_parse.quote_plus(nextpage) + "&np=" + str(np) + "&lp=" + str(9999))
            cm = [('[COLOR violet]Goto Page #[/COLOR]', 'RunPlugin(' + cm_page + ')')]

            site.add_dir('[COLOR hotpink]Next Page... ({0}/{1})[/COLOR]'.format(np, lpnr), nextpage, 'List', site.img_next, contextm=cm)

    utils.eod()

@site.register()
def Categories(url):
    try:
        cathtml = utils.getHtml(url, site.url)
    except urllib_error.URLError as e:
        utils.notify(e)
        return
    delimiter = r'class="thumb\s'
    re_videopage = 'href="([^"]+)"'
    re_name = 'title="([^"]+)"'
    re_img = r'(?:img\ssrc|data-webp)="([^"]+jpg)"'
    re_duration = r'</i>\s*([\d.]+[KMB]?)\s*</div>'
    utils.videos_list(site, '{}.List'.format(site.name), cathtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, Folder=True)
    if 'load-more' in cathtml:
        np = int(re.search(r'from=(\d+)', url).group(1)) + 1
        nextpage = re.sub(r'from=(\d+)', lambda m: f'from={int(m.group(1)) + 1}', url) 
        site.add_dir('[COLOR hotpink]Next Page... ({0})[/COLOR]'.format(np), nextpage, 'Categories', site.img_next)
    utils.eod()

@site.register()
def GotoPage(url, np, lp):
    dialog = xbmcgui.Dialog()
    pg = dialog.numeric(0, 'Enter Page number')
    if pg:
        url = re.sub(r'from=\d+', f'from={pg}', url)
        if int(lp) > 0 and int(pg) > int(lp):
            utils.notify(msg='Out of range!')
            return
        contexturl = (utils.addon_sys + "?mode={}.List".format(site.name) + "&url=" + urllib_parse.quote_plus(url))
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')

@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url += keyword.replace(' ', '-')
        List(url)


@site.register()
def Playvid(url, name, download=None):
    YespornvipPlayvid(url, name, download=download)

