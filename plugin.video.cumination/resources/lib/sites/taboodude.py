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
import xbmcgui
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('taboodude', '[COLOR hotpink]Taboodude[/COLOR]', 'https://taboodude.com/', 'taboodude.png', 'taboodude', extract_meta=True)


@site.register(default_mode=True)
def Main():
    window = xbmcgui.Window(10000)
    key = 'cumination.about.{}'.format(site.name)
    if not window.getProperty(key):
        site.extract_meta = True
        site.meta = site.get_meta_description()
        utils.show_about(site)
        window.setProperty(key, 'shown')

    site.add_dir('[COLOR hotpink]Models[/COLOR]', site.url + '?0', 'Categories', site.img_models)
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + '?1', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Tags[/COLOR]', site.url + '?2', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search?q={}&page=1', 'Search', site.img_search)
    List(site.url + '?page=1')


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    if re.search(r'no\s+result\s+found', listhtml, re.I):
        keyword = re.search(r'q=(.+?)&', url, re.I)[1].replace('+', ' ')
        utils.notify(keyword, 'Nothing found')
        return
    delimiter = 'class="item  "'
    re_videopage = 'href="([^"]+)"'
    re_name = 'title(?:="|>)([^"<]+?)(?:"|<)'
    re_img = 'src="([^"]+)"'
    re_duration = 'duration">([^<]+)<'
    re_quality = 'class="is-hd">([^>]+)</span>'
    utils.videos_list(site, '{}.Playvid'.format(site.name), listhtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, re_quality=re_quality)

    container = re.compile(r'class="pagination(.+?)</div', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if container:
        html = container[0]
        match = re.compile(r'class="page-current".+?href="([^"]+(\d+))"', re.DOTALL | re.IGNORECASE).findall(html)
        if match:
            if site.url not in match[0][0]:
                url = site.url[:-1] + match[0][0]
                site.add_dir('[COLOR hotpink]Next Page ({0})[/COLOR]'.format(match[0][1]), url, 'List', site.img_next)
    utils.eod()


@site.register()
def Categories(url):
    html = utils.getHtml(site.url)
    i = int(url.split('?')[1])

    container = re.compile('<div class="footer-models-grid"(.+?)<div', re.DOTALL | re.IGNORECASE).findall(html)
    if not container:
        return
    delimiter = '<li>'
    re_name = 'href=".+?">([^>]+)<'
    re_videopage = 'href="([^"]+)"'
    utils.videos_list(site, '{}.List'.format(site.name), container[i], delimiter, re_videopage, re_name, Folder=True)
    utils.eod()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url = url.format(keyword.replace(' ', '+'))
        List(url)


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.play_from_site_link(url)
