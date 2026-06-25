"""
Menu bar (NSStatusItem) controller: the ⚡ icon and its dropdown menu.

Wire callbacks after alloc().init():
  mb._on_test, mb._on_pause_toggle(paused), mb._on_snooze(minutes|-1),
  mb._on_prefs, mb._on_quit
Then call mb.build().
"""

import objc
import traceback
from AppKit import (
    NSStatusBar,
    NSVariableStatusItemLength,
    NSMenu,
    NSMenuItem,
    NSImage,
)
from Foundation import NSObject

SNOOZE_OPTIONS = [("30 minutes", 30), ("1 hour", 60), ("Until tomorrow", -1)]


class MenuBarController(NSObject):
    def build(self):
        self._paused = False
        self._item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        button = self._item.button()
        # White bolt: an SF Symbol as a template image renders monochrome and
        # adapts to the menu bar (white on the usual dark bar).
        img = NSImage.imageWithSystemSymbolName_accessibilityDescription_("bolt.fill", "Slack Screen Flash")
        if img is not None:
            img.setTemplate_(True)
            button.setImage_(img)
        else:
            button.setTitle_("⚡")

        menu = NSMenu.alloc().init()
        self._pause_item = self._add(menu, "Pause flashing", "togglePause:")
        self._add(menu, "Test flash", "testFlash:")

        snooze_menu = NSMenu.alloc().init()
        for title, mins in SNOOZE_OPTIONS:
            mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, "snooze:", "")
            mi.setTarget_(self)
            mi.setRepresentedObject_(mins)
            snooze_menu.addItem_(mi)
        snooze_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Snooze", None, "")
        menu.addItem_(snooze_item)
        menu.setSubmenu_forItem_(snooze_menu, snooze_item)

        menu.addItem_(NSMenuItem.separatorItem())
        self._add(menu, "Preferences…", "openPreferences:", ",")
        menu.addItem_(NSMenuItem.separatorItem())
        self._add(menu, "Quit", "quit:", "q")

        self._item.setMenu_(menu)

    @objc.python_method
    def _add(self, menu, title, action, key=""):
        mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, key)
        mi.setTarget_(self)
        menu.addItem_(mi)
        return mi

    # --- actions ---
    def togglePause_(self, sender):
        self._paused = not self._paused
        self._pause_item.setTitle_("Resume flashing" if self._paused else "Pause flashing")
        if getattr(self, "_on_pause_toggle", None):
            self._on_pause_toggle(self._paused)

    def testFlash_(self, sender):
        if getattr(self, "_on_test", None):
            self._on_test()

    def snooze_(self, sender):
        mins = sender.representedObject()
        mins = int(mins) if mins is not None else None
        if getattr(self, "_on_snooze", None):
            self._on_snooze(mins)

    def openPreferences_(self, sender):
        if getattr(self, "_on_prefs", None):
            try:
                self._on_prefs()
            except Exception:
                traceback.print_exc()

    def quit_(self, sender):
        if getattr(self, "_on_quit", None):
            self._on_quit()
