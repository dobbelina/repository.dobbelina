'''
    Cumination Site Plugin
    Copyright (C) 2020 Team Cumination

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

import json
import re
from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('aagmaalpro', '[COLOR hotpink]Aag Maal Tech[/COLOR]', 'https://aagmaal.tech/', 'https://aagmaal.tech/wp-content/uploads/2024/02/aagmaal.techlogo.png', 'aagmaalpro')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    List(site.url)
    utils.eod()


@site.register()
def List(url):
    listhtml = utils.getHtml(url, site.url)
    match = re.compile(r'data-post-id="\d+">\s*<a\s*href="([^"]+)"\s*title="([^"]+)".+?src\s*="([^"]+(?:\.jpg|\.webp))"(.+?)fa-clock-o"></i>([^<]+)<', re.DOTALL | re.IGNORECASE).findall(listhtml)

    for videopage, name, img, hd, duration in match:
        name = utils.cleantext(name)
        hd = "HD" if 'class="hd-video">HD<' in hd else ""
        site.add_download_link(name, videopage, 'Playvid', img, name, duration=duration, quality=hd)

    np = re.search(r'<link[^>]+rel=["\']next["\'][^>]+href=["\']([^"\']+)', listhtml, re.IGNORECASE)
    if not np:
        np = re.search(r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\']next["\']', listhtml, re.IGNORECASE)
    if not np:
        pagination = re.search(r'<div\s+class=["\']pagination["\'][^>]*>(.+?)</div>', listhtml, re.IGNORECASE | re.DOTALL)
        if pagination:
            np = re.search(r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>\s*Next\s*</a>', pagination.group(1), re.IGNORECASE)

    if np:
        npage = utils.fix_url(np.group(1), site.url).replace('&amp;', '&')
        npnr = re.search(r'/page/(\d+)/', npage)
        if npnr:
            npnr = npnr.group(1)
        else:
            current = re.search(r'class=["\']current["\'][^>]*>\s*(\d+)', listhtml, re.IGNORECASE)
            npnr = str(int(current.group(1)) + 1) if current else ''
        last = re.search(r'<a\s+[^>]*href=["\'][^"\']*/page/(\d+)/["\'][^>]*>\s*Last\s*</a>', listhtml, re.IGNORECASE)
        label = 'Next Page ({0}'.format(npnr) if npnr else 'Next Page'
        if last:
            label = '{0}/{1})'.format(label, last.group(1))
        elif npnr:
            label = '{0})'.format(label)
        site.add_dir('[COLOR hotpink]{0}[/COLOR]'.format(label), npage, 'List', site.img_next)
    utils.eod()


@site.register()
def Playvid(url, name, download=None):
    utils.kodilog('Playvid: {0}'.format(url))
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    videopage = utils.getHtml(url, site.url)

    links = []
    for iframe in re.findall(r'<iframe\b[^>]*>', videopage, re.DOTALL | re.IGNORECASE):
        for attr in ('src', 'data-dvs-lazy-src', 'data-src', 'data-lazy-src'):
            match = re.search(r'\b{}=["\']([^"\']+)'.format(attr), iframe, re.IGNORECASE)
            if match:
                link = match.group(1).replace('&amp;', '&')
                if link.startswith('//'):
                    link = 'https:' + link
                elif link.startswith('/'):
                    link = utils.fix_url(link, site.url)
                if link not in links:
                    links.append(link)

    for iframe in re.findall(r'<template\b[^>]*>(.*?)</template>', videopage, re.DOTALL | re.IGNORECASE):
        for match in re.findall(r'<iframe\b[^>]*\bsrc=["\']([^"\']+)', iframe, re.IGNORECASE):
            link = match.replace('&amp;', '&')
            if link.startswith('//'):
                link = 'https:' + link
            elif link.startswith('/'):
                link = utils.fix_url(link, site.url)
            if link not in links:
                links.append(link)

    utils.kodilog('Links found: {0}'.format(links))
    if links:
        smr_links = {link for link in links if vp.resolveurl.HostedMediaFile(link)}
        if smr_links:
            vp.play_from_link_list(smr_links)
        else:
            for link in links:
                if 'vidhost.pro' in link:
                    filecode_match = re.search(r'/e/([^/?#]+)', link)
                    if not filecode_match:
                        continue
                    filecode = filecode_match.group(1)
                    origin = re.match(r'^https?://[^/]+', link).group(0)
                    headers = {'Referer': link, 'Origin': origin}
                    utils.getHtml(link, url, headers=headers)
                    apiresponse = utils.postHtml(
                        origin + '/api/stream',
                        headers=headers,
                        json_data={"filecode": filecode, "device": "web", "codecs": ["av1", "h265"]}
                    )
                    try:
                        jdata = json.loads(apiresponse)
                    except (TypeError, ValueError):
                        jdata = {}
                    videourl = jdata.get('streaming_url')
                    if videourl:
                        vp.play_from_direct_link(videourl)
                        return
                elif vp.resolveurl.HostedMediaFile(link):
                    vp.play_from_link_to_resolve(link)
                    return

    direct = re.search(
        r'(?:"|\\\'|=)(https?(?:\\?/){2}[^"\'\s,}\]]+\.(?:m3u8|mp4)[^"\'\s,}\]]*)',
        videopage,
        re.IGNORECASE
    )
    if direct:
        vp.play_from_direct_link(direct.group(1).replace('\\/', '/').replace('&amp;', '&'))
        return

    vp.progress.close()
    utils.notify(name, utils.i18n('not_found'))


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        List(url + keyword.replace(' ', '+'))
