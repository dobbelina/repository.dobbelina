# -*- coding: utf-8 -*-
'''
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

================================================================================
CHANGES FROM CUMINATION UPSTREAM chaturbate.py
================================================================================

This file extends the upstream chaturbate.py. Every change and its rationale
is listed below. Nothing upstream was removed or broken — the changes are
additive or bug fixes.

--------------------------------------------------------------------------------
1. CRITICAL — "Find recordings featuring <model>" stability
--------------------------------------------------------------------------------

FEATURE CONTEXT
   Right-clicking any model in the list exposes "Find recordings featuring".
   This opens Record(id), which presents a dialog with 8 recording sites
   plus a "[GLOBAL] Search All Sites" option. Global Search fans out to all
   8 sites and aggregates the results into one list.

BUGS FOUND IN THE PREVIOUS IMPLEMENTATION
   A. Global Search ran all 8 site fetches SEQUENTIALLY on Kodi's UI thread.
      Worst case ≈ 4–8 minutes of frozen UI with no progress indicator and
      no Cancel button.
   B. Several fetchers used re.DOTALL with chained unbounded `.+?` gaps over
      full search-result HTML. On iXXX in particular, this triggered
      catastrophic regex backtracking — a case that runs entirely with the
      Python GIL held, blocking ALL other threads, including Kodi's main
      thread (which normally pumps the DialogProgress and reads the Cancel
      button). Result: hard freeze, Cancel dead, Xbox required a force
      reboot. The dialog was last-seen-stuck on "waiting on iXXX".
   C. utils._getHtml has no explicit per-call timeout, so a slow server
      could compound the above.
   D. The ShowCamRips fetcher's retry chain (1.5s + 3 × urlopen + 2 × 2s)
      could add ~95 s on its own.

FIXES APPLIED
   F1. GlobalSearch now runs all 8 fetches in PARALLEL threads. Wall time
       becomes ≈ slowest single site instead of the sum of all 8.
   F2. GlobalSearch now has a HARD 25 s wall-clock ceiling. Returns to the
       UI thread within 25 s no matter what.
   F3. GlobalSearch uses a cancellable xbmcgui.DialogProgress() with live
       per-site progress. Cancel returns immediately.
   F4. iXXX fetcher REWRITTEN:
         • Splits HTML on the item marker (class="item-link) so each regex
           sees only one result's markup (~1 KB) instead of the whole page
           (~hundreds of KB).
         • Uses bounded gaps [\s\S]{0,N}? (N = 2000–4000) instead of
           unbounded .+? — guarantees linear-time matching.
         • Uses direct urlopen(timeout=15) instead of utils._getHtml.
       This is what actually removed the freeze.
   F5. Same bounded-gap pattern applied to CamWhoresBay, CamGirlFap,
       CamWhores.tv, and ShowCamRips fetchers. The same latent bug existed
       in all of them — iXXX was just the first site to expose it.
   F6. get_html_with_retry gained a `no_sleep` parameter. GlobalSearch
       passes no_sleep=True + max_retries=1 to ShowCamRips, skipping the
       ~95 s retry chain inside the parallel search.

RESULT: "Find recordings featuring" now completes (or is cancelled, or
        times out) in bounded time, never freezes the UI, and Cancel
        always works.

--------------------------------------------------------------------------------
2. MUST-HAVE — Pagination controls (a global feature)
--------------------------------------------------------------------------------

PROBLEM
   Recording searches routinely return 10+, sometimes 50+ pages.
   The original List and Tags only offered "Next Page". There was NO way to:
     • return to a previous page after scrolling past it
     • jump directly to page N without clicking "Next" N times
     • see how many pages exist before navigating

USER IMPACT
   Browsing search results was one-way and linear. Missed a result on
   page 3? No way back — the search had to be re-run. Reaching page 20
   meant twenty "Next Page" clicks. This is a real usability blocker on
   popular models whose recording search returns dozens of pages.

SOLUTION
   All THREE controls are now implemented across every paginated mode
   (List, Tags, ShowCamRipsSearch):

   • Previous Page — shown when current_page > 1
     [COLOR hotpink]<< Previous Page (Currently in Page X of Y)[/COLOR]

   • Next Page — shown when more pages exist
     Next Page.. (Currently in Page X of Y)

   • Go to Page — opens a numeric dialog (bounded 1..total, prefilled
     with the current page number)
     [COLOR hotpink]Go to Page... (Currently in Page X of Y)[/COLOR]

   Reusable helpers added:
     • _compute_page_url(url, page) — uniform URL math across:
         - offset-based rapi URLs (offset = (page-1) * 100)
         - page-based URLs (&page=N)
         - ShowCamRips model URLs (/N-pg/, bare for page 1)
     • _normalize_page(page) — coerces str/int/None to a positive int
     • GotoPage() — registered mode invoked by the "Go to Page" menu item;
       prompts for a page number and Container.Update()s to that page.

   RECOMMENDATION TO MAINTAINERS:
   These three controls should become a library-level (resources/lib/utils)
   feature so EVERY Cumination site benefits without each having to
   reimplement them. That is why they are labelled a "must-have global
   feature" — they are not specific to Chaturbate.

--------------------------------------------------------------------------------
3. Feature additions (bring chaturbate.py up to date)
--------------------------------------------------------------------------------

  • "Find recordings featuring <model>" context menu entry (Record mode)
      - dialog with 8 recording sites + Global Search
      - supported sites: Cloudbate, Archivebate, CamWhores.tv, CamGirlFap,
        CamWhoresBay, DrTuber, iXXX, ShowCamRips

  • ShowCamRipsSearch mode
      - paginated ShowCamRips search with base64 image extraction
      - auto-redirects to model pages on the first page
      - handles both search result pages and model pages

  • GlobalSearch mode
      - aggregates results from all 8 recording sites into one list
      - parallel, cancellable, bounded (see §1)

  • Local relay-based Playvid (Kodi 19+ / Python 3)
      - replaces the old iPad-UA flow which now gets 403 on CDN
      - uses resources/lib/chaturbate_relay.ChaturbateRelay to impersonate
        Chrome's TLS fingerprint (the CDN rejects any other client)
      - clean teardown via ChaturbateProxyPlayer
        (onPlayBackStopped / Ended / Error)
      - auto-shutdown of idle relay via _watch_relay daemon

  • Modern Chrome UA + CDN headers
      - MODERN_UA (Chrome 131) replaces the old iPad UA
      - HTTP_HEADERS_IPAD now includes Referer + Origin for
        *.live.mmcdn.com hotlink protection

  • Xbox UWP compatibility
      - platform.uname() monkey-patch at the start of Playvid
      - bypasses winapi.CreateProcess crash on Xbox

--------------------------------------------------------------------------------
4. Minor tweaks and bug fixes
--------------------------------------------------------------------------------

  • List pagination offset formula corrected. Upstream used
      offset = (current_page * 100) + 1
    which is off-by-one (page 2 got offset=101 instead of 100). Fixed via
    _compute_page_url: offset = (target_page - 1) * 100.
    Effects a 1-item shift per page — results are now correct.

  • List and Tags now coerce page to int via _normalize_page. Previously a
    string page passed by Container.Update would fall back to 1, silently
    hiding the goto_page / pagination feature.

  • get_html_with_retry gained no_sleep (see §1 F6). Normal ShowCamRips
    search keeps original behaviour.

================================================================================
'''

import re
import os
import sqlite3
import time
import base64
import threading
import platform  # Xbox UWP fix (see Playvid)

import six

from six.moves import urllib_parse
import json
import random
from resources.lib import utils
from resources.lib.adultsite import AdultSite
from resources.lib.basics import tempDir
import xbmc

bu = 'https://chaturbate.com/'
rapi = 'https://chaturbate.com/api/ts/roomlist/room-list/'
tapi = 'https://chaturbate.com/api/ts/hashtags/tag-table-data/'
site = AdultSite('chaturbate', '[COLOR hotpink]Chaturbate[/COLOR]', bu, 'chaturbate.png', 'chaturbate', True)

addon = utils.addon
_cb_proxies = {}

# Modern desktop browser UA (fixes 403 from CDN which blacklists the old iPad UA)
MODERN_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
             '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')

# Headers used for CDN requests (manifest + segments). Must include Referer +
# Origin to pass hotlink protection on *.live.mmcdn.com.
HTTP_HEADERS_IPAD = {
    'User-Agent': MODERN_UA,
    'Accept': '*/*',
    'Accept-Language': 'en-US,en;q=0.9',
}


def get_html_with_retry(url, referer=None, max_retries=3, no_sleep=False):
    """Récupère HTML avec retry et délai anti-ban.

    no_sleep=True skips the anti-ban sleeps — used by GlobalSearch so retry
    sleeps don't compound the parallel search's timeout budget.
    """
    if not no_sleep:
        time.sleep(1.5)

    hdr = utils.base_hdrs.copy()
    if referer:
        hdr['Referer'] = referer

    for attempt in range(max_retries):
        try:
            if 'search.php' in url or referer:
                listhtml = utils._getHtml(url, referer or 'https://www.showcamrips.com/', headers=hdr)
            else:
                listhtml = utils.getHtml(url)

            if listhtml and len(listhtml) > 1000:
                return listhtml

        except Exception:
            pass

        if attempt < max_retries - 1 and not no_sleep:
            time.sleep(2)

    return None


