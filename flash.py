"""
Notification overlays for macOS (pyobjc / Cocoa).

Styles:
- "flash"         : brief full-screen color wash that fades out.
- "edge_glow"     : a thick colored border around each screen that fades out.
- "corner_banner" : a small rounded banner in the top-right corner that fades out.
- "sticky"        : a persistent edge glow that stays until clear_sticky() is
                    called (e.g. when Slack is opened) or a safety timeout.

Overlays sit at ScreenSaver window level, ignore the mouse, and appear over any
app (including full-screen). Everything here must run on the Cocoa main thread;
from a background thread call via AppHelper.callAfter(...).
"""

import time

from AppKit import (
    NSWindow,
    NSScreen,
    NSColor,
    NSEvent,
    NSView,
    NSTextField,
    NSFont,
    NSBezierPath,
    NSWindowStyleMaskBorderless,
    NSBackingStoreBuffered,
    NSScreenSaverWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorStationary,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorIgnoresCycle,
)
from Foundation import NSTimer, NSRunLoop, NSRunLoopCommonModes, NSMakeRect

# --- tunable defaults ---
PEAK_ALPHA = 0.55
HOLD = 0.06
FADE_DURATION = 0.45
DEFAULT_COLOR = (1.0, 1.0, 1.0)
BORDER_WIDTH = 16.0          # edge glow thickness (points)
BANNER_HOLD = 2.4           # how long the corner banner stays before fading
STICKY_SAFETY_SECONDS = 120  # auto-clear a sticky overlay after this, as a backstop
_TICK = 1.0 / 60.0

_live_windows = []     # transient overlays kept alive during their animation
_sticky_windows = []   # persistent (sticky) overlays
_sticky_timer = None   # the current sticky's safety/auto-clear timer


def _make_color(rgb, alpha=1.0):
    # sRGB everywhere (set well, read well, render) so colors don't drift across saves.
    r, g, b = rgb
    return NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, alpha)


def _screens_for(mode):
    screens = list(NSScreen.screens())
    if not screens:
        return []
    if mode == "main":
        return [NSScreen.mainScreen() or screens[0]]
    if mode == "cursor":
        loc = NSEvent.mouseLocation()
        for s in screens:
            f = s.frame()
            if (f.origin.x <= loc.x <= f.origin.x + f.size.width
                    and f.origin.y <= loc.y <= f.origin.y + f.size.height):
                return [s]
        return [NSScreen.mainScreen() or screens[0]]
    return screens  # "all"


def _base_window(frame):
    win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        frame, NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
    )
    win.setLevel_(NSScreenSaverWindowLevel)
    win.setOpaque_(False)
    win.setBackgroundColor_(NSColor.clearColor())
    win.setAlphaValue_(0.0)
    win.setIgnoresMouseEvents_(True)
    win.setHasShadow_(False)
    win.setCollectionBehavior_(
        NSWindowCollectionBehaviorCanJoinAllSpaces
        | NSWindowCollectionBehaviorStationary
        | NSWindowCollectionBehaviorFullScreenAuxiliary
        | NSWindowCollectionBehaviorIgnoresCycle
    )
    return win


class _BorderView(NSView):
    def drawRect_(self, rect):
        color = getattr(self, "_color", None)
        if color is None:
            return
        bw = getattr(self, "_bw", BORDER_WIDTH)
        b = self.bounds()
        inset = NSMakeRect(b.origin.x + bw / 2.0, b.origin.y + bw / 2.0,
                           b.size.width - bw, b.size.height - bw)
        path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(inset, bw, bw)
        path.setLineWidth_(bw)
        color.set()
        path.stroke()


def _close(wins, store):
    for w in wins:
        w.orderOut_(None)
        if w in store:
            store.remove(w)


def _animate_fade(wins, peak, hold, fade):
    """Hold at peak, then fade to 0 and close. Common-mode timer (never stuck)."""
    start = time.monotonic()

    def _tick(timer):
        elapsed = time.monotonic() - start
        if elapsed < hold:
            return
        progress = (elapsed - hold) / fade if fade > 0 else 1.0
        if progress >= 1.0:
            timer.invalidate()
            _close(wins, _live_windows)
            return
        alpha = peak * (1.0 - progress)
        for w in wins:
            w.setAlphaValue_(alpha)

    timer = NSTimer.timerWithTimeInterval_repeats_block_(_TICK, True, _tick)
    NSRunLoop.currentRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)


