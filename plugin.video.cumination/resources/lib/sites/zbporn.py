# -*- coding: utf-8 -*-
"""
    Cumination
    Copyright (C) 2024 Team Cumination

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.
"""

import re

from resources.lib import utils
from resources.lib.adultsite import AdultSite

site = AdultSite('zbporn', '[COLOR hotpink]ZB Porn[/COLOR]', 'https://zbporn.com/', 'https://cdnth.zbporn.com/images/favicons/favicon-96x96.png', 'zbporn')

re_next = r'''<link\s+href="([^"]+)"\s+rel="next"'''
re_cat_card = r'<a class="th-image th-image-widescreen"'


@site.register(default_mode=True)
def Main():
    site.add_dir('[COLOR hotpink]Categories[/COLOR]', site.url + 'categories/', 'Categories', site.img_cat)
    site.add_dir('[COLOR hotpink]Most Popular[/COLOR]', site.url + 'most-popular/', 'List', site.img_cat)
    site.add_dir('[COLOR hotpink]Top Rated[/COLOR]', site.url + 'top-rated/', 'List', site.img_cat)
    site.add_dir('[COLOR hotpink]Search[/COLOR]', site.url + 'search/', 'Search', site.img_search)
    List(site.url + 'latest-updates/')


@site.register()
def List(url):
    listhtml = utils.getHtml(url, site.url)
    if not listhtml:
        utils.eod()
        return

    utils.videos_list(site, 'zbporn.Playvid', listhtml, r'<a class="th-image-link"',
                      r'''^\s*href="([^"]+)"''',
                      re_name=r'''<a class="th-row-title"[^>]+title="([^"]*)"''',
                      re_img=r'''<img[^>]+src="([^"]+)"''',
                      re_duration=r'''<span class="th-duration"[^>]*>([^<]+)<''')
    utils.next_page(site, 'List', listhtml, re_next)
    utils.eod()


@site.register()
def Categories(url):
    listhtml = utils.getHtml(url, site.url)
    if not listhtml:
        utils.eod()
        return

    seen = set()
    for chunk in listhtml.split(re_cat_card)[1:]:
        href = re.search(r'href="([^"]+)"', chunk)
        title = re.search(r'<a class="th-title"[^>]*>([^<]+)<', chunk)
        if not href or not title:
            continue
        cat_url = href.group(1)
        if cat_url in seen or '/categories/' not in cat_url:
            continue
        seen.add(cat_url)
        img = re.search(r'<img[^>]+src="([^"]+)"', chunk)
        site.add_dir(utils.cleantext(title.group(1)), cat_url, 'List', img.group(1) if img else site.img_cat)
    utils.eod()


@site.register()
def Search(url, keyword=None):
    if not keyword:
        site.search_dir(url, 'Search')
        return
    List('{0}search/{1}/'.format(site.url, keyword.replace(' ', '-')))


@site.register()
def Playvid(url, name, download=None):
    vp = utils.VideoPlayer(name, download)
    vp.progress.update(25, "[CR]Loading video page[CR]")
    vpage = utils.getHtml(url, site.url)
    if not vpage:
        vp.progress.close()
        return
    vp.play_from_kt_player(vpage, url)
