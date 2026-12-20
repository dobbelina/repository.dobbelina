'''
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
'''

import re
import xbmc
import xbmcgui
from resources.lib import utils
from resources.lib.adultsite import AdultSite
from six.moves import urllib_parse
import json

site = AdultSite('netfapx', '[COLOR hotpink]Netfapx[/COLOR]', 'https://netfapx.com/', 'https://netfapx.com/wp-content/uploads/2017/11/netfapx-lg-1_319381e1f227e13ae1201bfa30857622.png', 'netfapx')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories & Tags[/COLOR]', site.url + 'categories', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Pornstars[/COLOR]', site.url + 'pornstar/?orderby=popular', 'Pornstars', site.img_star)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    List(site.url + '?orderby=newest')
    utils.eod()


@site.register()
def List(url):
    html = utils.getHtml(url, site.url)
    if '>No posts found.<' in html or 'Sorry, the page you were looking for was not found' in html:
        utils.notify(msg='Nothing found')
        utils.eod()
        return

    delimiter = 'class=playpreview'
    re_videopage = r'href=([^\s>]+)'
    re_name = 'alt="?([^">]+)'
    re_img = r'src=([^\s]+jpg)'
    re_duration = r'Duration>([\d:]+)'
    utils.videos_list(site, 'netfapx.Playvid', html, delimiter, re_videopage, re_name, re_img, re_duration=re_duration)

    re_npurl = r'href="([^"]+)"\s*class="?next"?>Next'
    re_npnr = r'/page/(\d+)\D+class="?next"?>Next'
    utils.next_page(site, 'netfapx.List', html, re_npurl, re_npnr, videos_per_page=30, contextm='netfapx.GotoPage')
    utils.eod()


@site.register()
def GotoPage(list_mode, url, np, lp):
    dialog = xbmcgui.Dialog()
    pg = dialog.numeric(0, 'Enter Page number')
    if pg:
        url = url.replace('/page/{}'.format(np), '/page/{}'.format(pg))
        if int(lp) > 0 and int(pg) > int(lp):
            utils.notify(msg='Out of range!')
            return
        contexturl = (utils.addon_sys + "?mode=" + str(list_mode) + "&url=" + urllib_parse.quote_plus(url))
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Categories(url):
    cathtml = utils.getHtml(url)
    flags = re.IGNORECASE | re.DOTALL
    category_section = re.search(r'<div\b[^>]*\bclass=["\']?cat-thumb\b[^>]*>(.*?)</div>', cathtml, flags)
    if category_section:
        match = re.compile(
            r'<a\b[^>]*\bhref=["\']?([^"\'\s>]+)["\']?[^>]*>\s*'
            r'<img\b[^>]*\bsrc=["\']?([^"\'\s>]+)',
            flags
        ).findall(category_section.group(1))
        for caturl, img in match:
            name = img.split('/')[-1].split('.')[0].replace('-', ' ')
            site.add_dir(name, caturl, 'List', img)

    tag_section = re.search(r'<div\b[^>]*\bclass=["\']?infovideo-cat\b[^>]*>(.*?)</div>', cathtml, flags)
    if tag_section:
        match = re.compile(
            r'<a\b[^>]*\bhref=["\']?([^"\'\s>]+)["\']?[^>]*>([^<]+)</a>',
            flags
        ).findall(tag_section.group(1))
        for caturl, name in match:
            site.add_dir('[tag] ' + name, caturl, 'List', '')
    utils.eod()


@site.register()
def Pornstars(url):
    cathtml = utils.getHtml(url)
    flags = re.IGNORECASE | re.DOTALL
    link_re = re.compile(r'<a\b[^>]*\bhref=["\']?([^"\'\s>]+)["\']?[^>]*>', flags)
    image_re = re.compile(r'<img\b[^>]*>', flags)
    src_re = re.compile(r'\bsrc=["\']?([^"\'\s>]+)', flags)
    alt_re = re.compile(r'\balt=["\']([^"\']+)["\']', flags)
    count_re = re.compile(r'\btitle=["\']?Videos["\']?[^>]*>\s*([\d,]+)', flags)

    for card in re.findall(r'<article\b[^>]*>(.*?)</article>', cathtml, flags):
        link = link_re.search(card)
        image = image_re.search(card)
        count = count_re.search(card)
        if not link or not image or not count:
            continue
        img = src_re.search(image.group(0))
        name = alt_re.search(image.group(0))
        if not img or not name:
            continue

        caturl = link.group(1)
        img = img.group(1)
        name = name.group(1)
        count = count.group(1)
        caturl = caturl.replace('/pornstar/', '/videos/')
        name = utils.cleantext(name) + '[COLOR hotpink] ({} videos)[/COLOR]'.format(count)
        site.add_dir(name, caturl, 'List', img)

    re_npurl = r'href=["\']?([^"\'\s>]+)["\']?\s*class=["\']?next["\']?[^>]*>Next'
    re_npnr = r'/page/(\d+)\D+class=["\']?next["\']?[^>]*>Next'
    utils.next_page(site, 'netfapx.Pornstars', cathtml, re_npurl, re_npnr, contextm='netfapx.GotoPage')
    utils.eod()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url = "{0}{1}".format(url, keyword.replace(' ', '%20'))
        List(url)


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")

    videohtml = utils.getHtml(url, site.url)
    match = re.compile(r'ajax_object\s*=\s*({[^}]+})', re.IGNORECASE | re.DOTALL).findall(videohtml)
    if match:
        match_data = json.loads(match[0])
        id = match_data.get('post_id')
        ajax_url = match_data.get('ajax_url')

        if id and ajax_url:
            videourl = utils.getHtml(ajax_url, site.url, data='action=get_download_url&idpost={}'.format(id))
            if videourl:
                vp.play_from_direct_link(videourl)
                return

    utils.notify('Oh Oh', 'No Videos found')
