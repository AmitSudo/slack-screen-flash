"""
Native preferences window (Cocoa), organized into tabs:
Appearance · Sound · Notify · Filters.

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
    NSTabView,
    NSTabViewItem,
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

STYLES = [
    ("flash", "Full-screen flash"),
    ("edge_glow", "Edge glow"),
    ("corner_banner", "Corner banner"),
    ("sticky", "Sticky until opened"),
]
SCREENS = [("all", "All screens"), ("cursor", "Screen with cursor"), ("main", "Main screen")]
SOUNDS = ["Glass", "Ping", "Hero", "Submarine", "Funk", "Blow", "Bottle", "Pop", "Sosumi", "Tink", "Basso"]
THROTTLE = [("No limit", 0), ("Max 1 / 2s", 2), ("Max 1 / 5s", 5), ("Max 1 / 15s", 15), ("Max 1 / 60s", 60)]

TAB_W, TAB_H = 452, 320


def _label(text, bold=False, secondary=False, size=13):
    tf = NSTextField.labelWithString_(text)
    tf.setFont_((NSFont.boldSystemFontOfSize_ if bold else NSFont.systemFontOfSize_)(size))
    if secondary:
        tf.setTextColor_(NSColor.secondaryLabelColor())
    return tf


def _text_field(width=240):
    tf = NSTextField.textFieldWithString_("")
    tf.widthAnchor().constraintEqualToConstant_(width).setActive_(True)
    return tf


def _row(label_text, control, label_width=160):
    lbl = _label(label_text)
    lbl.widthAnchor().constraintEqualToConstant_(label_width).setActive_(True)
    row = NSStackView.stackViewWithViews_([lbl, control])
    row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
    row.setSpacing_(12)
    return row


def _section(rows):
    view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, TAB_W, TAB_H))
    stack = NSStackView.alloc().initWithFrame_(NSMakeRect(16, 14, TAB_W - 32, TAB_H - 28))
    stack.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
    stack.setAlignment_(NSLayoutAttributeLeading)
    stack.setSpacing_(12)
    stack.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
    for r in rows:
        stack.addArrangedSubview_(r)
    view.addSubview_(stack)
    return view


def _tab(label, view):
    item = NSTabViewItem.alloc().initWithIdentifier_(label)
    item.setLabel_(label)
    item.setView_(view)
    return item


def _switch():
    return NSSwitch.alloc().init()


def _popup(pairs_or_titles):
    p = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 240, 25), False)
    titles = [t if isinstance(t, str) else t[1] for t in pairs_or_titles]
    p.addItemsWithTitles_(titles)
    return p


def _title_for(pairs, value):
    for v, t in pairs:
        if v == value:
            return t
    return pairs[0][1]


def _value_for(pairs, title):
    for v, t in pairs:
        if t == title:
            return v
    return pairs[0][0]


def _state(on):
    return NSControlStateValueOn if on else NSControlStateValueOff


def _csv(items):
    return ", ".join(items or [])


def _parse_csv(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]


class PreferencesController(NSObject):
    # set from outside: self._settings, self._test_cb

    def show(self):
        if getattr(self, "_window", None) is None:
            self._build()
        self._load_into_controls()
        self._window.makeKeyAndOrderFront_(None)
        NSApp.activateIgnoringOtherApps_(True)

    def _build(self):
        w, h = 484, 412
        win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, w, h),
            NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable,
            NSBackingStoreBuffered,
            False,
        )
        win.setTitle_("Slack Screen Flash — Preferences")
        win.center()
        content = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, w, h))

        tabview = NSTabView.alloc().initWithFrame_(NSMakeRect(12, 52, w - 24, h - 64))
        tabview.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)

        # --- Appearance ---
        self._style = _popup(STYLES)
        self._color = NSColorWell.alloc().initWithFrame_(NSMakeRect(0, 0, 44, 24))
        self._intensity = NSSlider.sliderWithValue_minValue_maxValue_target_action_(0.55, 0.1, 1.0, None, None)
        self._intensity.widthAnchor().constraintEqualToConstant_(220).setActive_(True)
        self._screens = _popup(SCREENS)
        tabview.addTabViewItem_(_tab("Appearance", _section([
            _row("Notification style", self._style),
            _row("Color", self._color),
            _row("Intensity", self._intensity),
            _row("Flash on", self._screens),
        ])))

        # --- Sound ---
        self._sound_on = _switch()
        self._sound = _popup(SOUNDS)
        self._volume = NSSlider.sliderWithValue_minValue_maxValue_target_action_(0.7, 0.0, 1.0, None, None)
        self._volume.widthAnchor().constraintEqualToConstant_(220).setActive_(True)
        self._diff_mention = _switch()
        tabview.addTabViewItem_(_tab("Sound", _section([
            _row("Play a sound", self._sound_on),
            _row("Sound", self._sound),
            _row("Volume", self._volume),
            _row("Distinct for @-mentions", self._diff_mention),
        ])))

        # --- Notify ---
        self._skip_focused = _switch()
        self._quiet_on = _switch()
        self._quiet_start = _text_field(70)
        self._quiet_end = _text_field(70)
        quiet_range = NSStackView.stackViewWithViews_(
            [self._quiet_start, _label("to", secondary=True), self._quiet_end]
        )
        quiet_range.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        quiet_range.setSpacing_(8)
        self._throttle = _popup(THROTTLE)
        tabview.addTabViewItem_(_tab("Notify", _section([
            _row("Skip when Slack is focused", self._skip_focused),
            _row("Quiet hours", self._quiet_on),
            _row("Quiet from / to", quiet_range),
            _row("Throttle", self._throttle),
        ])))

        # --- Filters ---
        self._t_dm = _switch()
        self._t_mpim = _switch()
        self._t_mention = _switch()
        self._t_broadcast = _switch()
        triggers_row = NSStackView.stackViewWithViews_([
            self._t_dm, _label("DMs", secondary=True),
            self._t_mpim, _label("Groups", secondary=True),
            self._t_mention, _label("Mentions", secondary=True),
            self._t_broadcast, _label("@here/@channel", secondary=True),
        ])
        triggers_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        triggers_row.setSpacing_(6)
        self._keywords = _text_field(300)
        self._vip = _text_field(300)
        self._mute_people = _text_field(300)
        self._mute_channels = _text_field(300)
        tabview.addTabViewItem_(_tab("Filters", _section([
            triggers_row,
            _row("Keywords (comma-sep)", self._keywords, 130),
            _row("VIP people", self._vip, 130),
            _row("Mute people", self._mute_people, 130),
            _row("Mute channels", self._mute_channels, 130),
            _label("People/channel names need the directory scopes (reinstall).",
                   secondary=True, size=11),
        ])))

        content.addSubview_(tabview)

        # --- buttons (always visible, below the tabs) ---
        test_btn = NSButton.buttonWithTitle_target_action_("Test flash", self, "test:")
        save_btn = NSButton.buttonWithTitle_target_action_("Save", self, "save:")
        save_btn.setKeyEquivalent_("\r")
        btn_row = NSStackView.stackViewWithViews_([test_btn, save_btn])
        btn_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        btn_row.setSpacing_(10)
        btn_row.setFrame_(NSMakeRect(w - 230, 12, 218, 32))
        btn_row.setAutoresizingMask_(0)
        content.addSubview_(btn_row)

        win.setContentView_(content)
        self._window = win

    def _load_into_controls(self):
        s = self._settings
        ap = s.data["appearance"]
        self._style.selectItemWithTitle_(_title_for(STYLES, ap.get("style")))
        col = ap.get("color") or [1.0, 1.0, 1.0]
        self._color.setColor_(NSColor.colorWithSRGBRed_green_blue_alpha_(col[0], col[1], col[2], 1.0))
        self._intensity.setDoubleValue_(ap.get("intensity", 0.55))
        self._screens.selectItemWithTitle_(_title_for(SCREENS, ap.get("screens")))

        sd = s.data["sound"]
        self._sound_on.setState_(_state(sd.get("enabled")))
        self._sound.selectItemWithTitle_(sd.get("name") or "Glass")
        self._volume.setDoubleValue_(sd.get("volume", 0.7))
        self._diff_mention.setState_(_state(sd.get("different_for_mention")))

        sm = s.data["smart"]
        self._skip_focused.setState_(_state(sm.get("skip_when_slack_focused")))
        qh = sm.get("quiet_hours", {})
        self._quiet_on.setState_(_state(qh.get("enabled")))
        self._quiet_start.setStringValue_(qh.get("start", "22:00"))
        self._quiet_end.setStringValue_(qh.get("end", "08:00"))
        self._throttle.selectItemWithTitle_(_title_for(THROTTLE, sm.get("throttle_seconds", 5)))

        fl = s.data["filters"]
        tg = fl.get("triggers", {})
        self._t_dm.setState_(_state(tg.get("dm", True)))
        self._t_mpim.setState_(_state(tg.get("mpim", True)))
        self._t_mention.setState_(_state(tg.get("mention", True)))
        self._t_broadcast.setState_(_state(tg.get("broadcast", False)))
        self._keywords.setStringValue_(_csv(fl.get("keywords")))
        self._vip.setStringValue_(_csv(fl.get("vip_names")))
        self._mute_people.setStringValue_(_csv(fl.get("mute_names")))
        self._mute_channels.setStringValue_(_csv(fl.get("mute_channel_names")))

    def _read_controls(self):
        s = self._settings
        s.set(_value_for(STYLES, self._style.titleOfSelectedItem()), "appearance", "style")
        # sRGB to match flash.py; guard against non-convertible (pattern/catalog) colors
        c = self._color.color().colorUsingColorSpace_(NSColorSpace.sRGBColorSpace())
        if c is not None:
            s.set([round(c.redComponent(), 3), round(c.greenComponent(), 3), round(c.blueComponent(), 3)],
                  "appearance", "color")
        s.set(round(self._intensity.doubleValue(), 3), "appearance", "intensity")
        s.set(_value_for(SCREENS, self._screens.titleOfSelectedItem()), "appearance", "screens")

        s.set(self._sound_on.state() == NSControlStateValueOn, "sound", "enabled")
        s.set(self._sound.titleOfSelectedItem(), "sound", "name")
        s.set(round(self._volume.doubleValue(), 3), "sound", "volume")
        s.set(self._diff_mention.state() == NSControlStateValueOn, "sound", "different_for_mention")

        s.set(self._skip_focused.state() == NSControlStateValueOn, "smart", "skip_when_slack_focused")
        s.set(self._quiet_on.state() == NSControlStateValueOn, "smart", "quiet_hours", "enabled")
        s.set(self._quiet_start.stringValue(), "smart", "quiet_hours", "start")
        s.set(self._quiet_end.stringValue(), "smart", "quiet_hours", "end")
        s.set(_value_for(THROTTLE, self._throttle.titleOfSelectedItem()), "smart", "throttle_seconds")

        s.set(self._t_dm.state() == NSControlStateValueOn, "filters", "triggers", "dm")
        s.set(self._t_mpim.state() == NSControlStateValueOn, "filters", "triggers", "mpim")
        s.set(self._t_mention.state() == NSControlStateValueOn, "filters", "triggers", "mention")
        s.set(self._t_broadcast.state() == NSControlStateValueOn, "filters", "triggers", "broadcast")
        s.set(_parse_csv(self._keywords.stringValue()), "filters", "keywords")
        s.set(_parse_csv(self._vip.stringValue()), "filters", "vip_names")
        s.set(_parse_csv(self._mute_people.stringValue()), "filters", "mute_names")
        s.set(_parse_csv(self._mute_channels.stringValue()), "filters", "mute_channel_names")

    # --- actions ---
    def save_(self, sender):
        self._read_controls()
        self._settings.save()
        self._window.performClose_(None)

    def test_(self, sender):
        self._read_controls()
        if self._test_cb is not None:
            self._test_cb()
