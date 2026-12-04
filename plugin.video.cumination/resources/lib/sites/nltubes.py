"""
    Cumination
    Copyright (C) 2015 Whitecream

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
"""

import html
import re
import urllib.parse as urllib_parse
import xbmc
import xbmcgui
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('poldertube', '[COLOR hotpink]Poldertube.nl[/COLOR] [COLOR orange](Dutch)[/COLOR]', 'https://www.poldertube.nl/', 'poldertube.png', 'poldertube')
site2 = AdultSite('sextube', '[COLOR hotpink]Sextube.nl[/COLOR] [COLOR orange](Dutch)[/COLOR]', 'https://www.sextube.nl/', 'sextube.png', 'sextube')
site3 = AdultSite('12milf', '[COLOR hotpink]12Milf[/COLOR] [COLOR orange](Dutch)[/COLOR]', 'https://www.12milf.com/nl/', '12milf.png', '12milf')
site4 = AdultSite('porntubenl', '[COLOR hotpink]PornTube.nl[/COLOR] [COLOR orange](Dutch)[/COLOR]', 'https://www.porntube.nl/', 'porntubenl.png', 'porntubenl')


def getBaselink(url):
    if 'poldertube.nl' in url:
        siteurl = 'https://www.poldertube.nl/'
    elif 'sextube.nl' in url:
        siteurl = 'https://www.sextube.nl/'
    elif '12milf.com' in url:
        siteurl = 'https://www.12milf.com/nl/'
    elif 'porntube.nl' in url:
        siteurl = 'https://www.porntube.nl/'
    return siteurl


@site.register(default_mode=True)
@site2.register(default_mode=True)
@site3.register(default_mode=True)
@site4.register(default_mode=True)
def NLTUBES(url):
    siteurl = getBaselink(url)
    # if '12milf' not in siteurl:
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', siteurl + 'categorieen/page/1/', 'NLCAT', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', siteurl + '?s=', 'NLSEARCH', site.img_search)
    NLVIDEOLIST(url + '?filter=latest')


@site.register()
@site3.register()
def NLVIDEOLIST(url):
    siteurl = getBaselink(url)
    link = utils.getHtml(url, '', headers={'User-Agent': utils.USER_AGENT})

    if 'poldertube' in siteurl:
        match = re.compile(r'<article.+?href="([^"]+)"\s*title="([^"]+)".+?src="([^"]+).+?tion"\D*?([\d:]+)', re.DOTALL | re.IGNORECASE).findall(link)
        for surl, name, img, duration in match:
            img = 'https:' + img if img.startswith('//') else img
            surl = surl if surl.startswith('http') else siteurl + surl
            name = utils.cleantext(name)
            site.add_download_link(name, surl, 'NLPLAYVID', img, name, duration=duration)
        nextp = re.compile(r'''class="pagination.+?class="current".+?href=['"]([^"']+)''', re.DOTALL | re.IGNORECASE).search(link)
        if nextp:
            nextp = nextp.group(1)
            page_nr = re.findall(r'\d+', nextp)[-1]
            nextp = nextp if nextp.startswith('http') else siteurl + nextp
            site.add_dir('Next Page (' + page_nr + ')', nextp, 'NLVIDEOLIST', site.img_next)
    elif '12milf' in siteurl:
        # match = re.compile(r'<article data-video-id="video.+?href="([^"]+)".+?class="entry-header">\s.+?>([^"\']+)</span.+?src="([^"]+)".+?fa-clock-o"></i>([^<]+)<', re.DOTALL | re.IGNORECASE).findall(link)
        # for surl, name, img, duration in match:
            # site.add_download_link(name, surl, 'NLPLAYVID', img, name, duration=duration)
        delimiter = '<article data-video-id="video'
        re_videopage = 'href="([^"]+)"'
        re_name = r'class="entry-header">\s.+?>([^"\']+)</span'
        re_img = 'src="([^"]+)"'
        re_duration = 'fa-clock-o"></i>([^<]+)<'
        utils.videos_list(site, 'NLPLAYVID', link, delimiter, re_videopage, re_name, re_img, re_duration=re_duration)

        re_npurl = r'class="current".+?href="([^"]+)"'
        re_npnr = r'class="current".+?href=".+?/(\d+)/.+?"'
        re_lpnr = r'(?<=/page/)\d+(?=/[^"]*">Laatste<)'
        utils.next_page(site, 'NLVIDEOLIST', link, re_npurl, re_npnr, re_lpnr=re_lpnr, contextm='12milf.GotoPage')
    else:
        match = re.compile(r'data-post-id=.+?data-src="([^"]+)".+?href="([^"]+)"\s*title="([^"]+)".+?.+?tion"\D*?([\d:]+)', re.DOTALL | re.IGNORECASE).findall(link)
        for img, surl, name, duration in match:
            surl = surl if surl.startswith('http') else siteurl + surl
            name = utils.cleantext(name)
            site.add_download_link(name, surl, 'NLPLAYVID', img, name, duration=duration)
        nextp = re.compile(r'class="next page-link"\s*href="([^"]+)"', re.DOTALL | re.IGNORECASE).search(link)
        if nextp:
            nextp = nextp.group(1)
            page_nr = re.findall(r'\d+', nextp)[-1]
            nextp = nextp if nextp.startswith('http') else siteurl + nextp
            site.add_dir('Next Page (' + page_nr + ')', nextp, 'NLVIDEOLIST', site.img_next)
    utils.eod()

