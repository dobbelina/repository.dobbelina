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

import os.path
import sys
import socket
import importlib
import six

from kodi_six import xbmc, xbmcplugin, xbmcaddon, xbmcvfs

from resources.lib import basics
from resources.lib.url_dispatcher import URL_Dispatcher
from resources.lib import utils
from resources.lib import favorites
from resources.lib import pin
from resources.lib.adultsite import AdultSite
from resources.lib.sites import *  # noqa

socket.setdefaulttimeout(60)

addon = basics.addon
content = 'movies' if addon.getSetting('content') == '0' else 'videos'
xbmcplugin.setContent(basics.addon_handle, content)
addon = xbmcaddon.Addon()
TRANSLATEPATH = xbmcvfs.translatePath if six.PY3 else xbmc.translatePath
progress = utils.progress
dialog = utils.dialog

url_dispatcher = URL_Dispatcher('main')

if addon.getSetting('custom_sites') == 'true':
    sys.path.append(basics.customSitesDir)
    for module_name in favorites.enabled_custom_sites():
        try:
            importlib.import_module(module_name)
        except Exception as e:
            utils.kodilog('{0} {1}: {2}'.format(utils.i18n('err_custom'), module_name, e))
            favorites.disable_custom_site_by_module(module_name)
            title = favorites.get_custom_site_title_by_module(module_name)
            utils.textBox(utils.i18n('disable_custom'), '{0}:[CR]{1}'.format(utils.i18n('custom_msg'), title))


@url_dispatcher.register()
def INDEX():
    url_dispatcher.add_dir('[COLOR white]{}[/COLOR]'.format(utils.i18n('sites')), '', 'site_list',
                           basics.cum_image('cum-sites.png'), '', list_avail=False)
    url_dispatcher.add_dir('[COLOR white]{}[/COLOR]'.format(utils.i18n('fav_videos')), '1', 'favorites.List',
                           basics.cum_image('cum-favorites.png'), '', list_avail=False)
    download_path = addon.getSetting('download_path')
    if download_path != '' and xbmcvfs.exists(download_path):
        url_dispatcher.add_dir('[COLOR white]{}[/COLOR]'.format(utils.i18n('dnld_folder')), download_path, 'OpenDownloadFolder',
                               basics.cum_image('cum-downloads.png'), '', list_avail=False)

    url_dispatcher.add_dir('[COLOR white]{}[/COLOR]'.format(utils.i18n('custom_list')), '', 'favorites.create_custom_list', basics.cum_image('cum-custom.png'), '', list_avail=False)
    for rowid, name in favorites.get_custom_lists():
        url_dispatcher.add_dir(name, str(rowid), 'favorites.load_custom_list', basics.cum_image('cum-mylist.png'), list_avail=False, custom_list=True)
    favorites.load_custom_list('main')
    url_dispatcher.add_dir('[COLOR white]{}[/COLOR]'.format(utils.i18n('clear_cache')), '', 'utils.clear_cache',
                           basics.cum_image('cum-cache.png'), '', '', list_avail=False)

    utils.eod(basics.addon_handle, False)


@url_dispatcher.register()
def manage_hidden_sites():
    import xbmcgui
    hidden = set(s for s in utils.addon.getSetting('hidden_sites').split(',') if s)
    all_sites = sorted(AdultSite.get_sites(), key=lambda y: y.get_clean_title().lower())
    names = [s.get_clean_title() for s in all_sites]
    preselect = [i for i, s in enumerate(all_sites) if s.name in hidden]
    sel = xbmcgui.Dialog().multiselect('Select sites to HIDE', names, preselect=preselect)
    if sel is not None:
        new_hidden = ','.join(all_sites[i].name for i in sel)
        utils.addon.setSetting('hidden_sites', new_hidden)
        xbmc.executebuiltin('Container.Refresh')