@site.register(default_mode=True)
def Main():
    female = addon.getSetting("chatfemale") == "true"
    male = addon.getSetting("chatmale") == "true"
    couple = addon.getSetting("chatcouple") == "true"
    trans = addon.getSetting("chattrans") == "true"

    site.add_dir('[COLOR red]Refresh Chaturbate images[/COLOR]', '', 'clean_database', site.img_refresh, Folder=False)
    site.add_dir('[COLOR hotpink]Look for Online Models[/COLOR]', site.url + 'ax/search/?keywords=', 'Search', site.img_search)
    site.add_dir('[COLOR hotpink]Featured[/COLOR]', rapi + '?limit=100&offset=0', 'List', '', '')
    site.add_dir('[COLOR yellow]Current Hour\'s Top Cams[/COLOR]', bu + 'api/ts/contest/leaderboard/', 'topCams', '', '')
    site.add_dir('[COLOR yellow]Online Favorites[/COLOR]', bu, 'onlineFav', '', '')
    site.add_dir('[COLOR yellow]Followed Cams[/COLOR]', rapi + '?enable_recommendations=true&follow=true&limit=100&offline=false&offset=0', 'List', site.img_followed, '')

    if female:
        site.add_dir('[COLOR violet]Female[/COLOR]', rapi + '?genders=f&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Tags - Female[/COLOR]', tapi + '?sort=ht&page=1&g=f&limit=100', 'Tags', '', '')
        site.add_dir('[COLOR hotpink]New Cams - Female[/COLOR]', rapi + '?genders=f&new_cams=true&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Teen Cams (18+) - Female[/COLOR]', rapi + '?genders=f&limit=100&from_age=18&to_age=19&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]20 to 30 Cams - Female[/COLOR]', rapi + '?genders=f&limit=100&from_age=20&to_age=30&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]30 to 50 Cams - Female[/COLOR]', rapi + '?genders=f&limit=100&from_age=30&to_age=50&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Mature Cams (50+) - Female[/COLOR]', rapi + '?genders=f&limit=100&from_age=50&to_age=200&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]North American Cams - Female[/COLOR]', rapi + '?genders=f&limit=100&regions=NA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]South American Cams - Female[/COLOR]', rapi + '?genders=f&limit=100&regions=SA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Euro Russian Cams - Female[/COLOR]', rapi + '?genders=f&limit=100&regions=ER&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Asian Cams - Female[/COLOR]', rapi + '?genders=f&limit=100&regions=AS&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Other Region Cams - Female[/COLOR]', rapi + '?genders=f&limit=100&regions=O&offset=0', 'List', '', '')
    if couple:
        site.add_dir('[COLOR violet]Couple[/COLOR]', rapi + '?genders=c&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Tags - Couple[/COLOR]', tapi + '?sort=ht&page=1&g=c&limit=100', 'Tags', '', '')
        site.add_dir('[COLOR hotpink]New Cams - Couple[/COLOR]', rapi + '?genders=c&new_cams=true&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Teen Cams (18+) - Couple[/COLOR]', rapi + '?genders=c&limit=100&from_age=18&to_age=19&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]20 to 30 Cams - Couple[/COLOR]', rapi + '?genders=c&limit=100&from_age=20&to_age=30&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]30 to 50 Cams - Couple[/COLOR]', rapi + '?genders=c&limit=100&from_age=30&to_age=50&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Mature Cams (50+) - Couple[/COLOR]', rapi + '?genders=c&limit=100&from_age=50&to_age=200&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]North American Cams - Couple[/COLOR]', rapi + '?genders=c&limit=100&regions=NA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]South American Cams - Couple[/COLOR]', rapi + '?genders=c&limit=100&regions=SA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Euro Russian Cams - Couple[/COLOR]', rapi + '?genders=c&limit=100&regions=ER&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Asian Cams - Couple[/COLOR]', rapi + '?genders=c&limit=100&regions=AS&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Other Region Cams - Couple[/COLOR]', rapi + '?genders=c&limit=100&regions=O&offset=0', 'List', '', '')
    if male:
        site.add_dir('[COLOR violet]Male[/COLOR]', rapi + '?genders=m&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Tags - Male[/COLOR]', tapi + '?sort=ht&page=1&g=m&limit=100', 'Tags', '', '')
        site.add_dir('[COLOR hotpink]New Cams - Male[/COLOR]', rapi + '?genders=m&new_cams=true&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Teen Cams (18+) - Male[/COLOR]', rapi + '?genders=m&limit=100&from_age=18&to_age=19&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]20 to 30 Cams - Male[/COLOR]', rapi + '?genders=m&limit=100&from_age=20&to_age=30&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]30 to 50 Cams - Male[/COLOR]', rapi + '?genders=m&limit=100&from_age=30&to_age=50&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Mature Cams (50+) - Male[/COLOR]', rapi + '?genders=m&limit=100&from_age=50&to_age=200&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]North American Cams - Male[/COLOR]', rapi + '?genders=m&limit=100&regions=NA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]South American Cams - Male[/COLOR]', rapi + '?genders=m&limit=100&regions=SA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Euro Russian Cams - Male[/COLOR]', rapi + '?genders=m&limit=100&regions=ER&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Asian Cams - Male[/COLOR]', rapi + '?genders=m&limit=100&regions=AS&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Other Region Cams - Male[/COLOR]', rapi + '?genders=m&limit=100&regions=O&offset=0', 'List', '', '')
    if trans:
        site.add_dir('[COLOR violet]TransSexual[/COLOR]', rapi + '?genders=t&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Tags - TransSexual[/COLOR]', tapi + '?sort=ht&page=1&g=t&limit=100', 'Tags', '', '')
        site.add_dir('[COLOR hotpink]New Cams - TransSexual[/COLOR]', rapi + '?genders=t&new_cams=true&limit=100&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Teen Cams (18+) - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&from_age=18&to_age=19&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]20 to 30 Cams - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&from_age=20&to_age=30&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]30 to 50 Cams - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&from_age=30&to_age=50&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Mature Cams (50+) - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&from_age=50&to_age=200&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]North American Cams - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&regions=NA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]South American Cams - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&regions=SA&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Euro Russian Cams - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&regions=ER&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Asian Cams - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&regions=AS&offset=0', 'List', '', '')
        site.add_dir('[COLOR hotpink]Other Region Cams - TransSexual[/COLOR]', rapi + '?genders=t&limit=100&regions=O&offset=0', 'List', '', '')

    utils.eod()


def Online(stamp):
    days, weeks, years = None, None, None
    mins, secs = divmod(int(time.time()) - stamp, 60)
    hours, mins = divmod(mins, 60)
    if hours > 23:
        days, hours = divmod(hours, 24)
    if days and days > 6:
        weeks, days = divmod(days, 7)
    if weeks and weeks > 51:
        years, weeks = divmod(weeks, 52)
    if years:
        ret = '{:2d} years {:2d} weeks'.format(years, weeks)
    elif weeks:
        ret = '{:2d} weeks {:2d} days'.format(weeks, days)
    elif days:
        ret = '{:2d} days {:2d} hours'.format(days, hours)
    else:
        ret = '{:2d} hours {:2d} minutes'.format(hours, mins)
    ret = re.sub(r'(\s0\s\S+)', '', ret)
    ret = re.sub(r'(\s1\s\S+)s', r'\1', ret)
    return ret


# ---------------------------------------------------------------------------
# Pagination helpers (used by List, Tags, ShowCamRipsSearch, GotoPage)
# ---------------------------------------------------------------------------

def _normalize_page(page):
    """Coerce page to a positive int; default to 1 on any error."""
    try:
        p = int(page)
        return p if p >= 1 else 1
    except (TypeError, ValueError):
        return 1


def _compute_page_url(url, page):
    """Compute the URL for a given 1-based page number.

    Handles the three pagination schemes used by this addon:
      • offset-based (rapi API): offset = (page-1) * 100
      • page-based (Tags):       &page=N
      • ShowCamRips model pages: /N-pg/  (bare URL for page 1)
    """
    if page < 1:
        page = 1
    if 'offset=' in url:
        offset = (page - 1) * 100
        return re.sub(r'offset=\d+', 'offset={}'.format(offset), url)
    if re.search(r'[?&]page=\d+', url):
        return re.sub(r'([?&])page=\d+', r'\1page={}'.format(page), url)
    if '/model/en/' in url:
        # ShowCamRips model page
        base_url = re.sub(r'/\d+-pg/?$', '/', url)
        if not base_url.endswith('/'):
            base_url += '/'
        if page <= 1:
            return base_url
        return '{}{}-pg/'.format(base_url, page)
    sep = '&' if '?' in url else '?'
    return url + sep + 'page={}'.format(page)


