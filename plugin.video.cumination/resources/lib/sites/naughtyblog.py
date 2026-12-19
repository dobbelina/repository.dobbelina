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
import socket
from six.moves import urllib_parse
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('naughtyblog', '[COLOR hotpink]NaughtyBlog[/COLOR]  [COLOR red][Debrid only][/COLOR]', 'https://www.naughtyblog.st/', 'naughtyblog.png', 'naughtyblog')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Sites[/COLOR]', site.url + 'sites/?letter=', 'SitesABC', site.img_cat)
    site.add_dir('[COLOR hotpink]Popular pornstars[/COLOR]', site.url + 'popular-pornstars/', 'PornstarsAndSites', site.img_star)
    site.add_dir('[COLOR hotpink]Movies[/COLOR]', site.url + 'category/movies/', 'List', site.img_movies)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    List(site.url + 'category/clips/')
    utils.eod()


@site.register()
def List(url):
    try:
        listhtml = utils.getHtml(url, '')
    except socket.timeout:
        utils.notify(utils.i18n('oh_oh'), utils.i18n('slow_site'))
        utils.eod()
        return

    if not listhtml:
        utils.eod()
        return

    posts = re.compile(r'<(?:div|article)\s+id="post-', re.IGNORECASE).split(listhtml)[1:]
    if not posts:
        utils.eod()
        return

    tag_stripper = re.compile(r'<[^>]+>')
    section_cutoff = re.compile(r'<(?:nav|aside|footer)\b|<div[^>]+(?:wp-pagenavi|navigation|sidebar|pagination)', re.IGNORECASE)
    taxonomy_re = re.compile(r'/(?:category|tag|site|pornstar|author|page)/|#(?:respond|comments)', re.IGNORECASE)
    link_title_re = re.compile(r'<a\b[^>]*?href="([^"]+)"[^>]*?title="([^"]+)"|<a\b[^>]*?title="([^"]+)"[^>]*?href="([^"]+)"', re.DOTALL | re.IGNORECASE)
    heading_link_re = re.compile(r'<h[1-6][^>]*>\s*<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)
    any_link_re = re.compile(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)
    img_tag_re = re.compile(r'<img\b([^>]*)>', re.DOTALL | re.IGNORECASE)
    img_src_res = [
        re.compile(r'data-lazy-src="([^"]+)"', re.IGNORECASE),
        re.compile(r'data-src="([^"]+)"', re.IGNORECASE),
        re.compile(r'src="([^"]+)"', re.IGNORECASE),
    ]
    img_alt_re = re.compile(r'alt="([^"]+)"', re.IGNORECASE)
    strong_re = re.compile(r'<strong>(.*?)</strong>', re.DOTALL | re.IGNORECASE)
    em_re = re.compile(r'<em>(.*?)</em>', re.DOTALL | re.IGNORECASE)
    plot_re = re.compile(r'<p\b[^>]*>(.*?)</p>', re.DOTALL | re.IGNORECASE)

    for post in posts:
        if '>' not in post:
            continue
        tags, body = post.split('>', 1)
        if any(tag in tags.lower() for tag in ['siterip', 'onlyfans-leak']):
            continue

        body = section_cutoff.split(body, 1)[0]

        videopage = ''
        name = ''
        for m in link_title_re.finditer(body):
            candidate_url, candidate_name = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
            if not taxonomy_re.search(candidate_url):
                videopage, name = candidate_url, candidate_name
                break

        if not videopage:
            for pattern in (heading_link_re, any_link_re):
                for m in pattern.finditer(body):
                    candidate_url = m.group(1)
                    if not taxonomy_re.search(candidate_url):
                        videopage = candidate_url
                        name = tag_stripper.sub('', m.group(2)).strip()
                        break
                if videopage:
                    break

        if not videopage:
            continue

        if videopage.startswith('/'):
            videopage = site.url + videopage[1:]

        img = ''
        img_alt = ''
        img_m = img_tag_re.search(body)
        if img_m:
            img_attrs = img_m.group(1)
            for src_re in img_src_res:
                src_m = src_re.search(img_attrs)
                if src_m and not src_m.group(1).startswith('data:'):
                    img = src_m.group(1)
                    break
            if img.startswith('//'):
                img = 'https:' + img
            elif img.startswith('/'):
                img = site.url + img[1:]

            alt_m = img_alt_re.search(img_attrs)
            if alt_m:
                img_alt = alt_m.group(1)

        title_m = strong_re.search(body)
        release_m = em_re.search(body)
        plot_m = plot_re.search(body)

        title = tag_stripper.sub('', title_m.group(1)).strip() if title_m else ''
        release = tag_stripper.sub('', release_m.group(1)).strip() if release_m else ''
        plot_text = tag_stripper.sub('', plot_m.group(1)).strip() if plot_m else ''

        if not name:
            name = title or img_alt or videopage.rstrip('/').split('/')[-1]

        name = utils.cleantext(name)
        plot = "{}\n{}\n{}".format(
            utils.cleantext(title),
            utils.cleantext(release),
            utils.cleantext(plot_text)
        ).strip()

        contextmenu = []
        contexturl = (utils.addon_sys + "?mode=naughtyblog.Lookupinfo&url=" + urllib_parse.quote_plus(videopage))
        contextmenu.append(('[COLOR deeppink]Lookup info[/COLOR]', 'RunPlugin(' + contexturl + ')'))

        site.add_download_link(name, videopage, 'Playvid', img, plot, contextm=contextmenu)

    np = (
        re.compile(r'<a\b[^>]*?(?:aria-label="Next Page"[^>]*?href="([^"]+)"|href="([^"]+)"[^>]*?aria-label="Next Page")', re.DOTALL | re.IGNORECASE).search(listhtml)
        or re.compile(r'<a\b[^>]*?(?:class="[^"]*\bnext\b[^"]*"[^>]*?href="([^"]+)"|href="([^"]+)"[^>]*?class="[^"]*\bnext\b[^"]*")', re.DOTALL | re.IGNORECASE).search(listhtml)
    )
    if np:
        next_url = np.group(1) or np.group(2)
        if next_url.startswith('/'):
            next_url = site.url + next_url[1:]
        page_match = re.compile(r'/page/(\d+)|[?&]paged=(\d+)').search(next_url)
        page_number = (page_match.group(1) or page_match.group(2)) if page_match else next_url.split('/')[-2]
        site.add_dir('Next Page (' + page_number + ')', next_url, 'List', site.img_next)
    utils.eod()


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    sitehtml = utils.getHtml(url, site.url)
    downloads = re.compile('id="download">(.*?)</div>', re.DOTALL | re.IGNORECASE).findall(sitehtml)[0]
    sources = re.compile(r'href="([^"]+)"\s+?title="([^\s]+)\s', re.DOTALL | re.IGNORECASE).findall(downloads)
    links = {}
    for link, hoster in sources:
        if utils.addon.getSetting('filter_hosters'):
            bypasslist = utils.addon.getSetting('filter_hosters').split(';')
            if any(x.lower() in link.lower() for x in bypasslist):
                continue
        if vp.resolveurl.HostedMediaFile(link).valid_url():
            linkparts = link.split('/')
            # quality = linkparts[-3] if link.endswith('.html') else linkparts[-2]
            hoster = "{0} {1}".format(hoster, linkparts[-1])
            links[hoster] = link
    videourl = utils.selector('Select link', links)
    if not videourl:
        vp.progress.close()
        return
    vp.play_from_link_to_resolve(videourl)


@site.register()
def Search(url, keyword=None):
    searchUrl = url
    if not keyword:
        site.search_dir(searchUrl, 'Search')
    else:
        cleaned_keyword = re.compile(r'\s+[-–—|/]+\s+').sub(' ', keyword).strip()
        title = urllib_parse.quote_plus(cleaned_keyword)
        searchUrl = searchUrl + title
        List(searchUrl)


@site.register()
def Categories(url):
    listhtml = utils.getHtml(url)
    match = re.compile('href="([^"]+)"[^>]+>([^<]+)<span class="pocetvideicat">([^<]+)<', re.DOTALL | re.IGNORECASE).findall(listhtml)
    for catpage, name, videos in match:
        name = utils.cleantext(name.strip())
        name = "{0} - {1} videos".format(name, videos.strip())
        site.add_dir(name, catpage, 'List', '')
    utils.eod()


@site.register()
def SitesABC(url):
    letters = ['#', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z']
    for letter in letters:
        sitepage = '{}{}'.format(url, letter.lower() if letter != '#' else '0')
        site.add_dir(letter, sitepage, 'PornstarsAndSites', '')
    utils.eod()


@site.register()
def PornstarsAndSites(url):
    listhtml = utils.getHtml(url)
    match = re.compile(r'<li>\s*<a\b[^>]*?href="([^"]+)"[^>]*>([^<]+)<span[^>]*>([^<]+)<', re.DOTALL | re.IGNORECASE).findall(listhtml)
    for listpage, name, videos in match:
        name = utils.cleantext(name.strip())
        name = "{0} - {1} videos".format(name, videos.strip())
        if listpage.startswith('/'):
            listpage = site.url + listpage[1:]
        site.add_dir(name, listpage, 'List', '')
    np = re.compile('class="next page-numbers" href="([^"]+)">Next', re.DOTALL | re.IGNORECASE).search(listhtml)
    if np:
        page_number = np.group(1).split('/')[-2]
        site.add_dir('Next Page (' + page_number + ')', np.group(1), 'PornstarsAndSites', site.img_next)
    utils.eod()


@site.register()
def Lookupinfo(url):
    lookup_list = [
        ("Cat", r'/((?:category|tag)/[^"]+)"\s*?rel="(?:category )*?tag">([^<]+)<', ''),
        ("Site", r'(site/[^"]+)"\s*?rel="tag">([^<]+)', ''),
        ("Model", r'/(pornstar/[^"]+)"\s*?rel="tag">([^<]+)<', '')
    ]

    lookupinfo = utils.LookupInfo(site.url, url, 'naughtyblog.List', lookup_list)
    lookupinfo.getinfo()