def _full_screen_windows(color, screens):
    wins = []
    ns_color = _make_color(color)
    for screen in _screens_for(screens):
        win = _base_window(screen.frame())
        win.setBackgroundColor_(ns_color)
        wins.append(win)
    return wins


def _edge_glow_windows(color, screens):
    wins = []
    ns_color = _make_color(color)
    for screen in _screens_for(screens):
        f = screen.frame()
        win = _base_window(f)
        view = _BorderView.alloc().initWithFrame_(NSMakeRect(0, 0, f.size.width, f.size.height))
        view._color = ns_color
        view._bw = BORDER_WIDTH
        win.setContentView_(view)
        wins.append(win)
    return wins


def _banner_window(color, screens):
    screen = (_screens_for(screens) or [NSScreen.mainScreen()])[0]
    if screen is None:
        return []
    vf = screen.visibleFrame()
    w, h = 300.0, 64.0
    x = vf.origin.x + vf.size.width - w - 20.0
    y = vf.origin.y + vf.size.height - h - 12.0
    win = _base_window(NSMakeRect(x, y, w, h))

    container = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, w, h))
    container.setWantsLayer_(True)
    layer = container.layer()
    layer.setCornerRadius_(14.0)
    r, g, b = color
    layer.setBackgroundColor_(_make_color(color, 0.92).CGColor())

    # readable text color: dark on light fills, white otherwise
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    text_color = NSColor.blackColor() if luminance > 0.6 else NSColor.whiteColor()
    label = NSTextField.labelWithString_("⚡  New Slack message")
    label.setFont_(NSFont.boldSystemFontOfSize_(15))
    label.setTextColor_(text_color)
    label.setFrame_(NSMakeRect(18, (h - 22) / 2.0, w - 36, 22))
    container.addSubview_(label)

    win.setContentView_(container)
    return [win]


def notify(style="flash", color=None, intensity=PEAK_ALPHA, fade=FADE_DURATION,
           hold=HOLD, screens="all", sticky_auto_clear=None):
    """Show a notification overlay. Must run on the main thread."""
    color = color if color is not None else DEFAULT_COLOR

    if style == "edge_glow":
        wins = _edge_glow_windows(color, screens)
        hold_t = hold
    elif style == "corner_banner":
        wins = _banner_window(color, screens)
        hold_t = BANNER_HOLD
    elif style == "sticky":
        global _sticky_timer
        clear_sticky()  # only one sticky at a time; replace any previous (and its timer)
        wins = _edge_glow_windows(color, screens)
        for w in wins:
            w.orderFrontRegardless()
            w.setAlphaValue_(min(intensity + 0.15, 1.0))
        _sticky_windows.extend(wins)
        # safety backstop (common modes, so it fires even during menu/resize tracking)
        secs = sticky_auto_clear if sticky_auto_clear is not None else STICKY_SAFETY_SECONDS
        _sticky_timer = NSTimer.timerWithTimeInterval_repeats_block_(secs, False, lambda t: clear_sticky())
        NSRunLoop.currentRunLoop().addTimer_forMode_(_sticky_timer, NSRunLoopCommonModes)
        return
    else:  # "flash"
        wins = _full_screen_windows(color, screens)
        hold_t = hold

    for w in wins:
        w.orderFrontRegardless()
        w.setAlphaValue_(intensity)
    _live_windows.extend(wins)
    _animate_fade(wins, intensity, hold_t, fade)


def clear_sticky():
    """Remove any persistent (sticky) overlays. Safe to call anytime (main thread)."""
    global _sticky_timer
    if _sticky_timer is not None:
        _sticky_timer.invalidate()
        _sticky_timer = None
    _close(list(_sticky_windows), _sticky_windows)


def flash(color=None, peak=PEAK_ALPHA, hold=HOLD, fade=FADE_DURATION, screens="all"):
    """Backward-compatible full-screen flash."""
    notify(style="flash", color=color, intensity=peak, fade=fade, hold=hold, screens=screens)
