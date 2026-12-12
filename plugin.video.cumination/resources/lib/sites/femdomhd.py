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

site = AdultSite('FemdomHD', '[COLOR hotpink]FemdomHD[/COLOR]', 'https://femdomhd.net/', 'femdomhd.png', 'femdomhd')


@site.register(default_mode=True)
def Main():
    window = xbmcgui.Window(10000)
    key = 'cumination.about.{}'.format(site.name)
    if not window.getProperty(key):
        site.extract_meta = True
        site.meta = site.get_meta_description()
        utils.show_about(site)
        window.setProperty(key, 'shown')

    site.add_dir('[COLOR hotpink]Models[/COLOR]', site.url + 'models/?sort_by=model_viewed&from=1', 'Models', site.img_models)
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/?sort_by=title', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/{}/?from_videos=1', 'Search', site.img_search)
    List(site.url + 'latest-updates/1/')


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    delimiter = 'class="item  "'
    re_videopage = 'href="([^"]+)"'
    re_name = 'title(?:="|>)([^"<]+?)(?:"|<)'
    re_img = 'data-webp="([^"]+)"'
    re_duration = 'duration">([^<]+)<'
    utils.videos_list(site, '{}.Playvid'.format(site.name), listhtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration)

    container = re.compile(r'class="pagination-holder(.+?)</div', re.DOTALL | re.IGNORECASE).findall(listhtml)
    if container:
        html = container[0]
        match = re.compile(r'class="page-current.+?(?:;from:|from_albums:)(\d+).+?href=".+:([^"]\d+)">Last<', re.DOTALL | re.IGNORECASE).findall(html)
        if match:
            if re.search(r'/\d+', url):
                url = re.sub(r'/\d+', f'/{match[0][0]}', url)
            elif re.search(r'=\d+', url):
                url = re.sub(r'=\d+', f'={match[0][0]}', url)
            else:
                url += '2/'
            site.add_dir('[COLOR hotpink]Next Page ({0}/{1})[/COLOR]'.format(match[0][0], match[0][1]), url, 'List', site.img_next)
    utils.eod()


@site.register()
def Models(url):
    html = utils.getHtml(url, site.url)
    container = re.search('<div id="list_models_models_list"(.+?)<div class="box tags-cloud"', html, flags=re.DOTALL | re.IGNORECASE)
    delimiter = 'class="item"'
    re_name = 'title="([^"]+)"'
    re_videopage = 'href="([^"]+)"'
    re_img = 'src="([^"]+)"'
    re_desc = 'class="videos">([^>]+)<'
    utils.videos_list(site, '{}.List'.format(site.name), container.group(1), delimiter, re_videopage, re_name, re_img, re_desc=re_desc, Folder=True)
    container = re.compile(r'class="pagination-holder(.+?)</div', re.DOTALL | re.IGNORECASE).findall(html)
    if container:
        html = container[0]
        re_npurl = r'class="page-current.+?href="([^"]+)"'
        re_npnr = r'class="page-current.+?;from:(\d+)'
        re_lpnr = r'class="page-current.+?href=".+:([^"]\d+)">Last<'
    utils.next_page(site, '{}.Models'.format(site.name), container[0], re_npurl, re_npnr, re_lpnr)
    utils.eod()


@site.register()
def Categories(url):
    html = utils.getHtml(url, site.url)
    container = re.search('<div class="list-categories"(.+?)<div class="box tags-cloud"', html, flags=re.DOTALL | re.IGNORECASE)
    if not container:
        return
    delimiter = 'class="item"'
    re_name = 'title="([^"]+)"'
    re_videopage = 'href="([^"]+)"'
    re_img = 'src="([^"]+)"'
    re_desc = 'class="videos">([^>]+)<'
    utils.videos_list(site, '{}.List'.format(site.name), container.group(1), delimiter, re_videopage, re_name, re_img=re_img, re_desc=re_desc, Folder=True)
    utils.eod()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url = url.format(keyword.replace(' ', '-'))
        List(url)


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    html = utils.getHtml(url)
    links = re.compile(r"video_url: '([^']+)'", re.DOTALL | re.IGNORECASE).findall(html)
    if links:
        vp.play_from_direct_link(links[0])
        return
    else:
        utils.notify(name, utils.i18n('not_found'))
