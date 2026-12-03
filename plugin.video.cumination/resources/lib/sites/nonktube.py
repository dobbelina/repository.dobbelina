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
import json
from resources.lib import utils
from resources.lib.adultsite import AdultSite
from six.moves import urllib_parse

site = AdultSite('nonktube', "[COLOR hotpink]NonkTube[/COLOR]", 'https://www.nonktube.com/', 'https://nonktube.com/wp-content/uploads/2026/11/nonktube-light.png', 'nonktube')


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + '?s=', 'Search', site.img_search)
    List(site.url)
    utils.eod()


def _get_api_settings(refresh=False):
    apikey = utils.addon.getSetting('nonktube_api_key')
    apihost = utils.addon.getSetting('nonktube_api_host')
    if not apikey or not apihost or refresh:
        html = utils._getHtml(site.url)

        match = re.compile(r'var\s+typesenseSettings\s*=\s*({.+?});', re.IGNORECASE | re.DOTALL).search(html)
        if match:
            typesense_settings = json.loads(match.group(1))
            apikey = typesense_settings.get('apiKey', '')
            apihost = typesense_settings.get('host', '') or apihost
            if apikey:
                utils.addon.setSetting('nonktube_api_key', apikey)
            if apihost:
                utils.addon.setSetting('nonktube_api_host', apihost)
        else:
            return None, None
    return apikey, apihost


@site.register()
def List(url, page=1):
    if not page:
        page = 1

    apikey, apihost = _get_api_settings()
    if not apikey or not apihost:
        apikey, apihost = _get_api_settings(refresh=True)

    if apikey and apihost:
        apiurl = 'https://{0}/multi_search?use_cache=true&x-typesense-api-key={1}'.format(apihost, apikey)
        json_data = {"searches":[{"query_by":"title,title__nl,title__de,title__es,title__pt,title__it,title__fr,original_set_id","num_typos":0,"min_len_1typo":100,"min_len_2typo":100,"typo_tokens_threshold":0,"drop_tokens_threshold":0,"split_join_tokens":False,"prioritize_exact_match":True,"prefix":True,"use_cache":True,"cache_ttl":300,"filter_curated_hits":True,"include_fields":"id,views,reference_id,title,teaser,slug,performers,price_download,length,trailer_webm,quality,teaser_blurred,blurred,blurred_thumb,scheduled_for_timestamp,price_download,price_stream_48_hours,price_stream_lifetime,channels,licenses,parent_slug","sort_by":"scheduled_for_timestamp:desc","highlight_full_fields":"title,title__nl,title__de,title__es,title__pt,title__it,title__fr,original_set_id","enable_analytics":False,"collection":"nonktube-com_videos_alias","q":"*","facet_by":"categories,director,genre,length,performers,production_year,quality,studio,tags","filter_by":"(status:=active && genre:=straight) && is_shorts:=false","max_facet_values":100,"page":page,"per_page":48,"enable_overrides":True}]}  # noqa
        if 'search' in url:
            json_data["searches"][0]["enable_analytics"] = True
            json_data["searches"][0]["analytics_tag"] = "search_page__videos__lang_en"
            json_data["searches"][0]["q"] = url.split('search:')[-1]

        if 'performer' in url:
            del json_data["searches"][0]["facet_by"]
            del json_data["searches"][0]["max_facet_values"]
            json_data["searches"][0]["filter_by"] = "(status:=active && genre:=straight) && is_shorts:=false && performers:=`{}`".format(url.split('performer:')[-1])

        try:
            data = utils.postHtml(apiurl, json_data=json_data)
        except Exception:
            apikey, apihost = _get_api_settings(refresh=True)
            apiurl = 'https://{0}/multi_search?use_cache=true&x-typesense-api-key={1}'.format(apihost, apikey)
            data = utils.postHtml(apiurl, json_data=json_data)

        jdata = json.loads(data) if data else {}
        results = jdata.get('results', [{}])[0]
        results_found = results.get('found', 0)
        if results_found == 0:
            utils.notify(msg='Nothing found')
            utils.eod()
            return

        hits = results.get('hits', [])
        for video in hits:
            slug = video.get('document', {}).get('slug', '')
            quality = video.get('document', {}).get('quality', '')
            img = video.get('document', {}).get('teaser', '')
            name = video.get('document', {}).get('title', '')
            length = video.get('document', {}).get('length', '')
            videourl = '{}video/{}/'.format(site.url, slug)

            performers = video.get('document', {}).get('performers', [])
            cm = []
            for performer in performers:
                cm.append(('Actor: {}'.format(performer), 'RunPlugin({0}?mode=nonktube.Related&url=performer:{1})'.format(utils.addon_sys, performer)))
            site.add_download_link(name, videourl, 'Playvid', img, name, duration=str(length), quality=quality, contextm=cm)

        if results_found > 0:
            lp = results_found // 48 + (1 if results_found % 48 > 0 else 0)
            lp_str = '/{0}'.format(lp)
        else:
            lp = 0
            lp_str = ''
        cm = [('Goto Page', 'RunPlugin({0}?mode=nonktube.GotoPage&url={1}&np={2}&lp={3})'.format(utils.addon_sys, urllib_parse.quote_plus(url), page, lp))]

        if page < lp:
            site.add_dir('[COLOR hotpink]Next Page[/COLOR] ({0}{1})'.format(page + 1, lp_str), url, 'List', site.img_next, page=page + 1, contextm=cm)

    utils.eod()


@site.register()
def GotoPage(url, np, lp):
    dialog = xbmcgui.Dialog()
    pg = dialog.numeric(0, 'Enter Page number')
    if pg:
        if int(lp) > 0 and int(pg) > int(lp):
            utils.notify(msg='Out of range!')
            return
        contexturl = (utils.addon_sys + "?mode=nonktube.List&url=" + urllib_parse.quote_plus(url) + "&page=" + str(pg))
        xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Related(url):
    contexturl = (utils.addon_sys + "?mode=nonktube.List&url=" + urllib_parse.quote_plus(url))
    xbmc.executebuiltin('Container.Update(' + contexturl + ')')


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
    else:
        url = "search:{0}".format(keyword)
        List(url)


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")

    videohtml = utils.getHtml(url, site.url)
    match = re.compile(r'sources\s*:\s*(\[[^\]]+\])', re.IGNORECASE | re.DOTALL).search(videohtml)
    if match:
        jdata = json.loads(match.group(1))
        sources = {jdata.get('label', ''): jdata.get('src', '') for jdata in jdata}
        try:
            videourl = utils.prefquality(sources, sort_by=lambda x: 2160 if x == '4k' else int(x.split('p')[0]), reverse=True)
        except:
            videourl = utils.selector('Select quality', sources, reverse=True)
        if videourl:
            vp.progress.update(75, "[CR]Loading video page[CR]")
            vp.play_from_direct_link(videourl)