@url_dispatcher.register()
def site_list():
    hidden = set(s for s in utils.addon.getSetting('hidden_sites').split(',') if s)
    url_dispatcher.add_dir('[COLOR hotpink]Manage hidden sites ({})[/COLOR]'.format(len(hidden)), '', 'manage_hidden_sites', '', '', list_avail=False)
    custom_listitems = favorites.get_custom_listitems()
    custom_listitems_dict = {}
    for x in custom_listitems:
        custom_listitems_dict[x[0]] = x[1]
    for x in sorted(AdultSite.get_sites(), key=lambda y: y.get_clean_title().lower(), reverse=False):
        if x.name in hidden:
            continue
        if x.custom:
            utils.kodilog('{0}: {1}'.format(utils.i18n('list_custom'), x.title), xbmc.LOGDEBUG)
        title = x.title
        if title in custom_listitems_dict.keys():
            title = '{} [COLOR red]{}[/COLOR]'.format(title, ''.ljust(custom_listitems_dict[title], '*'))
        url_dispatcher.add_dir(title, x.url, x.default_mode, x.image, about=x.about, custom=x.custom)
    utils.eod(basics.addon_handle, False)


@url_dispatcher.register()
def OpenDownloadFolder(url):
    xbmc.executebuiltin('Dialog.Close(busydialog, true)')
    xbmc.sleep(100)
    xbmc.executebuiltin('ActivateWindow(Videos, ' + url + ')')


@url_dispatcher.register()
def smrSettings():
    import resolveurl
    resolveurl.display_settings()


@url_dispatcher.register()
def openLogUploader():
    from resources.lib.jsonrpc import check_addon
    if check_addon('script.kodi.loguploader'):
        xbmc.executebuiltin("RunScript(script.kodi.loguploader)")
    else:
        dialog.ok('Kodi Logfile Uploader', 'Installing Kodi Logfile Uploader unsuccesful\nPlease install it manually from the Kodi repository')


@url_dispatcher.register()
def about_site(name, about, custom):
    heading = '{0} {1}'.format(utils.i18n('about'), name)
    dir = basics.customSitesDir if custom else basics.aboutDir
    with open(TRANSLATEPATH(os.path.join(dir, '{}.txt'.format(about)))) as f:
        announce = f.read()
    utils.textBox(heading, announce)


def change():
    version = addon.getAddonInfo('version')
    if addon.getSetting('changelog_seen_version') == version or not os.path.isfile(basics.changelog):
        return
    addon.setSetting('changelog_seen_version', version)        
    # Thumbnail cleanup start ------------------------    
    # try:
        # from resources.lib import thumbnail_clean
        # thumbnail_clean.clear_cumination_image_cache()
    # except Exception as e:
        # utils.kodilog('Failed to run thumbnail cleanup: {}'.format(e))
    # Thumbnail cleanup end ------------------------ 
    heading = '[B][COLOR hotpink]Cumination[/COLOR] [COLOR white]Changelog[/COLOR][/B]'
    with open(basics.changelog) as f:
        cl_lines = f.readlines()
    announce = ''
    for line in cl_lines:
        if not line.strip():
            break
        announce += line
    utils.textBox(heading, announce)


if not addon.getSetting('cuminationage') == 'true':
    age = dialog.yesno(utils.i18n('warn'), utils.i18n('warn_msg'),
                       nolabel=utils.i18n('exit'), yeslabel=utils.i18n('enter'))
    if age:
        addon.setSetting('cuminationage', 'true')
else:
    age = True


def process_queries(argv):
    if sys.argv:
        argv = sys.argv
    queries = utils.parse_query(argv[2])
    mode = queries.get('mode', None)
    widget = bool(queries.get('widget', ''))
    if widget:
        ins = AdultSite.get_site_by_name(mode.split('.')[0])
        ins.widget = True
    url_dispatcher.dispatch(mode, queries)


def main(argv=None):
    if addon.getSetting('enh_debug') == 'true':
        from resources.lib import exception_logger
        with exception_logger.log_exception():
            process_queries(argv)
    else:
        process_queries(argv)


if __name__ == '__main__':
    if pin.CheckPin():
        if age:
            change()
            sys.exit(main())
