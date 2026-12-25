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

site = AdultSite('taboodude', '[COLOR hotpink]Taboodude[/COLOR]', 'https://taboodude.com/', 'taboodude.png', 'taboodude', extract_meta=False)
sort_by = [('Newest', '{0}'.format(site.url)),
           ('', ''),
           ('Most Viewed', '{0}?sort_by=most-viewed'.format(site.url)),
           ('Longest', '{0}?sort_by=longest'.format(site.url))
           ]


def get_sort_index():
    try:
        index = int(utils.addon.getSetting('sortwxf') or '0')
    except ValueError:
        index = 0

    if 0 <= index < len(sort_by) and all(sort_by[index]):
        return index

    return next((i for i, (label, url) in enumerate(sort_by) if label and url), 0)


@site.register(default_mode=True)
def Main():
    site.show_about()
    index = get_sort_index()
    label, url_template = sort_by[index]

    site.add_dir('[COLOR hotpink]Models[/COLOR]', site.url + 'models', 'Categories', site.img_models)
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories', 'Categories', site.img_cat)
    # site.add_dir('[COLOR hotpink]Tags[/COLOR]', site.url + '?2', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search?q={}&page=1', 'Search', site.img_search)
    site.add_dir(
        '[COLOR hotpink]Sort: [/COLOR][B][COLOR FFFFFF00]{}[/COLOR][/B]'.format(label),
        url_template,
        '{}.Sort'.format(site.name),
        site.img_filters,
        Folder=False
    )
    List(url_template.format(site.url))    
    # List(site.url)      # + '?page=1')


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    if re.search(r'no\s+result\s+found', listhtml, re.I):
        keyword = re.search(r'q=(.+?)&', url, re.I)[1].replace('+', ' ')
        utils.notify(keyword, 'Nothing found')
        return
    delimiter = 'class="video-card"'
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
    html = utils.getHtml(url)
    delimiter = r'class="record-card"'
    re_name = r'\stitle="([^"]+)">'
    re_videopage = r'href="([^"]+)"'
    re_img = r'src="([^"]+)"'
    utils.videos_list(site, '{}.List'.format(site.name), html, delimiter, re_videopage, re_name, re_img, Folder=True)
    container = re.compile(r'class="pagination(.+?)</div', re.DOTALL | re.IGNORECASE).findall(html)
    if container:
        re_npurl = r'page-current.+?href="([^"]+)"'
        re_npnr = r'page-current.+?href=".+?page=(\d+)"'
        utils.next_page(site, '{}.Categories'.format(site.name), container[0], re_npurl, re_npnr)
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


@site.register()
def Sort(url):
    available = [(i, label) for i, (label, url) in enumerate(sort_by) if label and url]

    if not available:
        return

    indices, labels = zip(*available)
    current = get_sort_index()

    selection = xbmcgui.Dialog().select(
        'Select',
        list(labels),
        preselect=indices.index(current) if current in indices else 0
    )

    if selection < 0:
        return

    selected_index = indices[selection]

    if selected_index != current:
        utils.addon.setSetting('sortwxf', str(selected_index))
        utils.refresh()
