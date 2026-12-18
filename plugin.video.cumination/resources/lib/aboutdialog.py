# -*- coding: utf-8 -*-

import os
import threading

import xbmcaddon
import xbmcgui


class AboutDialog(xbmcgui.WindowXMLDialog):

    def __init__(self, *args, **kwargs):

        self.title = kwargs.get('title', '')
        self.text = kwargs.get('text', '')
        self.image = kwargs.get('image', '')
        self.timeout = kwargs.get('timeout', 15)

    def onInit(self):

        self.getControl(100).setText(self.text)
        self.getControl(101).setImage(self.image)
        self.getControl(102).setLabel(self.title)

        self.timer = threading.Timer(
            self.timeout,
            self.close
        )

        self.timer.daemon = True
        self.timer.start()

    def onAction(self, action):

        if action.getId() in (
            xbmcgui.ACTION_NAV_BACK,
            xbmcgui.ACTION_PREVIOUS_MENU
        ):
            self.close()

    def close(self):

        try:
            self.timer.cancel()
        except:
            pass

        xbmcgui.WindowXMLDialog.close(self)


def show_about(site, timeout=5):

    window = xbmcgui.Window(10000)
    key = 'cumination.about.{}'.format(site.name)

    if window.getProperty(key):
        return

    site.extract_meta = True
    site.meta = site.get_meta_description()

    addon_path = xbmcaddon.Addon().getAddonInfo('path')

    txt_file = os.path.join(
        addon_path,
        'resources',
        'about',
        '{}.txt'.format(site.name)
    )

    img_file = os.path.join(
        addon_path,
        'resources',
        'images',
        site.image
    )

    if not os.path.exists(txt_file):
        window.setProperty(key, 'shown')
        return

    with open(txt_file, 'r') as f:
        text = f.read()

    lines = []
    for line in text.splitlines():
        if ':' in line:
            field_name, value = line.split(':', 1)
            line = '[COLOR gold][B]{}:[/B][/COLOR] {}'.format(
                field_name.strip(),
                value.strip()
            )
        lines.append(line)

    text = '[CR]'.join(lines)
    text = text + ('[CR][CR][B][COLOR gold]About: [/B][/COLOR]{}'.format(site.meta) if site.meta is not None else '')
    win = AboutDialog(
        'about.xml',
        addon_path,
        'default',
        title=site.name,
        text=text,
        image=img_file,
        timeout=timeout
    )

    window.setProperty(key, 'shown')
    win.doModal()
