'''
    Cumination
    Copyright (C) 2016 Whitecream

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
import hashlib
import xbmcgui
import xbmcplugin
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('absoluporn', '[COLOR hotpink]AbsoluPorn[/COLOR]', "http://www.absoluporn.com/en", "absoluporn.gif", 'absoluporn')

sort_by = [('Newest', '{0}/wall-date-1.html'.format(site.url)),
           ('Top Rated', '{0}/wall-note-1.html'.format(site.url)),
           ('Most Viewed', '{0}/wall-main-1.html'.format(site.url)),
           ('Longest', '{0}/wall-time-1.html'.format(site.url))
           ]


def get_sort_index():
    try:
        index = int(utils.addon.getSetting('sortwxf') or '0')
        return index if 0 <= index < len(sort_by) else 0
    except ValueError:
        return 0


@site.register(default_mode=True)
def Main():
    site.show_about()
    index = get_sort_index()
    label, url_template = sort_by[index]
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url, 'Cat', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', '{0}/search-'.format(site.url), 'Search', site.img_search)
    site.add_dir(
        '[COLOR hotpink]Sort: [/COLOR][B][COLOR FFFFFF00]{}[/COLOR][/B]'.format(label),
        url_template,
        '{}.Sort'.format(site.name),
        site.img_filters,
        Folder=False
    )
    List(url_template.format(site.url))
    utils.eod()


@site.register()
def List(url):
    listhtml = utils.getHtml(url, headers=utils.base_hdrs.copy())
    match = re.compile('thumb-main-titre"><a href="..([^"]+)".*?title="([^"]+)".*?src="([^"]+)".*?<div class="thumb-info">(.*?)time">([^<]+)<', re.DOTALL | re.IGNORECASE).findall(listhtml)
    for videourl, name, img, hd, duration in match:
        name = utils.cleantext(name)
        if 'hd' in hd:
            hd = 'FULLHD' if 'full' in hd else 'HD'
        else:
            hd = ''
        videopage = site.url[:-3] + videourl
        videopage = videopage.replace(" ", "%20")
        site.add_download_link(name, videopage, 'Playvid', img, name, duration=duration, quality=hd)

    nextp = re.compile(r'<span class="text16">\d+</span> <a href="..([^"]+)"').search(listhtml)
    if nextp:
        npnr = re.search(r'.*?/en/.+-(\d+)\.html', nextp.group(1)).group(1)
        nextp = nextp.group(1).replace(" ", "%20")
        site.add_dir('[COLOR hotpink]Next Page ({})[/COLOR]'.format(npnr), site.url[:-3] + nextp, 'List', site.img_next)

    utils.eod()


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    videopage = utils.getHtml(url, '')
    r = re.search(r'<source\b[^>]*\ssrc=["\']([^"\']+)', videopage, re.DOTALL | re.IGNORECASE)
    if r:
        videourl = r.group(1)
    else:
        servervideo = re.search(r"servervideo = '([^']+)'", videopage, re.DOTALL | re.IGNORECASE)
        vpath = re.search(r"path = '([^']+)'", videopage, re.DOTALL | re.IGNORECASE)
        repp_match = re.search(r"repp = (codage\()*'([^']+)'", videopage, re.DOTALL | re.IGNORECASE)
        filee = re.search(r"filee = '([^']+)'", videopage, re.DOTALL | re.IGNORECASE)
        if not (servervideo and vpath and repp_match and filee):
            vp.progress.close()
            utils.kodilog('absoluporn: video source not found for {0}'.format(url))
            return
        coda, repp = repp_match.groups()
        if coda:
            repp = hashlib.md5(repp.encode('utf-8')).hexdigest()
        videourl = servervideo.group(1) + vpath.group(1) + repp + filee.group(1)
    vp.play_from_direct_link(videourl)


@site.register()
def Cat(url):
    cathtml = utils.getHtml(url, '')
    catsec = re.findall('categorie">(.+?)All', cathtml, re.DOTALL)[0]
    match = re.compile(r'li>.+?href="..([^"]+)[^>]+>([^<]+).+?">([^<]+)').findall(catsec)
    for caturl, name, items in match:
        catpage = site.url[:-3] + caturl
        name += " [COLOR deeppink]" + items + "[/COLOR]"
        site.add_dir(name, catpage, 'List', '', '')
    xbmcplugin.addSortMethod(utils.addon_handle, xbmcplugin.SORT_METHOD_TITLE)
    utils.eod()


@site.register()
def Search(url, keyword=None):
    searchUrl = url
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        title = keyword.replace(' ', '%20')
        searchUrl = searchUrl + title + '-1.html'
        List(searchUrl)


@site.register()
def Sort(url):
    labels = [label for label, _ in sort_by]
    current = get_sort_index()

    selection = xbmcgui.Dialog().select(
        'Select',
        labels,
        preselect=current
    )

    if selection < 0:
        return

    if selection != current:
        utils.addon.setSetting('sortwxf', str(selection))
        utils.refresh()
