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

    np = re.compile(r'class="pagination".+?"current">.+?href="([^"]+)"[^>]+>(\d+)<', re.DOTALL | re.IGNORECASE).search(listhtml)
    utils.kodilog('Next page: {0}'.format(np))

    if np:
        npage = np.group(1)
        npnr = np.group(2)
        site.add_dir('[COLOR hotpink]Next Page ({0})[/COLOR]'.format(npnr), npage, 'List', site.img_next)
    utils.eod()


@site.register()
def Playvid(url, name, download=None):
    utils.kodilog('Playvid: {0}'.format(url))
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    videourl = ''
    videopage = utils.getHtml(url, site.url)
    links = re.compile(r'<iframe src="([^"]+)').findall(videopage)
    utils.kodilog('Links found: {0}'.format(links))
    if links:
        smr_links = {link for link in links if vp.resolveurl.HostedMediaFile(link)}
        if smr_links:
            vp.play_from_link_list(smr_links)
        else:
            for link in links:
                if 'vidhost.pro' in link:
                    apiurl = 'https://vidhost.pro/api/stream'
                    filecode = re.search(r'vidhost.pro/e/([^?]+)', link).group(1)
                    apiresponse = utils.postHtml(apiurl, json_data={"filecode": filecode, "device": "web", "codecs": ["av1", "h265"]})
                    jdata = json.loads(apiresponse)
                    videourl = jdata.get('streaming_url')
                    if videourl:
                        vp.play_from_direct_link(videourl)


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        List(url + keyword.replace(' ', '+'))
