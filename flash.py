"""
Full-screen flash (overlay) module for macOS.

Creates a semi-transparent overlay window at the ScreenSaver level above all
screens, ignores the mouse, flashes briefly and then fades out. Works over any
application, including full-screen apps.

Important: flash() must run on the main thread (a Cocoa requirement). From a
background thread, call it via AppHelper.callAfter(flash).

The fade-out is driven by an NSTimer registered in NSRunLoopCommonModes — so it
keeps advancing even while the user drags the mouse or has a menu open (event
tracking), and therefore the flash never gets "stuck" opaque on the screen.
"""

import time

from AppKit import (
    NSWindow,
    NSScreen,
    NSColor,
    NSEvent,
    NSWindowStyleMaskBorderless,
    NSBackingStoreBuffered,
    NSScreenSaverWindowLevel,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorStationary,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorIgnoresCycle,
)
from Foundation import NSTimer, NSRunLoop, NSRunLoopCommonModes

# --- Tunable parameters (we'll adjust once we see how it looks) ---
PEAK_ALPHA = 0.55      # opacity at peak (0=fully transparent, 1=opaque)
HOLD = 0.06            # how many seconds to hold at peak before fading
FADE_DURATION = 0.45   # fade-out duration in seconds
DEFAULT_COLOR = (1.0, 1.0, 1.0)  # white (R,G,B in the range 0..1)
_TICK = 1.0 / 60.0     # animation update rate (60fps)

# Keep references so the windows aren't collected by the GC mid-animation
_live_windows = []


def _make_color(rgb):
    r, g, b = rgb
    return NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, 1.0)


def _make_window(frame, color):
    win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        frame, NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
    )
    win.setLevel_(NSScreenSaverWindowLevel)   # above everything
    win.setOpaque_(False)
    win.setBackgroundColor_(color)
    win.setAlphaValue_(0.0)
    win.setIgnoresMouseEvents_(True)          # clicks pass through it
    win.setHasShadow_(False)
    win.setCollectionBehavior_(
        NSWindowCollectionBehaviorCanJoinAllSpaces
        | NSWindowCollectionBehaviorStationary
        | NSWindowCollectionBehaviorFullScreenAuxiliary
        | NSWindowCollectionBehaviorIgnoresCycle
    )
    return win


def _close(wins):
    for w in wins:
        w.orderOut_(None)
        if w in _live_windows:
            _live_windows.remove(w)


def _screens_for(mode):
    """Resolve a screens mode string to a list of NSScreen objects."""
    screens = list(NSScreen.screens())
    if not screens:
        return []
    if mode == "main":
        main = NSScreen.mainScreen()
        return [main] if main else screens
    if mode == "cursor":
        loc = NSEvent.mouseLocation()
        for s in screens:
            f = s.frame()
            if (f.origin.x <= loc.x <= f.origin.x + f.size.width
                    and f.origin.y <= loc.y <= f.origin.y + f.size.height):
                return [s]
        return [NSScreen.mainScreen() or screens[0]]
    return screens  # "all"


def flash(color=None, peak=PEAK_ALPHA, hold=HOLD, fade=FADE_DURATION, screens="all"):
    """Flashes on the selected screens. Must run on the main thread."""
    ns_color = _make_color(color if color is not None else DEFAULT_COLOR)

    wins = []
    for screen in _screens_for(screens):
        win = _make_window(screen.frame(), ns_color)
        win.orderFrontRegardless()
        win.setAlphaValue_(peak)
        wins.append(win)
    _live_windows.extend(wins)

    start = time.monotonic()

    def _tick(timer):
        elapsed = time.monotonic() - start
        if elapsed < hold:
            return  # still holding at peak
        progress = (elapsed - hold) / fade if fade > 0 else 1.0
        if progress >= 1.0:
            timer.invalidate()
            _close(wins)
            return
        alpha = peak * (1.0 - progress)
        for w in wins:
            w.setAlphaValue_(alpha)

    # Timer in common modes -> keeps advancing even while dragging the mouse or
    # with a menu open, so the flash never gets stuck on the screen.
    timer = NSTimer.timerWithTimeInterval_repeats_block_(_TICK, True, _tick)
    NSRunLoop.currentRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)
