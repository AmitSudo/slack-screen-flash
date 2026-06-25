"""
Flash test only (no Slack). Flashes 3 times and exits.
Run:  ./venv/bin/python test_flash.py
"""

from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from PyObjCTools import AppHelper
import flash

app = NSApplication.sharedApplication()
# Accessory = no Dock icon, no focus stealing, but can still show windows
app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

# Three flashes at intervals, then exit
AppHelper.callLater(0.5, flash.flash)
AppHelper.callLater(2.0, flash.flash)
AppHelper.callLater(3.5, flash.flash)
AppHelper.callLater(5.0, AppHelper.stopEventLoop)

print(">>> Starting flash test — it will flash 3 times on the screen shortly...")
AppHelper.runEventLoop()
print(">>> Test finished.")
