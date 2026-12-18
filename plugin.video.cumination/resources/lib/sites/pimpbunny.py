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

import json
import re

from six.moves import urllib_error, urllib_parse, urllib_request
from resources.lib import utils
from resources.lib.adultsite import AdultSite
from resources.lib.decrypters.kvsplayer import kvs_decode

try:
    from urllib.parse import urljoin
except ImportError:
    from urlparse import urljoin


site = AdultSite('pimpbunny', '[COLOR hotpink]PimpBunny[/COLOR]', 'https://pimpbunny.com/', 'pimpbunny.png', 'pimpbunny')
addon = utils.addon


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]OnlyFans Creators[/COLOR]', site.url + 'onlyfans-creators/', 'Creators', site.img_cat)
    site.add_dir('[COLOR hotpink]Models[/COLOR]', site.url + 'models/', 'Models', site.img_models)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/', 'Search', site.img_search)

    List(site.url + 'videos/')


def _fetch_html(url, referer='', no_cache=False):
    if no_cache:
        html = utils._getHtml(url, referer) if referer else utils._getHtml(url)
    else:
        html = utils.getHtml(url, referer) if referer else utils.getHtml(url)
    if html and ('Establishing a secure connection' in html or '/.bunny-shield/' in html):
        if addon.getSetting('fs_enable') == 'true':
            html = utils.flaresolve(url, referer or site.url, bunny=True)
        else:
            utils.notify('PimpBunny', 'Enable FlareSolverr in Cumination settings.')
            return ''
    return html


def _unescape_html(text):
    if utils.PY3:
        import html as _html
        return _html.unescape(text)
    from six.moves import html_parser
    return html_parser.HTMLParser().unescape(text)


def _format_img(img):
    if not img:
        return ''
    img = img.replace('&amp;', '&')
    img = re.sub(r'\?format=avif[^"\']*', '', img)
    img = urljoin(site.url, img).replace(' ', '%20')
    identity = utils._cf_get_identity('pimpbunny.com')
    ua = identity.get('user_agent') or utils.USER_AGENT
    seen = set()
    cookies = []
    for c in utils._cf_cookies_for_url(img):
        if c.name not in seen and (c.name == 'PHPSESSID' or c.name.startswith('bunny_shield')):
            seen.add(c.name)
            cookies.append('%s=%s' % (c.name, c.value))
    hdr = '|Referer=' + urllib_parse.quote(site.url, safe=':/') + '&User-Agent=' + urllib_parse.quote(ua)
    if cookies:
        hdr += '&Cookie=' + urllib_parse.quote('; '.join(cookies))
    return img + hdr


