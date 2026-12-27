"""
    Cumination
    Copyright (C) 2026 Team Cumination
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

import base64
import hashlib
import hmac
import json
import re
import time
from six.moves import urllib_parse
import xbmc
import xbmcgui
from resources.lib import utils
from resources.lib.adultsite import AdultSite
from resources.lib.jscrypto import pyaes


site = AdultSite('classicadultcinema', '[COLOR hotpink]ClassicAdultCinema[/COLOR]', 'https://classicadultcinema.com/', 'https://classicadultcinema.com/img/logo.png', 'classicadultcinema')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'all-catalog?q={}', 'Search', site.img_search)
    List(site.url + 'videos/latest')
    utils.eod()


@site.register()
def List(url):
    listhtml = utils.getHtml(url)
    delimiter = r'<div class="video-card">'
    re_videopage = r'<a href="([^"]+)" class="video-thumb"'
    re_name = r'class="video-title">([^<]+)<'
    re_img = r'<img src="([^"]+)"'
    re_duration = r'class="video-duration">([^<]+)<'

    contextm = [
        ('[COLOR deeppink]Lookup info[/COLOR]', 'RunPlugin({}?mode=classicadultcinema.Lookupinfo&url=)'.format(utils.addon_sys)),
        ('[COLOR deeppink]Related videos[/COLOR]', 'RunPlugin({}?mode=classicadultcinema.Related&url=)'.format(utils.addon_sys))
    ]
    utils.videos_list(site, 'classicadultcinema.Playvid', listhtml, delimiter, re_videopage, re_name, re_img, re_duration=re_duration, contextm=contextm)
    re_npurl = r'aria-label="Pagination">.+?aria-current="page">.+?<a href="([^"]+)" class="page-link'
    re_npnr = r'aria-label="Pagination">.+?aria-current="page">.+?<a href="[^"]+" class="page-link\s*">(\d+)</a>'
    re_lpnr = r'page=(\d+)[^"]*" class="page-link\s*">Last<'
    utils.next_page(site, 'classicadultcinema.List', listhtml, re_npurl, re_npnr, re_lpnr, baseurl=url.split('?')[0], contextm='classicadultcinema.GotoPage')
    utils.eod()


@site.register()
def GotoPage(list_mode, url, np, lp):
    dialog = xbmcgui.Dialog()
    pg = dialog.numeric(0, 'Enter Page number')
    if pg:
        if lp and int(lp) > 0 and int(pg) > int(lp):
            utils.notify(msg='Out of range!')
            return
        url = url.replace('page={}'.format(np), 'page={}'.format(pg))
        contexturl = utils.addon_sys + '?mode=' + str(list_mode) + '&url=' + urllib_parse.quote_plus(url)
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, '[CR]Loading video page[CR]')
    videohtml = utils.getHtml(url, site.url)
    embed_url = ''

    match = re.search(r'data-vpe="([^"]+)"', videohtml, re.IGNORECASE)
    if match:
        try:
            reversed_value = match.group(1)[::-1]
            reversed_value += '=' * (-len(reversed_value) % 4)
            embed_url = base64.b64decode(reversed_value).decode('utf-8')
        except Exception:
            embed_url = ''

    if not embed_url:
        match = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', videohtml, re.IGNORECASE | re.DOTALL)
        if match:
            embed_url = match.group(1)

    if not embed_url:
        match = re.search(r'<meta[^>]+property=["\']og:video["\'][^>]+content=["\']([^"\']+)["\']', videohtml, re.IGNORECASE)
        if match:
            embed_url = match.group(1)

    if not embed_url:
        match = re.search(r'"embedUrl"\s*:\s*"([^"]+)"', videohtml, re.IGNORECASE)
        if match:
            embed_url = match.group(1)

    if embed_url:
        embed_url = utils.fix_url(embed_url, url)
        embedhtml = utils.getHtml(embed_url, url)
        params_match = re.search(r"const _p = .*?\)\('([^']+)'\);", embedhtml, re.DOTALL)
        token = ''
        client_seed = ''

        if params_match:
            encoded = params_match.group(1).replace('-', '+').replace('_', '/')
            encoded += '=' * (-len(encoded) % 4)
            raw = base64.b64decode(encoded)
            mask = raw[:12]
            ciphertext = raw[12:]
            plaintext = bytes(value ^ mask[index % 12] for index, value in enumerate(ciphertext))
            params = json.loads(plaintext.decode('utf-8'))
            token = params.get('t', '')
            client_seed = params.get('s', '')
        else:
            token_match = re.search(r"(?:const|let|var) _t\s*=\s*['\"]([^'\"]+)['\"]", embedhtml)
            if token_match:
                token = token_match.group(1)

        response = None
        if token:
            metadata_url = urllib_parse.urljoin(embed_url, '/api/player/meta')
            if params_match:
                metadata_headers = {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                }
                ts = str(int(time.time()))
                metadata_headers['X-GDP-TS'] = ts
                metadata_headers['X-GDP-Proof'] = hmac.new(
                    client_seed.encode('utf-8'),
                    'gdp-meta:{}|{}|1'.format(token, ts).encode('utf-8'),
                    hashlib.sha256
                ).hexdigest()
                payload = json.dumps({'token': token, 'direct': 1})
                response_text = utils.getHtml(metadata_url, embed_url, headers=metadata_headers, data=payload)
            else:
                response_text = utils.getHtml(metadata_url + '?token=' + token, embed_url)
            if response_text:
                try:
                    response = json.loads(response_text)
                except Exception:
                    response = None

        metadata = {}
        if response:
            encrypted = base64.b64decode(response['meta'])
            decrypt_key = response.get('_dk', '')
            if not decrypt_key and response.get('_bk') and client_seed:
                masked = base64.urlsafe_b64decode(response['_bk'] + '=' * (-len(response['_bk']) % 4))
                media_key = bytearray(len(masked))
                for block in range((len(masked) + 31) // 32):
                    offset = block * 32
                    pad = hmac.new(
                        client_seed.encode('utf-8'),
                        'gdp-blind:{}:{}'.format(block, token).encode('utf-8'),
                        hashlib.sha256
                    ).digest()
                    for index in range(min(32, len(masked) - offset)):
                        media_key[offset + index] = masked[offset + index] ^ pad[index]
                media_key = media_key.decode('utf-8')
                decrypt_key = hmac.new(
                    client_seed.encode('utf-8'),
                    'gdp-wrap:{}:{}'.format(media_key, token).encode('utf-8'),
                    hashlib.sha256
                ).hexdigest()

            if decrypt_key:
                key = hashlib.sha256(decrypt_key.encode('utf-8')).digest()
                decrypted = pyaes.new(key, pyaes.MODE_CBC, encrypted[:16]).decrypt(encrypted[16:])
                padding = decrypted[-1]
                metadata = json.loads(decrypted[:-padding].decode('utf-8'))

        quality = metadata.get('defaultQuality')
        if not quality:
            qualities = metadata.get('qualities') or []
            if qualities:
                quality = qualities[0].get('label') if isinstance(qualities[0], dict) else qualities[0]
        stream_url = metadata.get('cfStreamFallbacks', {}).get(quality, [])
        if not stream_url:
            stream_url = metadata.get('cfStreamUrls', {}).get(quality) or metadata.get('cfStreamUrl')
        if not stream_url:
            stream_url = metadata.get('streamUrl')
        if isinstance(stream_url, list):
            stream_url = stream_url[0] if stream_url else ''
        if stream_url:
            stream_url += '|User-Agent={}&Referer={}'.format(utils.USER_AGENT, embed_url)
            vp.play_from_direct_link(stream_url)
        else:
            vp.play_from_link_to_resolve(embed_url)


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        query = urllib_parse.quote_plus(keyword)
        List(url.format(query))


@site.register()
def Categories(url):
    cathtml = utils.getHtml(url)
    match = re.compile(r'<a href="([^"]+)" class="category-card".+?<img src="([^"]+)".+?<h3>([^<]+)</h3>', re.IGNORECASE | re.DOTALL).findall(cathtml)
    for caturl, img, name in match:
        site.add_dir(utils.cleantext(name), utils.fix_url(caturl, site.url), 'List', img)
    utils.next_page(site, 'classicadultcinema.Categories', cathtml, r'<link rel="next" href="([^"]+)"', r'[?&]page=(\d+)', contextm='classicadultcinema.GotoPage')
    utils.eod()


@site.register()
def Lookupinfo(url):
    lookup_list = [
        ('Category', r'href="/(categories/[^"]+)">([^<]+)<', ''),
        ('Model', r'href="/(models/[^"]+)">([^<]+)<', ''),
        ('Tag', r'href="/(tags/[^"]+)" class="tag">([^<]+)<', ''),
        ('Studio', r'href="/(studio/[^"]+)">([^<]+)<', '')
    ]
    lookupinfo = utils.LookupInfo(site.url, url, 'classicadultcinema.List', lookup_list)
    lookupinfo.getinfo()


@site.register()
def Related(url):
    contexturl = (utils.addon_sys + "?mode=" + str('classicadultcinema.List') + "&url=" + urllib_parse.quote_plus(url))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')
