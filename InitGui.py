import inspect
import os
import sys

import FreeCAD
import FreeCADGui

_frame = inspect.currentframe()
try:
    _addon_dir = os.path.dirname(os.path.abspath(_frame.f_code.co_filename))
finally:
    del _frame

if _addon_dir not in sys.path:
    sys.path.insert(0, _addon_dir)

import sidewheel

sidewheel.start()

_resources = os.path.join(_addon_dir, "Resources", "icons")
if os.path.isdir(_resources) and hasattr(FreeCADGui, "addIconPath"):
    FreeCADGui.addIconPath(_resources)

_pref_page = os.path.join(_addon_dir, "sidewheel", "preferences.ui")
if os.path.exists(_pref_page):
    FreeCADGui.addPreferencePage(_pref_page, "Side Wheel")