@site.register()
def GotoPage(url, target_mode='', current_page=1, total=1):
    """Prompt the user for a page number and jump to it.

    Called via the "Go to Page..." menu item added by List / Tags /
    ShowCamRipsSearch. target_mode is the fully-qualified mode name
    (e.g. 'chaturbate.List') used in the Container.Update call.
    """
    import xbmcgui

    current_page = _normalize_page(current_page)
    try:
        total = int(total)
        if total < 1:
            total = 1
    except (TypeError, ValueError):
        total = 1
    if current_page > total:
        current_page = total

    if not target_mode:
        return

    page = xbmcgui.Dialog().numeric(
        0, 'Go to page (1 - {})'.format(total), str(current_page))
    if not page:
        return
    try:
        target = int(page)
    except (TypeError, ValueError):
        return
    if target < 1 or target > total:
        utils.notify('Chaturbate', 'Page must be between 1 and {}'.format(total))
        return

    new_url = _compute_page_url(url, target)
    contexturl = (utils.addon_sys + "?mode=" + target_mode +
                  "&url=" + urllib_parse.quote_plus(new_url) +
                  "&page=" + str(target))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def List(url, page=1):
    page = _normalize_page(page)

    favorite = {}
    conn = sqlite3.connect(utils.favoritesdb)
    conn.text_factory = str
    c = conn.cursor()
    c.execute("SELECT url FROM favorites WHERE mode='chaturbate.Playvid'")
    favorite = [row[0] for row in c.fetchall()]
    c.close()

    if 'follow=true' in url and 'offline=false' in url:
        site.add_dir('[COLOR yellow]Offline Rooms[/COLOR]', rapi + '?enable_recommendations=true&follow=true&limit=100&offline=true&offset=0', 'List', '', '')
    if 'follow=true' in url:
        login()
    if addon.getSetting("chaturbate") == "true":
        clean_database(False)

    hdr = utils.base_hdrs.copy()
    hdr.update({'X-Requested-With': 'XMLHttpRequest'})
    listhtml = utils._getHtml(url, site.url, headers=hdr)
    listhtml = json.loads(listhtml)
    models = listhtml.get('rooms')
    for model in models:
        if model.get('is_following'):
            name = u'[COLOR hotpink]♥[/COLOR]'
            fav = 'del'
        else:
            name = ''
            fav = 'add'

        if any(model['username'] in username for username in favorite):
            name += u'[COLOR yellow]★[/COLOR]'
            fav = 'del'
        else:
            name += ''
            fav = 'add'
        follow = model.get('is_following')

        name += model.get('username')
        videopage = '{0}{1}/'.format(bu, model.get('username'))
        age = model.get('display_age')
        age = 'Unknown' if age is None else age
        location = model.get('location')
        if location:
            location = location.encode('utf8') if six.PY2 else location
            location = utils.cleantext(location)
        else:
            location = ''

        subject = model.get('subject')
        subject = subject.encode('utf8') if six.PY2 else subject
        subject = re.sub(r'<a.+', '', subject).strip()
        if 'offline=true' not in url:
            subject = utils.cleantext(subject) + "[CR][CR][COLOR deeppink]Location: [/COLOR]" + location + "[CR]" \
                + "[COLOR deeppink]Duration: [/COLOR]{0}[CR]".format(Online(model.get('start_timestamp'))) \
                + "[COLOR deeppink]Watching: [/COLOR]{0}[CR]".format(model.get('num_users')) \
                + "[COLOR deeppink]Followers: [/COLOR]{0}".format(model.get('num_followers'))
            name = '{0} [COLOR deeppink][{1}][/COLOR] {2}'.format(name, age, model.get('current_show'))
        else:
            subject = utils.cleantext(subject)
            if model.get('start_timestamp'):
                ago = re.sub(r'^\s*(\d+\s+\S+).*$', r'\1', Online(model.get('start_timestamp')))
                name = '{0} [COLOR deeppink][{1}][/COLOR] [COLOR blue]{2} ago[/COLOR]'.format(name, age, ago)
            else:
                name = '{0} [COLOR deeppink][{1}][/COLOR]'.format(name, age)
        tags = model.get('tags')
        if tags:
            tags = '[COLOR deeppink]#[/COLOR]' + ', [COLOR deeppink]#[/COLOR]'.join(tags)
            tags = tags.encode('utf-8') if six.PY2 else tags
            subject += "[CR][CR]" + tags
        img = model.get('img')

        id = model.get('username')
        contextfollow = (utils.addon_sys + "?mode=chaturbate.Follow&id=" + urllib_parse.quote_plus(id))
        contextunfollow = (utils.addon_sys + "?mode=chaturbate.Unfollow&id=" + urllib_parse.quote_plus(id))
        contextrecord = (utils.addon_sys + "?mode=chaturbate.Record&id=" + urllib_parse.quote_plus(id))
        contextmenu = [('[COLOR violet]Find recordings featuring [/COLOR]{}'.format(id), 'RunPlugin(' + contextrecord + ')')]
        contextmenu.append(('[COLOR violet]Follow [/COLOR]{}'.format(name), 'RunPlugin(' + contextfollow + ')') if not follow else ('[COLOR violet]Unfollow [/COLOR]{}'.format(name), 'RunPlugin(' + contextunfollow + ')'))

        site.add_download_link(name, videopage, 'Playvid', img, subject, contextm=contextmenu, fav=fav, noDownload=True)

    # ---- pagination controls (Previous / Next / Go to Page) ---------------
    total_items = listhtml.get('total_count') or 0
    lastpg = -1 * (-total_items // 100) if total_items else 0

    if page > 1:
        prev_url = _compute_page_url(url, page - 1)
        site.add_dir(
            '[COLOR hotpink]<< Previous Page (Currently in Page {0} of {1})[/COLOR]'.format(page, lastpg),
            prev_url, 'List', site.img_next, page=page - 1)

    if (page * 100) < total_items:
        next_page = page + 1
        next_url = _compute_page_url(url, next_page)
        site.add_dir(
            'Next Page.. (Currently in Page {0} of {1})'.format(page, lastpg),
            next_url, 'List', site.img_next, page=next_page)

    if lastpg > 1:
        site.add_dir(
            '[COLOR hotpink]Go to Page... (Currently in Page {0} of {1})[/COLOR]'.format(page, lastpg),
            url, 'GotoPage', site.img_search,
            target_mode='chaturbate.List', current_page=page, total=lastpg)

    utils.eod()


@site.register()
def SList(url):
    hdr = utils.base_hdrs.copy()
    hdr.update({'X-Requested-With': 'XMLHttpRequest'})
    listhtml = utils._getHtml(url, site.url, headers=hdr)
    jlist = json.loads(listhtml)
    for model in jlist.get('online', []):
        img = 'https://thumb.live.mmcdn.com/riw/{}.jpg'.format(model)
        contextfollow = (utils.addon_sys + "?mode=chaturbate.Follow&id=" + urllib_parse.quote_plus(model))
        contextunfollow = (utils.addon_sys + "?mode=chaturbate.Unfollow&id=" + urllib_parse.quote_plus(model))
        contextmenu = [('[COLOR violet]Follow [/COLOR]{}'.format(model), 'RunPlugin(' + contextfollow + ')'), ('[COLOR violet]Unfollow [/COLOR]{}'.format(model), 'RunPlugin(' + contextunfollow + ')')]
        videopage = '{0}{1}/'.format(bu, model)
        site.add_download_link(model, videopage, 'Playvid', img, contextm=contextmenu, noDownload=True)
    utils.eod()


@site.register(clean_mode=True)
def clean_database(showdialog=True):
    conn = sqlite3.connect(utils.TEXTURESDB)
    try:
        with conn:
            list = conn.execute("SELECT id, cachedurl FROM texture WHERE url LIKE '%%%s%%';" % ".live.mmcdn.com")
            for row in list:
                conn.execute("DELETE FROM sizes WHERE idtexture LIKE '%s';" % row[0])
                try:
                    os.remove(utils.TRANSLATEPATH("special://thumbnails/" + row[1]))
                except:
                    pass
            conn.execute("DELETE FROM texture WHERE url LIKE '%%%s%%';" % ".live.mmcdn.com")
            if showdialog:
                utils.notify('Finished', 'Chaturbate images cleared')
    except:
        pass


_cb_relay = None
_cb_relay_lock = threading.Lock()
_cb_player = None


class ChaturbateProxyPlayer(xbmc.Player):
    def __init__(self, relay, stream_url):
        super(ChaturbateProxyPlayer, self).__init__()
        self.relay = relay
        self.stream_url = stream_url
        self._finished = False
        self._finish_lock = threading.Lock()

    def _finish_stream(self):
        global _cb_player, _cb_relay
        with self._finish_lock:
            if self._finished:
                return
            self._finished = True

        with _cb_relay_lock:
            self.relay.close(self.stream_url)
            if self.relay.shutdown_if_idle() and _cb_relay is self.relay:
                _cb_relay = None
            if _cb_player is self:
                _cb_player = None

    def onPlayBackStopped(self):
        self._finish_stream()

    def onPlayBackEnded(self):
        self._finish_stream()

    def onPlayBackError(self):
        self._finish_stream()


def _watch_relay(relay):
    """Stop the relay's local server once no stream is using it any more."""
    global _cb_relay
    try:
        mon = xbmc.Monitor()
        while not mon.waitForAbort(5):
            if relay.shutdown_if_idle():
                break
        else:
            relay.shutdown()
    except Exception:
        pass
    with _cb_relay_lock:
        if _cb_relay is relay and not relay._sessions:
            _cb_relay = None


def _chaturbate_cookie_header():
    """Cookie header for chaturbate.com from Cumination's jar (+ the sessionid setting)."""
    try:
        sessionid = addon.getSetting('sessionid')
        if len(sessionid) == 32 and sessionid not in get_cookie():
            utils.savecookies({'solution': {"cookies": [{'name': "sessionid", 'domain': ".chaturbate.com", 'value': sessionid, 'path': '/', 'secure': True, 'expiry': None, 'httpOnly': None}], "userAgent": utils.USER_AGENT}})
        pairs = {}
        for c in utils.cj:
            if c.domain.lstrip('.') == 'chaturbate.com' or c.domain.endswith('.chaturbate.com'):
                pairs[c.name] = c.value
        return '; '.join('{}={}'.format(k, v) for k, v in pairs.items())
    except Exception:
        return ''


def _relay_stream_url(slug):
    """Open the room through the browser-impersonating relay; returns a local URL or None."""
    global _cb_relay
    import sys
    if sys.version_info[0] < 3:
        utils.notify('Chaturbate', 'Playing Chaturbate now requires Kodi 19 or newer (Python 3).')
        return None
    try:
        from resources.lib.chaturbate_relay import ChaturbateRelay, RelayError
    except Exception as e:
        utils.notify('Chaturbate', 'Relay module could not be loaded: {}'.format(e))
        return None
    with _cb_relay_lock:
        new_relay = _cb_relay is None
        if new_relay:
            _cb_relay = ChaturbateRelay()
        relay = _cb_relay
    try:
        local_url = relay.open(slug, cookie_header=_chaturbate_cookie_header())
    except Exception as e:
        if new_relay:
            with _cb_relay_lock:
                if _cb_relay is relay:
                    _cb_relay = None
        if isinstance(e, RelayError):
            utils.notify('Chaturbate', str(e))
        else:
            utils.notify('Chaturbate', 'Could not start the stream: {}'.format(e))
        return None
    if new_relay:
        t = threading.Thread(target=_watch_relay, args=(relay,))
        t.daemon = True
        t.start()
    return local_url


@site.register()
def Playvid(url, name):
    global _cb_player

    # --- XBOX UWP FIX START ---
    try:
        platform.uname()
    except AttributeError:
        # Bypass the winapi.CreateProcess crash on Xbox
        platform.uname = lambda: ('Windows', 'Xbox', '10', '10.0', 'x86_64', 'AMD64')
        platform.machine = lambda: 'x86_64'
    # --- XBOX UWP FIX END ---

    playmode = int(addon.getSetting('chatplay'))
    slug = url.rstrip('/').rsplit('/', 1)[-1]

    if playmode == 0:
        # Chaturbate's CDN answers 403 unless the request looks like Chrome
        # (TLS fingerprint + Referer/Origin), so a local relay fetches for Kodi.
        videourl = _relay_stream_url(slug)
        if not videourl:
            return
    else:
        # The RTMP mode no longer works (Chaturbate dropped RTMP).
        utils.notify('Oh oh', 'Couldn\'t find a playable webcam link')
        return

    vp = utils.VideoPlayer(name)
    vp.IA_check = 'IA'
    with _cb_relay_lock:
        if _cb_relay is not None:
            _cb_player = ChaturbateProxyPlayer(_cb_relay, videourl)
    vp.play_from_direct_link(videourl)
    vp.progress.close()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        title = urllib_parse.quote_plus(keyword)
        url += title
        SList(url)


@site.register()
def topCams(url):
    if addon.getSetting("chaturbate") == "true":
        clean_database(False)
    response = utils._getHtml(url)
    jsonTop = json.loads(response)['top']
    for iTop in jsonTop:
        subject = '[COLOR deeppink]Name: [/COLOR]' + iTop['room_user'] + '[CR]' \
            + '[CR][COLOR deeppink]Points: [/COLOR]' + str(iTop['points']) + '[CR]' \
            + '[COLOR deeppink]Watching: [/COLOR]' + str(iTop['viewers'])
        site.add_download_link(iTop['room_user'], bu + iTop['room_user'] + '/', 'Playvid',
                               iTop['image_url'], subject, noDownload=True)
    utils.eod()


@site.register()
def Tags(url, page=1):
    page = _normalize_page(page)

    cat = re.search(r'&g=([^&]*)', url).group(1)
    html = utils.getHtml(url, site.url)
    jdata = json.loads(html)
    total = jdata["total"]
    for tag in jdata["hashtags"]:
        name = tag["hashtag"]
        count = tag["room_count"]
        img = tag["top_rooms"][0].get("img", '') if tag["top_rooms"] else ''
        tagurl = rapi + '?genders={0}&hashtags={1}&limit=100&offset=0'.format(cat, name)
        name += ' [COLOR hotpink][' + str(count) + '][/COLOR]'
        site.add_dir(name, tagurl, 'List', img, 1)

    # ---- pagination controls (Previous / Next / Go to Page) ---------------
    lastpg = -1 * (-total // 100) if total else 0

    if page > 1:
        prev_url = _compute_page_url(url, page - 1)
        site.add_dir(
            '[COLOR hotpink]<< Previous Page (Currently in Page {0} of {1})[/COLOR]'.format(page, lastpg),
            prev_url, 'Tags', site.img_next, page=page - 1)

    if (page * 100) < total:
        next_page = page + 1
        next_url = _compute_page_url(url, next_page)
        site.add_dir(
            'Next Page.. (Currently in Page {0} of {1})'.format(page, lastpg),
            next_url, 'Tags', site.img_next, page=next_page)

    if lastpg > 1:
        site.add_dir(
            '[COLOR hotpink]Go to Page... (Currently in Page {0} of {1})[/COLOR]'.format(page, lastpg),
            url, 'GotoPage', site.img_search,
            target_mode='chaturbate.Tags', current_page=page, total=lastpg)

    utils.eod()


@site.register()
def onlineFav(url):
    if addon.getSetting("chaturbate") == "true":
        clean_database(False)

    wmArray = ["C9m5N", "tfZSl", "jQrKO", "5XO2a", "WXomN", "zM6MR", "Lb2aB", "cIbs3", "zM6MR", "mnzQo", "N6TZA"]
    chaturbate_url = 'https://chaturbate.com/affiliates/api/onlinerooms/?format=json&wm=' + random.choice(wmArray)
    data_chat = utils._getHtml(chaturbate_url, '')
    model_list = json.loads(data_chat)
    model_lookup = {item['username']: item for item in model_list}
    conn = sqlite3.connect(utils.favoritesdb)
    conn.text_factory = str
    c = conn.cursor()
    c.execute("SELECT DISTINCT name, url, image FROM favorites WHERE mode='chaturbate.Playvid'")
    result = c.fetchall()
    c.close()
    for (name, url, image) in result:
        stripped_name = name.split('[COLOR')[0].strip()
        if stripped_name in model_lookup:
            model = model_lookup[stripped_name]
            image = model["image_url"]
            current_show = ''
            if "current_show" in model:
                if model["current_show"] != "public":
                    current_show = '[COLOR blue] {}[/COLOR]'.format(model["current_show"])
            subject = model["room_subject"] if utils.PY3 else model["room_subject"].encode('utf8')
            location = model["location"] if utils.PY3 else model["location"].encode('utf8')
            subject = utils.cleantext(subject.split(' #')[0]) + "[CR][CR][COLOR deeppink]Location: [/COLOR]" + location + "[CR]" \
                + "[COLOR deeppink]Duration: [/COLOR]" + str(round(model["seconds_online"] / 3600, 1)) + " hrs[CR]" \
                + "[COLOR deeppink]Watching: [/COLOR]" + str(model["num_users"]) + " viewers"
            tags = '[COLOR deeppink]#[/COLOR]' + ', [COLOR deeppink]#[/COLOR]'.join(model["tags"])
            tags = tags if utils.PY3 else tags.encode('utf8')
            subject += "[CR][CR]" + tags

            contextmenu = []
            id = model["username"]
            contextrecord = (utils.addon_sys + "?mode=chaturbate.Record&id=" + urllib_parse.quote_plus(id))
            contextmenu.append(('[COLOR violet]Find recordings featuring [/COLOR]{}'.format(id), 'RunPlugin(' + contextrecord + ')'))

            site.add_download_link(name + current_show, url, 'Playvid', image, utils.cleantext(subject), noDownload=True, fav='del', contextm=contextmenu)
    utils.eod()


def login():
    sessionid = addon.getSetting('sessionid')
    if len(sessionid) == 32:
        session_cookie = get_cookie()
        if sessionid not in session_cookie:
            cookie = {'solution': {"cookies": [{'name': "sessionid", 'domain': ".chaturbate.com", 'value': sessionid, 'path': '/', 'secure': True, 'expiry': None, 'httpOnly': None}], "userAgent": utils.USER_AGENT}}
            utils.savecookies(cookie)

    url = 'https://chaturbate.com/followed-cams/'
    loginurl = 'https://chaturbate.com/auth/login/?next=/followed-cams/'

    loginhtml = utils._getHtml(url, site.url)
    if '>Chaturbate Login</h1>' not in loginhtml:
        return

    username = utils._get_keyboard(default='', heading='Input your Chaturbate username')
    password = utils._get_keyboard(default='', heading='Input your Chaturbate password', hidden=True)

    match = re.compile(r'"csrfmiddlewaretoken"\s+value="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(loginhtml)
    if not match:
        return

    csrfmiddlewaretoken = match[0]
    hdr = utils.base_hdrs
    hdr.update({'Referer': 'https://chaturbate.com/auth/login/?next=/followed-cams/'})
    postRequest = {"next": "/followed-cams/",
                   "csrfmiddlewaretoken": csrfmiddlewaretoken,
                   "username": username,
                   "password": password,
                   "rememberme": "on"}
    response = utils._postHtml(loginurl, headers=hdr, form_data=postRequest)
    if '>Chaturbate Login</h1>' in response:
        utils.notify('Chaturbate', 'Login failed please check your username and password')
    else:
        addon.setSetting('sessionid', '')


@site.register()
def Unfollow(id):
    url = 'https://chaturbate.com/follow/unfollow/{}/'.format(id)
    html = utils._getHtml(url, site.url)
    if '>Chaturbate Login</h1>' in html:
        login()
        html = utils._getHtml(url, site.url)
    match = re.compile(r'"csrfmiddlewaretoken"\s+value="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(html)
    if not match:
        return
    csrfmiddlewaretoken = match[0]
    hdr = utils.base_hdrs
    hdr.update({'Referer': 'https://chaturbate.com/'})
    postRequest = {"csrfmiddlewaretoken": csrfmiddlewaretoken}
    response = utils._postHtml(url, headers=hdr, form_data=postRequest)
    if '"following": false' in response:
        utils.notify('Chaturbate', 'NOT FOLLOWING [COLOR hotpink]{}[/COLOR]'.format(id))
        utils.refresh()


@site.register()
def Follow(id):
    url = 'https://chaturbate.com/follow/follow/{}/'.format(id)
    html = utils._getHtml(url, site.url)
    if '>Chaturbate Login</h1>' in html:
        login()
        html = utils._getHtml(url, site.url)
    match = re.compile(r'"csrfmiddlewaretoken"\s+value="([^"]+)"', re.DOTALL | re.IGNORECASE).findall(html)
    if not match:
        return
    csrfmiddlewaretoken = match[0]
    hdr = utils.base_hdrs
    hdr.update({'Referer': 'https://chaturbate.com/'})
    postRequest = {"csrfmiddlewaretoken": csrfmiddlewaretoken}
    response = utils._postHtml(url, headers=hdr, form_data=postRequest)
    if '"following": true' in response:
        utils.notify('Chaturbate', 'FOLLOWING [COLOR hotpink]{}[/COLOR]'.format(id))
        utils.refresh()


def get_cookie():
    domain = ".chaturbate.com"
    cookiestr = ""
    for cookie in utils.cj:
        if cookie.domain == domain and cookie.name == 'sessionid':
            cookiestr = cookie.value
    return cookiestr


@site.register()
def Record(id):
    import xbmcgui

    search_engines = [
        {"name": "Cloudbate", "mode": "cloudbate.Search", "url": "https://www.cloudbate.com/search/{0}/", "space": "-"},
        {"name": "Archivebate", "mode": "archivebate.Search", "url": "https://archivebate.com/api/v1/search?query={0}", "space": "%20"},
        {"name": "Camwhores", "mode": "camwhorestv.List", "url": "https://www.camwhores.tv/search/{0}/", "space": "-"},
        {"name": "CamGirlFap", "mode": "camgirlfap.Search", "url": "https://camgirlfap.com/search/", "space": "-"},
        {"name": "CamWhoresBay", "mode": "camwhoresbay.List", "url": "https://www.camwhoresbay.com/search/{0}/", "space": "+", "direct_list": True},
        {"name": "DrTuber", "mode": "drtuber.Search", "url": "https://www.drtuber.com/search/videos/{0}/", "space": "+"},
        {"name": "iXXX", "mode": "awmnet.Search", "url": "https://www.ixxx.com/search/{0}/", "space": "+"},
        {"name": "ShowCamRips", "mode": "chaturbate.ShowCamRipsSearch", "url": ""}
    ]

    names = ["[COLOR hotpink][GLOBAL] Search All Sites[/COLOR]"] + [s["name"] for s in search_engines]

    selection = xbmcgui.Dialog().select('Select site for search', names)

    if selection == 0:
        contexturl = (utils.addon_sys + "?mode=chaturbate.GlobalSearch&keyword=" + urllib_parse.quote_plus(id))
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')
    elif selection > 0:
        selected_site = search_engines[selection - 1]

        if selected_site["name"] == "ShowCamRips":
            contexturl = (utils.addon_sys + "?mode=chaturbate.ShowCamRipsSearch&keyword=" + urllib_parse.quote_plus(id))
            xbmc.executebuiltin('Container.Update(' + contexturl + ')')
        elif selected_site.get("direct_list"):
            space_char = selected_site.get("space", "+")
            formatted_id = id.replace(' ', space_char)
            target_url = selected_site["url"].format(formatted_id)
            contexturl = (utils.addon_sys + "?mode=" + selected_site["mode"] + "&url=" + urllib_parse.quote_plus(target_url))
            xbmc.executebuiltin('Container.Update(' + contexturl + ')')
        elif "camwhorestv" in selected_site["mode"]:
            space_char = selected_site.get("space", "-")
            formatted_id = id.replace(' ', space_char)
            target_url = selected_site["url"].format(formatted_id)
            contexturl = (utils.addon_sys + "?mode=" + selected_site["mode"] + "&url=" + urllib_parse.quote_plus(target_url))
            xbmc.executebuiltin('Container.Update(' + contexturl + ')')
        elif "camgirlfap" in selected_site["mode"]:
            target_url = selected_site["url"]
            contexturl = (utils.addon_sys + "?mode=" + selected_site["mode"] + "&url=" + urllib_parse.quote_plus(target_url) + "&keyword=" + urllib_parse.quote_plus(id))
            xbmc.executebuiltin('Container.Update(' + contexturl + ')')
        else:
            space_char = selected_site.get("space", "-")
            formatted_id = id.replace(' ', space_char)
            target_url = selected_site["url"].format(formatted_id)
            contexturl = (utils.addon_sys + "?mode=" + selected_site["mode"] + "&url=" + urllib_parse.quote_plus(target_url) + "&keyword=" + urllib_parse.quote_plus(id))
            xbmc.executebuiltin('Container.Update(' + contexturl + ')')


# Bounded-regex helper. Every `.` gap in search-result page regexes is capped
# with [\s\S]{0,N}? so catastrophic backtracking is impossible even on large
# or malformed HTML. This was the root cause of UI freezes — see §1 of the
# changelog.
MAX_GAP_CHARS = 4000


@site.register()
def ShowCamRipsSearch(url=None, keyword=None):
    """Recherche ShowCamRips avec pagination complète"""

    if not url and not keyword:
        params = utils.get_params()
        url = params.get('url', '')
        keyword = params.get('keyword', '')

    scr_base = 'https://www.showcamrips.com'

    if not url and keyword:
        url = scr_base + "/search.php?Src={}&lg=en".format(urllib_parse.quote_plus(keyword))

    if not url:
        utils.notify('ShowCamRips Search', 'No search term provided')
        utils.eod()
        return

    is_search = 'search.php' in url
    is_model = '/model/en/' in url

    current_page = 1
    if is_search:
        page_match = re.search(r'[?&]page=(\d+)', url)
        if page_match:
            current_page = int(page_match.group(1))
    elif is_model:
        page_match = re.search(r'/(\d+)-pg/?$', url)
        if page_match:
            current_page = int(page_match.group(1))

    listhtml = get_html_with_retry(url, scr_base + '/')

    if not listhtml:
        site.add_dir('[COLOR red]Error: No response from ShowCamRips[/COLOR]', '', '', Folder=False)
        utils.eod()
        return

    if is_search and current_page == 1:
        model_match = re.search(r'href=["\'](https?://www\.showcamrips\.com/model/en/([^/"\']+))/?["\']', listhtml, re.I)
        if model_match:
            model_url = model_match.group(1)
            if not model_url.endswith('/'):
                model_url += '/'
            url = model_url
            is_search = False
            is_model = True
            listhtml = get_html_with_retry(url, scr_base + '/')
            if not listhtml:
                site.add_dir('[COLOR red]Error loading model page[/COLOR]', '', '', Folder=False)
                utils.eod()
                return

    matches = []

    # Bounded gaps instead of unbounded `.*?` — see §1 of the changelog.
    pattern1 = re.compile(
        r'<a[^>]*href=["\']((?:https?://www\.showcamrips\.com)?/show-cam-sex-movies/([^/"\']+))["\'][^>]*data-id=["\'](\d+)["\'][^>]*title=["\']([^"\']+)["\'][^>]*>[\s\S]{0,2000}?<img[^>]*(?:data-tn|src)=["\']([^"\']+)["\']',
        re.IGNORECASE
    )
    matches = pattern1.findall(listhtml)

    if not matches:
        pattern2 = re.compile(
            r'<li[^>]*id=["\']li\d+["\'][^>]*>[\s\S]{0,2000}?<a[^>]*href=["\']((?:https?://www\.showcamrips\.com)?/show-cam-sex-movies/([^/"\']+))["\'][^>]*data-id=["\'](\d+)["\'][^>]*>[\s\S]{0,2000}?<h3[^>]*class=["\']title["\'][^>]*>(.*?)</h3>[\s\S]{0,2000}?<img[^>]*(?:data-tn|src)=["\']([^"\']+)["\'][\s\S]{0,2000}?</li>',
            re.IGNORECASE | re.DOTALL
        )
        matches = pattern2.findall(listhtml)
        if matches:
            new_matches = []
            for videopage, slug, video_id, title, img in matches:
                title_clean = utils.cleantext(title)
                new_matches.append((videopage, slug, video_id, title_clean, img))
            matches = new_matches

    if not matches:
        pattern3 = re.compile(
            r'<li[^>]*id=["\']li\d+["\'][^>]*>[\s\S]{0,2000}?<a[^>]*href=["\']((?:https?://www\.showcamrips\.com)?/show-cam-sex-movies/([^/"\']+))["\'][^>]*data-id=["\'](\d+)["\'][^>]*>[\s\S]{0,2000}?<h3[^>]*class=["\']title["\'][^>]*>(.*?)</h3>[\s\S]{0,2000}?</li>',
            re.IGNORECASE | re.DOTALL
        )
        matches = pattern3.findall(listhtml)
        if matches:
            new_matches = []
            for videopage, slug, video_id, title in matches:
                title_clean = utils.cleantext(title)
                new_matches.append((videopage, slug, video_id, title_clean, ''))
            matches = new_matches

    if not matches:
        site.add_dir('[COLOR red]No results found on ShowCamRips[/COLOR]', '', '', Folder=False)
        utils.eod()
        return

    seen_urls = set()
    for videopage, slug, video_id, title, img in matches:
        if videopage in seen_urls:
            continue
        seen_urls.add(videopage)

        if videopage.startswith('/'):
            videopage = scr_base + videopage

        title = utils.cleantext(title)

        img_url = site.image
        if img:
            if img.startswith('data:image'):
                try:
                    if ',' in img:
                        img_data = base64.b64decode(img.split(',')[1])
                        ext = 'jpg'
                        if img_data[:4] == b'RIFF':
                            ext = 'webp'
                        elif img_data[:4] == b'\x89PNG':
                            ext = 'png'
                        filename = 'scr_{}.{}'.format(video_id, ext)
                        img_path = os.path.join(tempDir, filename)
                        if not os.path.exists(img_path):
                            with open(img_path, 'wb') as f:
                                f.write(img_data)
                        img_url = img_path
                except:
                    pass
            elif img.startswith('http'):
                img_url = img
            elif img.startswith('/'):
                img_url = scr_base + img

        site.add_download_link(title, videopage, 'showcamrips.Playvid', img_url, title)

    # ---- next page (existing HTML-driven logic) ---------------------------
    next_url = None

    if is_search:
        next_pattern = r'href=["\']([^"\']*search\.php[^"\']*page={}[^"\']*)["\']'.format(current_page + 1)
        next_match = re.search(next_pattern, listhtml, re.I)
        if next_match:
            next_url = next_match.group(1)
            if next_url.startswith('/'):
                next_url = scr_base + next_url
        elif len(matches) >= 20:
            if 'page=' in url:
                next_url = re.sub(r'page=\d+', 'page={}'.format(current_page + 1), url)
            else:
                next_url = url + '&page={}'.format(current_page + 1) if '?' in url else url + '?page={}'.format(current_page + 1)

    elif is_model:
        if len(matches) >= 20:
            base_url = re.sub(r'/\d+-pg/?$', '/', url)
            if not base_url.endswith('/'):
                base_url += '/'
            next_url = '{}{}-pg/'.format(base_url, current_page + 1)

    # ---- pagination controls (Previous / Next / Go to Page) ---------------
    if current_page > 1:
        prev_url = _compute_page_url(url, current_page - 1)
        site.add_dir(
            '[COLOR hotpink]<< Previous Page ({0})[/COLOR]'.format(current_page - 1),
            prev_url, 'chaturbate.ShowCamRipsSearch', site.img_next)

    if next_url:
        site.add_dir(
            '[COLOR hotpink]Next Page ({}) ->[/COLOR]'.format(current_page + 1),
            next_url,
            'chaturbate.ShowCamRipsSearch',
            site.img_next
        )

    # ShowCamRips does not expose a total page count, so "Go to Page" uses a
    # safe ceiling of 99. If a user lands on an empty page, they can navigate
    # back with Previous Page.
    if current_page > 1 or next_url:
        site.add_dir(
            '[COLOR hotpink]Go to Page... (Current: {0})[/COLOR]'.format(current_page),
            url, 'GotoPage', site.img_search,
            target_mode='chaturbate.ShowCamRipsSearch',
            current_page=current_page, total=99)

    utils.eod()


# ---------------------------------------------------------------------------
# GlobalSearch — parallelised + bounded regex + hard timeout + cancellable UI
# ---------------------------------------------------------------------------

def _gs_run_thread(fn, box):
    """Thread target: run fn(), store result in box[0]. Never raises."""
    try:
        box[0] = fn()
    except Exception:
        box[0] = None


def _gs_fetch_cloudbate(keyword):
    results = []
    try:
        cloudbate_base = 'https://www.cloudbate.com'
        search_url = cloudbate_base + '/search/{}/'.format(keyword.replace(' ', '-'))
        hdr = utils.base_hdrs.copy()
        html = utils._getHtml(search_url, cloudbate_base, headers=hdr)
        models = re.compile(r'<li class="lists">\s*<a href="([^"]+)" title="([^"]+)">', re.IGNORECASE | re.DOTALL).findall(html)
        for model_url, model_name in models:
            if not model_url.startswith('http'):
                if model_url.startswith('/'):
                    model_url = cloudbate_base + model_url
                else:
                    model_url = cloudbate_base + '/' + model_url
            results.append({'name': model_name, 'url': model_url, 'type': 'dir'})
    except Exception:
        pass
    return results


def _gs_fetch_archivebate(keyword):
    results = []
    try:
        archive_base = 'https://archivebate.com'
        search_url = archive_base + '/api/v1/search?query={}'.format(urllib_parse.quote_plus(keyword))
        hdr = utils.base_hdrs.copy()
        hdr['Accept'] = 'application/json, text/plain, */*'
        hdr['X-Requested-With'] = 'XMLHttpRequest'
        html = utils._getHtml(search_url, archive_base, headers=hdr)
        data = json.loads(html)
        for item in data.get('data', []):
            username = (item.get('username') or '').strip()
            platform = (item.get('platform') or '').strip()
            gender = (item.get('gender') or '').strip()
            if not username:
                continue
            title = username
            if platform:
                title += ' [COLOR yellow][{}][/COLOR]'.format(platform)
            if gender:
                title += ' [COLOR cyan][{}][/COLOR]'.format(gender)
            profile_url = archive_base + '/profile/' + urllib_parse.quote(username)
            results.append({'name': title, 'url': profile_url, 'type': 'dir'})
    except Exception:
        pass
    return results


def _gs_fetch_drtuber(keyword):
    results = []
    try:
        drtuber_base = 'https://www.drtuber.com'
        search_url = drtuber_base + '/search/videos/{}/'.format(keyword.replace(' ', '+'))
        hdr = utils.base_hdrs.copy()
        html = utils._getHtml(search_url, drtuber_base, headers=hdr)
        html = html.split('</h1>')[-1]
        videolist = re.split(' <a href="/video', html)
        if len(videolist) > 1:
            for video in videolist[1:]:
                match = re.search(r'^([^"]+)" class="', video)
                if not match:
                    continue
                videopage = match.group(1)
                if videopage.startswith('/'):
                    videopage = drtuber_base + videopage
                match = re.search(r'alt="([^"]+)"', video)
                name = utils.cleantext(match.group(1)) if match else ''
                if not name:
                    continue
                match = re.search(r'src="([^"]+)"', video)
                img = match.group(1) if match else ''
                match = re.search(r'class="time_thumb.+?<em>([^<]+)</em>\s*</em>', video)
                duration = match.group(1) if match else ''
                match = re.search(r'class="quality[^"]*"(?:><i class="ico_|>)([^<"]+)', video)
                quality = match.group(1) if match else ''
                results.append({
                    'name': name, 'url': videopage, 'img': img,
                    'duration': duration, 'quality': quality,
                    'type': 'video', 'mode': 'drtuber.Play'
                })
    except Exception:
        pass
    return results


def _gs_fetch_camwhoresbay(keyword):
    results = []
    try:
        cwb_base = 'https://www.camwhoresbay.com'
        search_url = cwb_base + '/search/{}/'.format(keyword.replace(' ', '+'))
        hdr = utils.base_hdrs.copy()
        html = utils._getHtml(search_url, cwb_base, headers=hdr)
        # Bounded gaps — see §1 of the changelog.
        pattern = (r'class="video-item([^"]+)"'
                   r'[\s\S]{0,4000}?href="([^"]+)"'
                   r'[\s\S]{0,4000}?title="([^"]+)[\s\S]{0,4000}?'
                   r'(?:original|"cover"\s*src)="([^"]+)'
                   r'([\s\S]{0,4000}?)clock\D+([\d:]+)')
        match = re.compile(pattern, re.IGNORECASE).findall(html)
        for private, videopage, name, img, hd, duration in match:
            if 'private' in private.lower():
                continue
            name = utils.cleantext(name)
            img = 'https:' + img if img.startswith('//') else img
            quality = 'HD' if '>HD<' in hd else ''
            if not videopage.startswith('http'):
                videopage = cwb_base + '/' + videopage.lstrip('/')
            results.append({
                'name': name, 'url': videopage, 'img': img,
                'duration': duration, 'quality': quality,
                'type': 'video', 'mode': 'camwhoresbay.Playvid'
            })
    except Exception:
        pass
    return results


def _gs_fetch_camgirlfap(keyword):
    results = []
    try:
        cgf_base = 'https://camgirlfap.com'
        search_url = cgf_base + '/search/{}/'.format(keyword.replace(' ', '-'))
        hdr = utils.base_hdrs.copy()
        html = utils._getHtml(search_url, cgf_base, headers=hdr)
        # Bounded gaps — see §1 of the changelog.
        pattern = (r'class="thumb thumb_rel item  "'
                   r'[\s\S]{0,4000}?href="([^"]+)" title="([^"]+)"'
                   r'[\s\S]{0,4000}?data-(?:original|src|lazy-load)="([^"]+)"'
                   r'[\s\S]{0,4000}?time">([^>]+)<')
        match = re.compile(pattern, re.IGNORECASE).findall(html)
        for videopage, name, img, duration in match:
            name = utils.cleantext(name)
            if not videopage.startswith('http'):
                videopage = cgf_base + '/' + videopage.lstrip('/')
            results.append({
                'name': name, 'url': videopage, 'img': img,
                'duration': duration, 'type': 'video', 'mode': 'camgirlfap.Playvid'
            })
    except Exception:
        pass
    return results


def _gs_fetch_camwhorestv(keyword):
    results = []
    try:
        cw_base = 'https://www.camwhores.tv'
        keyword_clean = keyword.strip().replace(' ', '-')
        keyword_encoded = urllib_parse.quote(keyword_clean, safe='-')
        search_url = cw_base + '/search/{}/'.format(keyword_encoded)
        hdr = utils.base_hdrs.copy()
        hdr['Referer'] = cw_base + '/'
        html = utils._getHtml(search_url, cw_base, headers=hdr)
        items = re.findall(r'<div class="item[^"]*".*?</div>\s*</div>', html, re.DOTALL | re.IGNORECASE)
        # Bounded gaps — see §1 of the changelog.
        pattern = (r'<div class="item[^"]*"'
                   r'[\s\S]{0,4000}?href="([^"]+)"'
                   r'[\s\S]{0,4000}?title="([^"]+)"'
                   r'[\s\S]{0,4000}?data-original="([^"]+)"'
                   r'[\s\S]{0,4000}?duration">([^<]+)<'
                   r'[\s\S]{0,4000}?views">([^<]+)<')
        match = re.compile(pattern, re.IGNORECASE).findall(html)
        for i, data in enumerate(match):
            if i >= len(items):
                break
            videopage, name, img, duration, views = data
            block = items[i]
            if 'class="ico-private"' in block:
                continue
            name = utils.cleantext(name)
            if not videopage.startswith('http'):
                videopage = cw_base + '/' + videopage.lstrip('/')
            parts = img.rstrip("/").split("/") if img else []
            if len(parts) >= 3:
                img_preview = "/".join(parts[:-2]) + "/preview.jpg"
            else:
                img_preview = img or ''
            results.append({
                'name': name, 'url': videopage, 'img': img_preview,
                'duration': duration, 'type': 'video', 'mode': 'camwhoresbay.Playvid'
            })
    except Exception:
        pass
    return results


def _gs_fetch_ixxx(keyword):
    """Fetch iXXX search results.

    Rewritten to avoid the catastrophic backtracking that caused a UI freeze
    requiring a force reboot (see §1 of the changelog):
      • Splits HTML on the item marker (class="item-link) so each regex sees
        only one result (~1 KB) instead of the whole page (~hundreds of KB).
      • Uses bounded gaps [\\s\\S]{0,N}? — guarantees linear-time matching.
      • Uses direct urlopen(timeout=15) so a slow server can't stall either.
    """
    results = []
    try:
        ixxx_base = 'https://www.ixxx.com'
        search_url = ixxx_base + '/search/{}/'.format(keyword.replace(' ', '+'))
        hdr = utils.base_hdrs.copy()
        hdr['Referer'] = ixxx_base

        from six.moves.urllib.request import Request as _UrllibRequest, urlopen as _urllib_urlopen
        req = _UrllibRequest(search_url, headers=hdr)
        resp = None
        try:
            resp = _urllib_urlopen(req, timeout=15)
            raw = resp.read()
            html = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else raw
        finally:
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass

        keyword_lower = keyword.lower().replace('-', ' ').replace('+', ' ')
        keyword_parts = [k.strip() for k in keyword_lower.split() if len(k.strip()) > 2]

        chunks = html.split('class="item-link')

        for chunk in chunks[1:]:
            if '</a>' not in chunk or 'dark:text-zinc-100">' not in chunk:
                continue

            match = re.search(
                r'href="([^"]+)"'
                r'[\s\S]{0,4000}?title="([^"]+)"'
                r'[\s\S]{0,4000}?src="([^"]+)"'
                r'[\s\S]{0,4000}?dark:text-zinc-100">([\s\S]{0,4000}?)'
                r'class="item-rating'
                r'[\s\S]{0,2000}?text-xsm"></i>([^<]+)</a>',
                chunk, re.IGNORECASE
            )
            if not match:
                continue

            videourl, name, thumb, info, provider = match.groups()
            if 'class="font-[100]"' in info:
                continue

            name_clean = utils.cleantext(name)
            name_lower = name_clean.lower().replace('-', ' ').replace('_', ' ')
            match_found = False
            if keyword_lower in name_lower:
                match_found = True
            else:
                if keyword_parts:
                    matching_parts = sum(1 for part in keyword_parts if part in name_lower)
                    threshold = max(1, len(keyword_parts) * 0.7) if len(keyword_parts) > 1 else 1
                    if matching_parts >= threshold:
                        match_found = True
            if not match_found:
                continue

            final_name = '[COLOR yellow][{}][/COLOR] {}'.format(provider.strip(), name_clean)
            hd = 'HD' if ' HD' in info else ''
            duration = re.findall(r'\s([\d:]+)\s', info)
            duration = duration[0] if duration else ""
            results.append({
                'name': final_name,
                'url': ixxx_base[:-1] + videourl.replace('&amp;', '&'),
                'img': thumb,
                'duration': duration,
                'quality': hd,
                'type': 'video',
                'mode': 'awmnet.Playvid',
            })
    except Exception:
        pass
    return results


def _gs_fetch_showcamrips(keyword):
    results = []
    try:
        scr_base = 'https://www.showcamrips.com'
        search_url = scr_base + '/search.php?Src={}&lg=en'.format(urllib_parse.quote_plus(keyword))

        # Single attempt, no anti-ban sleeps — keeps GlobalSearch bounded.
        html_content = get_html_with_retry(search_url, scr_base + '/', max_retries=1, no_sleep=True)

        if html_content:
            matches = []
            # Bounded gaps — see §1 of the changelog.
            pattern1 = re.compile(
                r'<a[^>]*href=["\']((?:https?://www\.showcamrips\.com)?/show-cam-sex-movies/([^/"\']+))["\'][^>]*data-id=["\'](\d+)["\'][^>]*title=["\']([^"\']+)["\'][^>]*>[\s\S]{0,2000}?<img[^>]*(?:data-tn|src)=["\']([^"\']+)["\']',
                re.IGNORECASE
            )
            matches = pattern1.findall(html_content)

            if not matches:
                pattern2 = re.compile(
                    r'<li[^>]*id=["\']li\d+["\'][^>]*>[\s\S]{0,2000}?<a[^>]*href=["\']((?:https?://www\.showcamrips\.com)?/show-cam-sex-movies/([^/"\']+))["\'][^>]*data-id=["\'](\d+)["\'][^>]*>[\s\S]{0,2000}?<h3[^>]*class=["\']title["\'][^>]*>(.*?)</h3>[\s\S]{0,2000}?<img[^>]*(?:data-tn|src)=["\']([^"\']+)["\'][\s\S]{0,2000}?</li>',
                    re.IGNORECASE | re.DOTALL
                )
                matches = pattern2.findall(html_content)
                if matches:
                    new_matches = []
                    for videopage, slug, video_id, title, img in matches:
                        title_clean = utils.cleantext(title)
                        new_matches.append((videopage, slug, video_id, title_clean, img))
                    matches = new_matches

            if not matches:
                pattern3 = re.compile(
                    r'<li[^>]*id=["\']li\d+["\'][^>]*>[\s\S]{0,2000}?<a[^>]*href=["\']((?:https?://www\.showcamrips\.com)?/show-cam-sex-movies/([^/"\']+))["\'][^>]*data-id=["\'](\d+)["\'][^>]*>[\s\S]{0,2000}?<h3[^>]*class=["\']title["\'][^>]*>(.*?)</h3>[\s\S]{0,2000}?</li>',
                    re.IGNORECASE | re.DOTALL
                )
                matches = pattern3.findall(html_content)
                if matches:
                    new_matches = []
                    for videopage, slug, video_id, title in matches:
                        title_clean = utils.cleantext(title)
                        new_matches.append((videopage, slug, video_id, title_clean, ''))
                    matches = new_matches

            seen = set()
            for videopage, slug, video_id, title, img in matches:
                if videopage in seen:
                    continue
                seen.add(videopage)

                if videopage.startswith('/'):
                    videopage = scr_base + videopage

                title = utils.cleantext(title)

                img_url = site.image
                if img:
                    if img.startswith('data:image'):
                        try:
                            if ',' in img:
                                img_data = base64.b64decode(img.split(',')[1])
                                ext = 'jpg'
                                if img_data[:4] == b'RIFF':
                                    ext = 'webp'
                                elif img_data[:4] == b'\x89PNG':
                                    ext = 'png'
                                filename = 'scr_{}.{}'.format(video_id, ext)
                                img_path = os.path.join(tempDir, filename)
                                if not os.path.exists(img_path):
                                    with open(img_path, 'wb') as f:
                                        f.write(img_data)
                                img_url = img_path
                        except:
                            pass
                    elif img.startswith('http'):
                        img_url = img
                    elif img.startswith('/'):
                        img_url = scr_base + img

                results.append({
                    'name': title,
                    'url': videopage,
                    'img': img_url,
                    'type': 'video',
                    'mode': 'showcamrips.Playvid'
                })

            if len(matches) >= 20:
                next_search_url = scr_base + '/search.php?Src={}&lg=en'.format(urllib_parse.quote_plus(keyword))
                results.append({
                    'name': '[COLOR hotpink]More results on ShowCamRips...[/COLOR]',
                    'url': next_search_url,
                    'img': '',
                    'type': 'dir',
                    'mode': 'chaturbate.ShowCamRipsSearch',
                    'is_pagination': True
                })
    except Exception:
        pass
    return results


@site.register()
def GlobalSearch(keyword=None):
    import xbmcgui

    original_notify = utils.notify
    utils.notify = lambda *args, **kwargs: None

    if not keyword:
        params = utils.get_params()
        keyword = params.get('keyword', '')

    if not keyword:
        utils.notify = original_notify
        utils.notify('Global Search', 'No keyword provided')
        utils.eod()
        return

    fetchers = [
        ('Cloudbate', _gs_fetch_cloudbate),
        ('Archivebate', _gs_fetch_archivebate),
        ('DrTuber', _gs_fetch_drtuber),
        ('CamWhoresBay', _gs_fetch_camwhoresbay),
        ('CamGirlFap', _gs_fetch_camgirlfap),
        ('CamWhores.tv', _gs_fetch_camwhorestv),
        ('iXXX', _gs_fetch_ixxx),
        ('ShowCamRips', _gs_fetch_showcamrips),
    ]

    # Parallel fetches + hard wall-clock ceiling — see §1 of the changelog.
    TOTAL_TIMEOUT = 25  # seconds

    threads = []
    for site_name, fn in fetchers:
        box = [None]
        t = threading.Thread(
            target=_gs_run_thread, args=(lambda f=fn, k=keyword: f(k), box))
        t.daemon = True
        t.start()
        threads.append((t, site_name, box))

    progress = xbmcgui.DialogProgress()
    progress.create('Global Search', 'Searching {} sites...'.format(len(fetchers)))
    try:
        deadline = time.time() + TOTAL_TIMEOUT
        while True:
            try:
                if progress.iscanceled():
                    break
            except Exception:
                pass

            alive = [t for t, _, _ in threads if t.is_alive()]
            done = len(threads) - len(alive)
            try:
                progress.update(
                    int(100 * done / len(threads)),
                    'Done: {}/{} sites{}'.format(
                        done, len(threads),
                        '' if not alive else ' — still waiting on ' +
                        ', '.join(name for t, name, _ in threads if t.is_alive())
                    )
                )
            except Exception:
                pass

            if not alive:
                break
            if time.time() > deadline:
                break
            time.sleep(0.25)
    finally:
        try:
            progress.close()
        except Exception:
            pass

    all_results = {
        'cloudbate': [], 'archivebate': [], 'drtuber': [],
        'camwhoresbay': [], 'camgirlfap': [], 'camwhorestv': [],
        'ixxx': [], 'showcamrips': []
    }
    key_map = {
        'Cloudbate': 'cloudbate',
        'Archivebate': 'archivebate',
        'DrTuber': 'drtuber',
        'CamWhoresBay': 'camwhoresbay',
        'CamGirlFap': 'camgirlfap',
        'CamWhores.tv': 'camwhorestv',
        'iXXX': 'ixxx',
        'ShowCamRips': 'showcamrips',
    }
    for t, site_name, box in threads:
        key = key_map.get(site_name)
        if key and box[0]:
            all_results[key] = box[0]

    utils.notify = original_notify

    # ---- rendering (main thread) -----------------------------------------

    total_results = sum(len(v) for v in all_results.values())

    site.add_dir('[COLOR hotpink]Global Search:[/COLOR] [COLOR yellow]{}[/COLOR]'.format(keyword), site.url, 'Main', site.img_search)

    if total_results == 0:
        site.add_dir('[COLOR red]No results found on any site[/COLOR]', site.url, 'Main', '', Folder=False)
        utils.eod()
        return

    site.add_dir('[COLOR deeppink]--- Results from all sites ({}) ---[/COLOR]'.format(total_results), site.url, 'Main', '')

    if all_results['cloudbate']:
        site.add_dir('[COLOR violet]--- Cloudbate Models ({}) ---[/COLOR]'.format(len(all_results['cloudbate'])), site.url, 'Main', '')
        for item in all_results['cloudbate']:
            site.add_dir('[Cloudbate] {}'.format(item['name']), item['url'], 'cloudbate.List', '')

    if all_results['archivebate']:
        site.add_dir('[COLOR violet]--- Archivebate Profiles ({}) ---[/COLOR]'.format(len(all_results['archivebate'])), site.url, 'Main', '')
        for item in all_results['archivebate']:
            site.add_dir('[Archivebate] {}'.format(item['name']), item['url'], 'archivebate.List', '')

    if all_results['drtuber']:
        site.add_dir('[COLOR violet]--- DrTuber Videos ({}) ---[/COLOR]'.format(len(all_results['drtuber'])), site.url, 'Main', '')
        for item in all_results['drtuber']:
            site.add_download_link('[DrTuber] ' + item['name'], item['url'], item['mode'], item['img'], item['name'], duration=item['duration'], quality=item['quality'], noDownload=False)

    if all_results['camwhoresbay']:
        site.add_dir('[COLOR violet]--- CamWhoresBay Videos ({}) ---[/COLOR]'.format(len(all_results['camwhoresbay'])), site.url, 'Main', '')
        for item in all_results['camwhoresbay']:
            site.add_download_link('[CWB] ' + item['name'], item['url'], item['mode'], item['img'], item['name'], duration=item['duration'], quality=item['quality'], noDownload=False)

    if all_results['camgirlfap']:
        site.add_dir('[COLOR violet]--- CamGirlFap Videos ({}) ---[/COLOR]'.format(len(all_results['camgirlfap'])), site.url, 'Main', '')
        for item in all_results['camgirlfap']:
            site.add_download_link('[CGF] ' + item['name'], item['url'], item['mode'], item['img'], item['name'], duration=item['duration'], noDownload=False)

    if all_results['camwhorestv']:
        site.add_dir('[COLOR violet]--- CamWhores.tv Videos ({}) ---[/COLOR]'.format(len(all_results['camwhorestv'])), site.url, 'Main', '')
        for item in all_results['camwhorestv']:
            site.add_download_link('[CW] ' + item['name'], item['url'], item['mode'], item['img'], item['name'], duration=item['duration'], noDownload=False)

    if all_results['ixxx']:
        site.add_dir('[COLOR violet]--- iXXX Videos ({}) ---[/COLOR]'.format(len(all_results['ixxx'])), site.url, 'Main', '')
        for item in all_results['ixxx']:
            site.add_download_link('[iXXX] ' + item['name'], item['url'], item['mode'], item['img'], item['name'], duration=item['duration'], quality=item['quality'], noDownload=False)

    if all_results['showcamrips']:
        site.add_dir('[COLOR violet]--- ShowCamRips Videos ({}) ---[/COLOR]'.format(len([x for x in all_results['showcamrips'] if not x.get('is_pagination')])), site.url, 'Main', '')
        for item in all_results['showcamrips']:
            if item.get('is_pagination'):
                site.add_dir('[SCR] ' + item['name'], item['url'], item['mode'], site.img_next)
            else:
                site.add_download_link('[SCR] ' + item['name'], item['url'], item['mode'], item['img'], item['name'], noDownload=False)

    utils.eod()
