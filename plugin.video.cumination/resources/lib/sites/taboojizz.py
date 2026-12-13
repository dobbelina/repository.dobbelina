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

site = AdultSite('taboojizz', '[COLOR hotpink]Taboojizz[/COLOR]', 'https://taboojizz.com/', 'taboojizz.png', 'taboojizz')


@site.register(default_mode=True)
def Main():
    window = xbmcgui.Window(10000)
    key = 'cumination.about.{}'.format(site.name)
    if not window.getProperty(key):
        site.extract_meta = True
        site.meta = site.get_meta_description()
        utils.show_about(site)
        window.setProperty(key, 'shown')

    site.add_dir('[COLOR hotpink]Actors[/COLOR]', site.url + 'actors-7536/', 'Categories', site.img_models)
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories-2781/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'page/1/?s=', 'Search', site.img_search)
    List(site.url + 'page/1/')


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    if re.search(r'nothing\s+found', listhtml, re.I):
        keyword = re.search(r's=(.+)', url, re.I)[1].replace('+', ' ')
        utils.notify(keyword, 'Nothing found')
        return
    delimiter = '<article data-video-id='
    re_videopage = 'href="([^"]+)"'
    re_name = 'title(?:="|>)([^"<]+?)(?:"|<)'
    re_img = 'src="([^"]+)"'
    re_duration = 'fa-clock-o"></i>([^<]+)</span>'
    re_quality = 'class="hd-video">([^>]+)</span>'
    utils.videos_list(site, '{}.Playvid'.format(site.name), listhtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, re_quality=re_quality)

    container = re.compile(r'class="pagination(.+?)</div', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if container:
        html = container[0]
        re_npurl = r'class="current".+?href="([^"]+)"'
        re_npnr = r'class="current".+?href=".*?/page/(\d+)/.+?"'
        re_lpnr = r'class="current".+?href=".*?/page/(\d+)/">Last'
        utils.next_page(site, '{}.List'.format(site.name), html, re_npurl, re_npnr, re_lpnr)
    utils.eod()


@site.register()
def Categories(url):
    html = utils.getHtml(url)
    container = re.compile('class="videos-list">(.+?)</main', re.DOTALL | re.IGNORECASE).findall(html)
    if not container:
        return
    delimiter = '<article id="post-'
    re_name = 'title="([^"]+)"'
    re_videopage = 'href="([^"]+)"'
    re_img = 'data-src="([^"]+)"'
    utils.videos_list(site, '{}.List'.format(site.name), container[0], delimiter, re_videopage, re_name, re_img=re_img, Folder=True)
    container = re.compile(r'class="pagination(.+?)</div', re.DOTALL | re.IGNORECASE).findall(html)
    if container:
        html = container[0]
        re_npurl = r'class="current".+?href="([^"]+)"'
        re_npnr = r'class="current".+?href=".*?/page/(\d+)/.+?"'
        re_lpnr = r'class="current".+?href=".*?/page/(\d+)/">Last'
        utils.next_page(site, '{}.Categories'.format(site.name), html, re_npurl, re_npnr, re_lpnr)

    utils.eod()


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
    vp.play_from_site_link(url)
