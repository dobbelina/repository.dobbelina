import json
import re
from weakref import WeakSet

import xbmc
import xbmcgui

from resources.lib import basics
from resources.lib.url_dispatcher import URL_Dispatcher
from resources.lib.aboutdialog import show_about


SORT_PREFERENCES_SETTING = 'site_sort_preferences'
LEGACY_SORT_SETTING = 'sortwxf'


def _available_sort_options(sort_by):
    return [
        (index, label, url)
        for index, (label, url) in enumerate(sort_by)
        if label and url
    ]


def _sort_preferences():
    raw_preferences = basics.addon.getSetting(SORT_PREFERENCES_SETTING) or '{}'
    try:
        preferences = json.loads(raw_preferences)
    except ValueError:
        xbmc.log('Invalid saved site sort preferences; using defaults', xbmc.LOGWARNING)
        return {}
    if not isinstance(preferences, dict):
        xbmc.log('Invalid saved site sort preferences; using defaults', xbmc.LOGWARNING)
        return {}
    return preferences


def _current_sort_index(site_name, available, preferences):
    if site_name in preferences:
        saved_index = preferences[site_name]
    else:
        saved_index = basics.addon.getSetting(LEGACY_SORT_SETTING) or '0'
    try:
        saved_index = int(saved_index)
    except (TypeError, ValueError):
        saved_index = 0
    if any(index == saved_index for index, _, _ in available):
        return saved_index
    return available[0][0]


def _sort_from_payload(payload):
    sort_data = json.loads(payload)
    site_name = sort_data['site']
    available = _available_sort_options(sort_data['sort_by'])
    if not available:
        raise ValueError('A site sort list must contain at least one labeled URL')

    preferences = _sort_preferences()
    current = _current_sort_index(site_name, available, preferences)
    labels = [label for _, label, _ in available]
    available_indices = [index for index, _, _ in available]
    selection = xbmcgui.Dialog().select(
        'Select',
        labels,
        preselect=available_indices.index(current)
    )
    if selection < 0:
        return

    selected_index = available[selection][0]
    if selected_index != current:
        preferences[site_name] = selected_index
        basics.addon.setSetting(SORT_PREFERENCES_SETTING, json.dumps(preferences))
        xbmc.executebuiltin('Container.Refresh')


sort_dispatcher = URL_Dispatcher('adultsite')


@sort_dispatcher.register()
def Sort(url):
    _sort_from_payload(url)


class AdultSite(URL_Dispatcher):
    instances = WeakSet()
    clean_functions = set()

    def __init__(self, name, title, url, image=None, about=None, webcam=False, extract_meta=False):
        self.default_mode = ''
        self.name = name
        self.title = title + '[COLOR white] - webcams[/COLOR]' if webcam else title
        self.url = url
        self.image = basics.cum_image(image) if image else ''
        self.about = about
        self.webcam = webcam
        self.custom = False
        self.extract_meta = extract_meta
        self.meta = self.get_meta_description()
        self.showed_description = False
        self.add_to_instances()

    def add_to_instances(self):
        super(AdultSite, self).__init__(self.name)
        self.__class__.instances.add(self)

    def get_clean_title(self):
        title = self.title
        if ']' in title and '[/' in title:
            title = ''.join(re.compile(r'[\]](.*?)[\[]/').findall(title))
        return title

    def register(self, default_mode=False, clean_mode=False):
        def dec(f):
            if default_mode:
                if self.default_mode:
                    raise Exception('A default mode is already defined')
                self.default_mode = '{}.{}'.format(self.module_name, f.__name__)
            if clean_mode:
                self.__class__.clean_functions.add(f)
            super_register = super(AdultSite, self).register()
            func = super_register(f)
            return func
        return dec

    @classmethod
    def get_sites(cls):
        for ins in cls.instances:
            if ins.default_mode:
                yield ins

    @classmethod
    def get_internal_sites(cls):
        for ins in cls.instances:
            if ins.default_mode and not ins.custom:
                yield ins

    @classmethod
    def get_site_by_name(cls, name):
        for ins in cls.instances:
            if ins.name == name and ins.default_mode:
                return ins
        return None

    @classmethod
    def get_sites_by_name(cls, names):
        for name in names:
            site = cls.get_site_by_name(name)
            if site:
                yield site

    @classmethod
    def get_custom_sites(cls):
        for ins in cls.instances:
            if ins.default_mode and ins.custom:
                yield ins

    def get_meta_description(self):
        if not self.extract_meta:
            return None

        import re
        import requests

        try:
            headers = {"Range": "bytes=0-4096"}
            html = requests.get(self.url, headers=headers, timeout=5).text
            m = re.search(r'<meta name="description" content="([^"]+)"', html, re.IGNORECASE)
            if m:
                return m.group(1).strip()
        except Exception:
            return None

        return None

    def show_about(self):
        show_about(self)

    def addSort(self, sort_by):
        available = _available_sort_options(sort_by)
        if not available:
            raise ValueError('A site sort list must contain at least one labeled URL')

        preferences = _sort_preferences()
        current = _current_sort_index(self.name, available, preferences)
        selected = next(option for option in available if option[0] == current)
        label, url = selected[1], selected[2]
        payload = json.dumps({'site': self.name, 'sort_by': sort_by})
        display_name = '[COLOR hotpink]Sort: [/COLOR][B][COLOR FFFFFF00]{}[/COLOR][/B]'.format(label)
        self.add_dir(display_name, payload, 'adultsite.Sort', self.img_filters, Folder=False)
        return url
