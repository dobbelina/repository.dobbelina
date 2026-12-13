'''
    Cumination
    Copyright (C) 2018 Whitecream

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

from resources.lib import utils
from resources.lib.adultsite import AdultSite
from resources.lib.sites.pornhub import Playvid as pornhubPlayvid
from resources.lib.sites.txxx import Playvid as txxxPlayvid

site = AdultSite('pornroom', '[COLOR hotpink]ThePornRoom[/COLOR]', 'https://thepornroom.com/', 'pornroom.jpg', 'pornroom')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/', 'Cat', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    List(site.url + '?filter=latest')


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    if '0 videos found' in listhtml:
        utils.notify('No videos found', 'No videos found on this page')
        utils.eod()
        return

    match = re.compile(r'data-post-id=".+?(?:poster|data-src)="([^"]+).+?class="duration">([^<]+)<.+?href="([^"]+)"\s*title="([^"]+)', re.DOTALL | re.IGNORECASE).findall(listhtml)
    for img, duration, video, name in match:
        name = utils.cleantext(name)
        img = img.replace('&amp;', '&').replace('&#038;', '&').replace('#038;', '&') + '|Referer=' + site.url
        site.add_download_link(name, video, 'Playvid', img, name, duration=duration)

    np = re.compile(r'class="page-link current".+?href="([^"]+)"', re.DOTALL | re.IGNORECASE).search(listhtml)
    if np:
        page_number = np.group(1).split('/')[-2]
        site.add_dir('Next Page (' + page_number + ')', np.group(1), 'List', site.img_next)

    utils.eod()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        searchUrl = url + keyword.replace(' ', '+')
        List(searchUrl)


@site.register()
def Cat(url):
    listhtml = utils.getHtml(url)
    match = re.compile(r'class="thumb" href="([^"]+)" title="([^"]+)".+?data-src="([^"]+)".+?class="video-datas">([^<]+)<', re.DOTALL | re.IGNORECASE).findall(listhtml)
    for catpage, name, img, videos in sorted(match, key=lambda x: x[1].strip().lower()):
        name = utils.cleantext(name.strip())
        name += ' [COLOR hotpink](' + videos.strip() + ')[/COLOR]'
        img = img.replace('&amp;', '&').replace('&#038;', '&').replace('#038;', '&') + '|Referer=' + site.url
        site.add_dir(name, catpage + '?filter=latest', 'List', img)
    utils.eod()


@site.register()
def Playvid(url, name, download=None):
    playhtml = utils.getHtml(url)
    match = re.compile(r'<iframe.+?src="([^"]+)"', re.DOTALL).search(playhtml)
    if match:
        video_url = match.group(1)
        if 'pornhub.com' in video_url:
            pornhubPlayvid(video_url, name, download=download)
        elif 'txxx.com' in video_url:
            video_url = utils.getVideoLink(video_url)
            video_url = video_url.replace('embed/', '').split('/?')[0]
            txxxPlayvid(video_url, name, download=download)
        else:
            utils.notify('Video not supported', 'This video is not supported by Cumination')