@site3.register()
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
@site3.register()
def NLPLAYVID(url, name, download=None):
    siteurl = getBaselink(url)
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    hdr = utils.base_hdrs
    hdr['Cookie'] = 'pageviews=1; postviews=1'
    hdr['Referer'] = url
    videopage = utils.getHtml(url + '?tm_tz_skip=1', siteurl, hdr)
    videourl = re.compile(r'contentURL"\s*content="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(videopage)
    if not videourl: return
    videourl = html.unescape(videourl[0])
    videourl += '|User-Agent={0}&Referer={1}'.format(utils.USER_AGENT, url)
    vp.play_from_direct_link(videourl)


@site.register()
def NLSEARCH(url, keyword=None):
    searchUrl = url
    if not keyword:
        site.search_dir(url, 'NLSEARCH')
    else:
        title = keyword.replace(' ', '+')
        searchUrl = searchUrl + title
        NLVIDEOLIST(searchUrl)


@site.register()
@site2.register()
@site3.register()
def NLCAT(url):
    siteurl = getBaselink(url)
    if 'poldertube.nl' in siteurl:
        link = utils.getHtml(url, '')
        tags = re.compile(r'<article.+?href="([^"]+).+?src="([^"]+).+?le">([^<]+)', re.DOTALL | re.IGNORECASE).findall(link)
        for caturl, catimg, catname in tags:
            catimg = catimg if catimg.startswith('http') else siteurl + catimg
            site.add_dir(catname, caturl, 'NLVIDEOLIST', catimg)
    elif '12milf' in siteurl:
        hdr = utils.base_hdrs
        hdr['Cookie'] = 'pageviews=1; postviews=1'
        try:
            videopage = utils.getHtml(url + '?tm_tz_skip=1', siteurl, hdr)
        except:
            return
        tags = re.compile(r'<article id="post-.+?href="([^"]+)"\s*title="([^"]+)".+?src="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(videopage)
        for caturl, catname, catimg in tags:
            catimg = catimg if catimg.startswith('http') else siteurl + catimg
            site.add_dir(catname, caturl, 'NLVIDEOLIST', catimg)

        container = re.compile(r'<nav class="pagination"(.+?)</nav>', re.DOTALL | re.IGNORECASE).findall(videopage)
        re_npurl = r'class="current".+?href="([^"]+/page/\d+/.+?)"'
        re_npnr = r'class="current".+?href=".+?/(\d+)/.+?"'
        re_lpnr = r'class="inactive">(\d+)</a></li>\s*</ul>'
        utils.next_page(site3, 'NLCAT', container[0], re_npurl, re_npnr, re_lpnr=re_lpnr)

    else:
        try:
            link = utils.getHtml(url, '')
        except:
            return
        tags = re.compile(r'class="video-block.+?href="([^"]+)"\s*title="([^"]+)".+?src="([^"]+)".+?video-datas">\s*(\d[^<]+)\svideos', re.DOTALL | re.IGNORECASE).findall(link)
        for caturl, catname, catimg, videos in tags:
            catname = catname.replace('sex films', '').replace('porn videos', '') + '[COLOR hotpink] ({})[/COLOR]'.format(videos)
            catimg = catimg if catimg.startswith('http') else siteurl + catimg
            site.add_dir(catname, caturl, 'NLVIDEOLIST', catimg)
        container = re.compile(r'<nav aria-label="Posts navigation(.+?)</nav>', re.DOTALL | re.IGNORECASE).findall(link)
        re_npurl = r'page-link\scurrent".+?href="([^"]+/page/\d+/)">'
        re_npnr = r'page-link\scurrent".+?href=".+?/(\d+)/.+?"'
        re_lpnr = r'class="page-link"[^>]*>(\d+)</a>\s*</li>\s*<li class="page-item "\s*>\s*<a class="next'
        utils.next_page(site2, 'NLCAT', container[0], re_npurl, re_npnr, re_lpnr=re_lpnr)
        
    utils.eod()
