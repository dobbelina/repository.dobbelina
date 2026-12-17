# -*- coding: utf-8 -*-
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

import re
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('hypnotube', '[COLOR hotpink]HypnoTube[/COLOR]', 'https://hypnotube.com/', 'hypnotube.webp', 'hypnotube')

addon = utils.addon

# Item markup (server side):
#   <div class="item-inner-col inner-col">
#     <a href="https://hypnotube.com/video/<slug>-<id>.html" title="<title>">
#       <span class="image"><img ... src="<thumb>"><span class="time">08:31</span> ...
# NOTE: no inline style attributes exist in the raw HTML; those are injected
# client side, so "time">" is the correct terminator for the duration capture.
ITEM_RE = re.compile(r'class="item-inner-col.+?href="https://hypnotube.com/video/([^"]+)"\s+title="([^"]+)".+?src="([^"]+)"\s.+?time">(.+?)<', re.DOTALL | re.IGNORECASE)

# Pagination: the anchor is now double quoted and carries extra attributes,
# and the head also exposes <link rel="next" href="...">.
#   <a rel="next" title="Next" aria-label="Next" href="/search/hairy/page2.html" class="next">
NEXT_RE = re.compile(r'<(?:link|a)[^>]+rel=["\']next["\'][^>]*>', re.IGNORECASE)
HREF_RE = re.compile(r'href=["\']([^"\']+)["\']', re.IGNORECASE)

ERROR_MARKERS = ('class="notification error"', 'Search expired', 'Search error')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Trending[/COLOR]', site.url + 'most-viewed/month/', 'List', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/', 'Search', site.img_search)
    List(site.url + 'videos/page1.html')


def absolute(target, baseurl=''):
    target = target.replace('&amp;', '&')
    if target.startswith('http'):
        return target
    if target.startswith('/'):
        return site.url.rstrip('/') + target
    if baseurl:
        return baseurl.rsplit('/', 1)[0] + '/' + target
    return site.url.rstrip('/') + '/' + target


def Parse(listhtml, baseurl=''):
    match = ITEM_RE.findall(listhtml)
    for videopage, name, img, duration in match:
        name = utils.cleantext(name)

        site.add_download_link(name + u' [COLOR yellow]({})[/COLOR]'.format(duration), site.url + "video/" + videopage, 'Playvid', img, name)

    nxt = NEXT_RE.search(listhtml)
    if nxt:
        href = HREF_RE.search(nxt.group(0))
        if href:
            nexturl = absolute(href.group(1), baseurl)
            page = re.search(r'page(\d+)', nexturl)
            site.add_dir('Next Page... ({0})'.format(page.group(1) if page else ''), nexturl, 'List', site.img_next)
    utils.eod()


@site.register()
def List(url):
    Parse(utils.getHtml(url), url)


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
        return

    # /search/<keyword>/ is NOT a fetchable endpoint. It is the landing page of
    # a form submission: for a cold/expired session the server answers HTTP 200
    # with "<div class="notification error">Search error, please use the search
    # box at the top of the page.</div>" and no items, which is why a plain
    # utils.getHtml(site.url + 'search/<kw>/') always returned an empty folder.
    #
    # The site's own JS does:
    #     document.forms.mainSearchForm.submit()   // POST q + type -> /search
    # so we prime a session with a normal GET, then POST the same fields using
    # the shared cookie jar that utils keeps (cj + HTTPCookieProcessor).
    utils.getHtml(site.url)
    listhtml = utils.postHtml(site.url + 'search', form_data={'q': keyword, 'type': ''}, headers={'Referer': site.url})

    for marker in ERROR_MARKERS:
        if marker in listhtml:
            utils.notify('Hypnotube', 'Search was rejected by the site, please try again.')
            utils.eod()
            return

    Parse(listhtml, site.url + 'search/' + keyword.replace(' ', '+') + '/')


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.play_from_site_link(url, url)
