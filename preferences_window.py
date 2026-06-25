"""
Native preferences window (Cocoa). Phase 1 sections: Appearance + Sound.
Reads/writes a Settings instance; Save persists and notifies observers.
"""

from AppKit import (
    NSApp,
    NSColor,
    NSColorSpace,
    NSColorWell,
    NSFont,
    NSButton,
    NSPopUpButton,
    NSSlider,
    NSStackView,
    NSSwitch,
    NSTextField,
    NSView,
    NSWindow,
    NSWindowStyleMaskTitled,
    NSWindowStyleMaskClosable,
    NSWindowStyleMaskMiniaturizable,
    NSBackingStoreBuffered,
    NSUserInterfaceLayoutOrientationVertical,
    NSUserInterfaceLayoutOrientationHorizontal,
    NSLayoutAttributeLeading,
    NSViewWidthSizable,
    NSViewHeightSizable,
    NSControlStateValueOn,
    NSControlStateValueOff,
)
from Foundation import NSObject, NSMakeRect

# style value -> display title
STYLES = [
    ("flash", "Full-screen flash"),
    ("edge_glow", "Edge glow"),
    ("corner_banner", "Corner banner"),
    ("sticky", "Sticky until opened"),
]
SCREENS = [("all", "All screens"), ("cursor", "Screen with cursor"), ("main", "Main screen")]
SOUNDS = ["Glass", "Ping", "Hero", "Submarine", "Funk", "Blow", "Bottle", "Pop", "Sosumi", "Tink", "Basso"]


def _label(text, bold=False, secondary=False):
    tf = NSTextField.labelWithString_(text)
    if bold:
        tf.setFont_(NSFont.boldSystemFontOfSize_(13))
    if secondary:
        tf.setTextColor_(NSColor.secondaryLabelColor())
    return tf


def _row(label_text, control, label_width=170):
    lbl = _label(label_text)
    lbl.widthAnchor().constraintEqualToConstant_(label_width).setActive_(True)
    row = NSStackView.stackViewWithViews_([lbl, control])
    row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
    row.setSpacing_(12)
    return row


def _from_settings_title(pairs, value):
    for v, title in pairs:
        if v == value:
            return title
    return pairs[0][1]


def _to_settings_value(pairs, title):
    for v, t in pairs:
        if t == title:
            return v
    return pairs[0][0]


class PreferencesController(NSObject):
    # set from outside after alloc().init():
    #   ctrl._settings, ctrl._test_cb
    def show(self):
        if getattr(self, "_window", None) is None:
            self._build()
        self._load_into_controls()
        self._window.makeKeyAndOrderFront_(None)
        NSApp.activateIgnoringOtherApps_(True)

    def _build(self):
        w, h = 460, 470
        win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, w, h),
            NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable,
            NSBackingStoreBuffered,
            False,
        )
        win.setTitle_("Slack Screen Flash — Preferences")
        win.center()

        content = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, w, h))
        stack = NSStackView.alloc().initWithFrame_(NSMakeRect(16, 16, w - 32, h - 32))
        stack.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        stack.setAlignment_(NSLayoutAttributeLeading)
        stack.setSpacing_(10)
        stack.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)

        # --- Appearance ---
        stack.addArrangedSubview_(_label("Appearance", bold=True))

        self._style = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 220, 25), False)
        self._style.addItemsWithTitles_([t for _, t in STYLES])
        stack.addArrangedSubview_(_row("Notification style", self._style))

        self._color = NSColorWell.alloc().initWithFrame_(NSMakeRect(0, 0, 44, 24))
        stack.addArrangedSubview_(_row("Color", self._color))

        self._intensity = NSSlider.sliderWithValue_minValue_maxValue_target_action_(
            0.55, 0.1, 1.0, None, None
        )
        self._intensity.widthAnchor().constraintEqualToConstant_(220).setActive_(True)
        stack.addArrangedSubview_(_row("Intensity", self._intensity))

        self._screens = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 220, 25), False)
        self._screens.addItemsWithTitles_([t for _, t in SCREENS])
        stack.addArrangedSubview_(_row("Flash on", self._screens))

        # --- Sound ---
        stack.addArrangedSubview_(_label("Sound", bold=True))

        self._sound_on = NSSwitch.alloc().init()
        stack.addArrangedSubview_(_row("Play a sound", self._sound_on))

        self._sound = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 220, 25), False)
        self._sound.addItemsWithTitles_(SOUNDS)
        stack.addArrangedSubview_(_row("Sound", self._sound))

        self._volume = NSSlider.sliderWithValue_minValue_maxValue_target_action_(0.7, 0.0, 1.0, None, None)
        self._volume.widthAnchor().constraintEqualToConstant_(220).setActive_(True)
        stack.addArrangedSubview_(_row("Volume", self._volume))

        self._diff_mention = NSSwitch.alloc().init()
        stack.addArrangedSubview_(_row("Different sound for @-mentions", self._diff_mention))

        # --- buttons ---
        test_btn = NSButton.buttonWithTitle_target_action_("Test flash", self, "test:")
        save_btn = NSButton.buttonWithTitle_target_action_("Save", self, "save:")
        save_btn.setKeyEquivalent_("\r")
        btn_row = NSStackView.stackViewWithViews_([test_btn, save_btn])
        btn_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        btn_row.setSpacing_(10)
        stack.addArrangedSubview_(btn_row)

        content.addSubview_(stack)
        win.setContentView_(content)
        self._window = win

    def _load_into_controls(self):
        s = self._settings
        self._style.selectItemWithTitle_(_from_settings_title(STYLES, s.get("appearance", "style")))
        col = s.get("appearance", "color") or [1.0, 1.0, 1.0]
        self._color.setColor_(NSColor.colorWithCalibratedRed_green_blue_alpha_(col[0], col[1], col[2], 1.0))
        self._intensity.setDoubleValue_(s.get("appearance", "intensity", default=0.55))
        self._screens.selectItemWithTitle_(_from_settings_title(SCREENS, s.get("appearance", "screens")))
        self._sound_on.setState_(NSControlStateValueOn if s.get("sound", "enabled") else NSControlStateValueOff)
        self._sound.selectItemWithTitle_(s.get("sound", "name") or "Glass")
        self._volume.setDoubleValue_(s.get("sound", "volume", default=0.7))
        self._diff_mention.setState_(
            NSControlStateValueOn if s.get("sound", "different_for_mention") else NSControlStateValueOff
        )

    def _read_controls(self):
        s = self._settings
        s.set(_to_settings_value(STYLES, self._style.titleOfSelectedItem()), "appearance", "style")
        c = self._color.color().colorUsingColorSpace_(NSColorSpace.genericRGBColorSpace())
        s.set([round(c.redComponent(), 3), round(c.greenComponent(), 3), round(c.blueComponent(), 3)],
              "appearance", "color")
        s.set(round(self._intensity.doubleValue(), 3), "appearance", "intensity")
        s.set(_to_settings_value(SCREENS, self._screens.titleOfSelectedItem()), "appearance", "screens")
        s.set(self._sound_on.state() == NSControlStateValueOn, "sound", "enabled")
        s.set(self._sound.titleOfSelectedItem(), "sound", "name")
        s.set(round(self._volume.doubleValue(), 3), "sound", "volume")
        s.set(self._diff_mention.state() == NSControlStateValueOn, "sound", "different_for_mention")

    # --- actions (ObjC selectors save: / test:) ---
    def save_(self, sender):
        self._read_controls()
        self._settings.save()
        self._window.performClose_(None)

    def test_(self, sender):
        self._read_controls()
        if self._test_cb is not None:
            self._test_cb()