def _add_next_page(html, mode):
    next_m = re.search(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*aria-label=["\']Next page["\']', html, re.IGNORECASE)
    if not next_m:
        next_m = re.search(r'<a\b[^>]*aria-label=["\']Next page["\'][^>]*href=["\']([^"\']+)["\']', html, re.IGNORECASE)
    if next_m:
        nplink = urljoin(site.url, next_m.group(1).replace('&amp;', '&'))
        np_num = re.search(r'/(\d+)/?(?:\?|$)', nplink)
        lp_nums = re.findall(r'aria-label=["\']Go to page (\d+)["\']', html, re.IGNORECASE)
        if np_num and lp_nums:
            site.add_dir('Next Page... ({0} of {1})'.format(np_num.group(1), lp_nums[-1]), nplink, mode, site.img_next)
        elif np_num:
            site.add_dir('Next Page... ({0})'.format(np_num.group(1)), nplink, mode, site.img_next)
        else:
            site.add_dir('Next Page...', nplink, mode, site.img_next)
        return True
    return False


@site.register()
def List(url):
    listhtml = _fetch_html(url)
    if not listhtml:
        utils.notify('PimpBunny', 'Empty response from site.')
        utils.eod()
        return

    cards = re.findall(r'<a\b[^>]*b6m-video[^>]*>.*?</a>', listhtml, re.DOTALL | re.IGNORECASE)
    if not cards:
        utils.notify('PimpBunny', 'No videos found.')
        utils.eod()
        return

    added = 0
    for card in cards:
        href_m = re.search(r'href=["\']([^"\']+)["\']', card, re.IGNORECASE)
        if not href_m:
            continue
        videopage = urljoin(site.url, href_m.group(1).replace('&amp;', '&'))

        img_m = re.search(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', card, re.IGNORECASE)
        img = _format_img(img_m.group(1)) if img_m else ''

        name_m = re.search(r'\balt=["\']([^"\']+)["\']', card, re.IGNORECASE)
        if not name_m:
            name_m = re.search(r'\btitle=["\']([^"\']+)["\']', card, re.IGNORECASE)
        if not name_m:
            continue
        name = utils.cleantext(name_m.group(1))

        dur_m = re.search(r'class=["\'][^"\']*duration[^"\']*["\'][^>]*>([^<]+)<', card, re.IGNORECASE)
        duration = dur_m.group(1).strip() if dur_m else ''

        site.add_download_link(name, videopage, 'Playvid', img, name, duration=duration)
        added += 1

    if not added:
        utils.notify('PimpBunny', 'No videos found.')
        utils.eod()
        return

    if not _add_next_page(listhtml, 'List') and '/search/' in url:
        np = re.compile(r'class="next".*?data-parameters="([^"]+)"', re.DOTALL | re.IGNORECASE).search(listhtml)
        if np and ('from_videos' in np.group(1)):
            nplink = np.group(1).replace(':', '=').replace(';', '&').replace('+from_albums', '')
            nplink = urljoin(url.split('?')[0] if '?' in url else url, '?' + nplink)
            site.add_dir('Next Page...', nplink, 'List', site.img_next)

    utils.eod()


@site.register()
def Categories(url):
    listhtml = _fetch_html(url)
    if not listhtml:
        utils.notify('PimpBunny', 'Empty response from site.')
        utils.eod()
        return

    area = re.split(r'<main\b', listhtml, maxsplit=1, flags=re.IGNORECASE)[-1]
    cards = re.findall(
        r'(<a\b[^>]*href=["\'](/categories/[^"\']+)["\'][^>]*>.*?</a>\s*<div\b[^>]*>([^<]*videos)</div>)',
        area, re.DOTALL | re.IGNORECASE
    )
    if not cards:
        utils.notify('PimpBunny', 'No categories found.')
        utils.eod()
        return

    for block, catpage, videos in cards:
        img_m = re.search(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', block, re.IGNORECASE)
        img = _format_img(img_m.group(1)) if img_m else ''

        name_m = re.search(r'\balt=["\']([^"\']+)["\']', block, re.IGNORECASE)
        if not name_m:
            name_m = re.search(r'\btitle=["\']([^"\']+)["\']', block, re.IGNORECASE)
        if not name_m:
            continue

        name = '[COLOR yellow]' + utils.cleantext(name_m.group(1)) + '[/COLOR] [COLOR hotpink][{0}][/COLOR]'.format(videos.strip())
        site.add_dir(name, urljoin(site.url, catpage), 'List', img)

    _add_next_page(listhtml, 'Categories')
    utils.eod()


@site.register()
def Creators(url):
    listhtml = _fetch_html(url)
    if not listhtml:
        utils.notify('PimpBunny', 'Empty response from site.')
        utils.eod()
        return

    area = re.split(r'<main\b', listhtml, maxsplit=1, flags=re.IGNORECASE)[-1]
    cards = re.findall(
        r'(<a\b[^>]*href=["\'](/onlyfans-creators/[^"\']+)["\'][^>]*>.*?</a>\s*<div\b[^>]*>\s*<div>([^<]*videos)</div>)',
        area, re.DOTALL | re.IGNORECASE
    )
    if not cards:
        utils.notify('PimpBunny', 'No creators found.')
        utils.eod()
        return

    for block, creatorpage, videos in cards:
        img_m = re.search(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', block, re.IGNORECASE)
        img = _format_img(img_m.group(1)) if img_m else ''

        num_m = re.search(r'<span\b[^>]*>(#\d+)</span>', block, re.IGNORECASE)
        number = num_m.group(1) + ' ' if num_m else ''

        name_m = re.search(r'\balt=["\']([^"\']+)["\']', block, re.IGNORECASE)
        if not name_m:
            name_m = re.search(r'\btitle=["\']([^"\']+)["\']', block, re.IGNORECASE)
        if not name_m:
            continue

        name = '[COLOR hotpink]' + number + '[/COLOR][COLOR yellow]' + utils.cleantext(name_m.group(1)) + '[/COLOR] [COLOR hotpink][{0}][/COLOR]'.format(videos.strip())
        site.add_dir(name, urljoin(site.url, creatorpage), 'List', img)

    _add_next_page(listhtml, 'Creators')
    utils.eod()


@site.register()
def Models(url):
    listhtml = _fetch_html(url)
    if not listhtml:
        utils.notify('PimpBunny', 'Empty response from site.')
        utils.eod()
        return

    area = re.split(r'<main\b', listhtml, maxsplit=1, flags=re.IGNORECASE)[-1]
    cards = re.findall(
        r'(<a\b[^>]*href=["\'](/models/[^"\']+)["\'][^>]*>.*?</a>\s*<div\b[^>]*>\s*<div>([^<]*videos)</div>)',
        area, re.DOTALL | re.IGNORECASE
    )
    if not cards:
        utils.notify('PimpBunny', 'No models found.')
        utils.eod()
        return

    for block, modelpage, videos in cards:
        videos = videos.strip()
        if videos.lower() == '0 videos':
            continue

        img_m = re.search(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', block, re.IGNORECASE)
        img = _format_img(img_m.group(1)) if img_m else ''

        name_m = re.search(r'\balt=["\']([^"\']+)["\']', block, re.IGNORECASE)
        if not name_m:
            name_m = re.search(r'\btitle=["\']([^"\']+)["\']', block, re.IGNORECASE)
        if not name_m:
            continue

        name = '[COLOR yellow]' + utils.cleantext(name_m.group(1)) + '[/COLOR] [COLOR hotpink][{0}][/COLOR]'.format(videos)
        site.add_dir(name, urljoin(site.url, modelpage), 'List', img)

    _add_next_page(listhtml, 'Models')
    utils.eod()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url += keyword.replace(' ', '-') + '/' + '?from_videos=1&ipp=32&page_type=&items_per_page=32&videos_per_page=32'
        List(url)


@site.register()
def Playvid(url, name, download=None):
    utils.kodilog('pimpbunny Playvid: ' + url)
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    html = _fetch_html(url, site.url, no_cache=True)
    if not html:
        vp.progress.close()
        utils.notify('PimpBunny', 'Failed to load video page.')
        return

    sources = {}

    # 1. Astro OpenPlayer island JSON props
    player_m = re.search(r'<astro-island\b[^>]*OpenPlayer[^>]*\bprops=["\']([^"\']+)["\']', html, re.IGNORECASE)
    if not player_m:
        player_m = re.search(r'<astro-island\b[^>]*\bprops=["\']([^"\']*initialSource[^"\']*)["\']', html, re.IGNORECASE)

    if player_m:
        try:
            props = json.loads(_unescape_html(player_m.group(1)))
            raw_sources = props.get('sources')
            if isinstance(raw_sources, list) and len(raw_sources) >= 2 and isinstance(raw_sources[1], list):
                for entry in raw_sources[1]:
                    item = entry[1] if isinstance(entry, list) and len(entry) >= 2 else entry
                    if isinstance(item, dict):
                        q = item.get('name')
                        s = item.get('src')
                        qual = q[1] if isinstance(q, list) and len(q) >= 2 else q
                        surl = s[1] if isinstance(s, list) and len(s) >= 2 else s
                        if qual and surl:
                            sources[str(qual)] = str(surl)
            if not sources:
                init_src = props.get('initialSource')
                surl = init_src[1] if isinstance(init_src, list) and len(init_src) >= 2 else init_src
                if surl:
                    sources['720p'] = str(surl)
        except Exception as exc:
            utils.kodilog('pimpbunny Playvid JSON parse error: ' + str(exc))

    # 2. Legacy KVS fallback
    if not sources:
        lic_m = re.search(r"license_code\s*[:=]\s*['\"]([^'\"]+)['\"]", html, re.IGNORECASE)
        license = lic_m.group(1) if lic_m else ''
        patterns = [
            r"video_url\s*:\s*['\"]([^'\"]+)[^;]+?video_url_text\s*:\s*['\"]([^'\"]+)",
            r"video_alt_url\s*:\s*['\"]([^'\"]+)[^;]+?video_alt_url_text\s*:\s*['\"]([^'\"]+)",
            r"video_alt_url2\s*:\s*['\"]([^'\"]+)[^;]+?video_alt_url2_text\s*:\s*['\"]([^'\"]+)",
            r"video_url\s*:\s*['\"]([^'\"]+)['\"],\s*postfix\s*:\s*['\"]\.mp4['\"],\s*(preview)",
        ]
        for pattern in patterns:
            items = re.compile(pattern, re.DOTALL | re.IGNORECASE).findall(html)
            for surl, qual in items:
                qual = '00' if qual == 'preview' else qual
                qual = qual.replace(' HD', '')
                if license and surl.startswith('function/0/'):
                    surl = kvs_decode(surl, license)
                sources[qual] = surl

    if not sources:
        src_m = re.findall(r'<source\b[^>]*src=["\']([^"\']+\.mp4[^"\']*)["\']', html, re.IGNORECASE)
        if src_m:
            sources['720p'] = src_m[0].replace('&amp;', '&')

    if not sources:
        utils.kodilog('pimpbunny Playvid no sources for: ' + url)
        vp.progress.close()
        utils.notify('PimpBunny', 'No playable video sources found.')
        return

    def _qual_sort(x):
        if x.lower() == '4k':
            return 2160
        digits = re.sub(r'\D', '', x)
        return int(digits) if digits else 0

    videourl = utils.selector('Select quality', sources, setting_valid='qualityask', sort_by=_qual_sort, reverse=True)
    if not videourl:
        vp.progress.close()
        return

    identity = utils._cf_get_identity('pimpbunny.com')
    ua = identity.get('user_agent') or utils.USER_AGENT

    def _probe_video(target_url, cur_ua):
        probe_opener = urllib_request.build_opener(
            utils.NoRedirection(),
            urllib_request.HTTPCookieProcessor(utils.cj),
        )
        probe_headers = {
            'User-Agent': cur_ua,
            'Referer': url,
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Range': 'bytes=0-1023',
        }
        try:
            req = urllib_request.Request(target_url, headers=probe_headers)
            resp = probe_opener.open(req, timeout=15)
            code = resp.getcode()
            loc = resp.headers.get('Location') or resp.headers.get('location')
            resp.close()
            if loc:
                return urljoin(target_url, loc), True, False
            return target_url, False, False
        except urllib_error.HTTPError as e:
            loc = e.headers.get('Location') or e.headers.get('location') if e.headers else None
            if loc and e.code in (301, 302, 303, 307, 308):
                return urljoin(target_url, loc), True, False
            return target_url, False, (e.code == 403)
        except Exception:
            return target_url, False, False

    final_url, redirected, is_shield = _probe_video(videourl, ua)

    if is_shield and addon.getSetting('fs_enable') == 'true':
        try:
            from resources.lib.flaresolverr import FlareSolverrManager
            fs = FlareSolverrManager(addon.getSetting('fs_host'))
            try:
                cookies = utils._cf_flare_cookies(videourl)
                resp = fs.request(videourl, cookies=cookies if cookies else None, tries=1, wait_in_seconds=5)
                listjson = resp.json()
                sol = listjson.get('solution') or {}
                sol_url = sol.get('url') or videourl
                sol_status = sol.get('status')
                sol_html = sol.get('response') or ''
                if utils._is_bunny_challenge(sol_html):
                    import xbmc
                    xbmc.sleep(3000)
                    resp = fs.request(videourl, tries=1, wait_in_seconds=5)
                    listjson = resp.json()
                    sol = listjson.get('solution') or {}
                    sol_url = sol.get('url') or videourl
                    sol_status = sol.get('status')
                if sol_status == 200:
                    utils.savecookies(listjson)
                    if sol.get('userAgent'):
                        ua = sol.get('userAgent')
                        utils._cf_save_identity('pimpbunny.com', ua)
                    if sol_url != videourl:
                        final_url = sol_url
                        redirected = True
            finally:
                try:
                    del fs
                except Exception:
                    pass
        except Exception as exc:
            utils.kodilog('pimpbunny FS video error: ' + str(exc))

    if redirected:
        stream_url = final_url + '|Referer=' + urllib_parse.quote(url, safe=':/') + '&User-Agent=' + urllib_parse.quote(ua)
    else:
        seen_cookies = set()
        cookie_parts = []
        for c in utils._cf_cookies_for_url(final_url):
            if c.name not in seen_cookies and (c.name == 'PHPSESSID' or c.name.startswith('bunny_shield')):
                seen_cookies.add(c.name)
                cookie_parts.append('%s=%s' % (c.name, c.value))
        stream_url = final_url + '|Referer=' + urllib_parse.quote(url, safe=':/') + '&User-Agent=' + urllib_parse.quote(ua)
        if cookie_parts:
            stream_url += '&Cookie=' + urllib_parse.quote('; '.join(cookie_parts))

    vp.play_from_direct_link(stream_url)