# Side Wheel Rotation for FreeCAD

Use the horizontal scroll wheel (the thumb/side wheel on mice like the Logitech
MX Master series, or horizontal tilt wheels) to rotate the FreeCAD 3D view
precisely around a single axis instead of free-hand mouse dragging.

![Demo: side wheel rotating a turbofan engine model](Resources/images/demo.gif)

The demo model is included as a FreeCAD macro:
[`Resources/examples/turbofan_engine.FCMacro`](Resources/examples/turbofan_engine.FCMacro)
(run it from **Macro → Macros**).

## Controls

| Input | Rotation |
| --- | --- |
| Side wheel | About world **Z** (turntable) |
| Shift + side wheel | About world **X** |
| Ctrl + side wheel | About world **Y** |

Each wheel notch rotates by a configurable angle (default 15°) and eases in
smoothly over a short animation (default 150 ms). Rapid scrolling accumulates
toward one target orientation.

## Why an addon is needed

FreeCAD's 3D viewer deliberately discards horizontal wheel events before its
navigation code sees them (`ViewerEventFilter::eventFilter` in
`src/Gui/View3DInventorViewer.cpp`: "Some mice also support horizontal scrolling
which however might lead to some unwanted zooming ... Thus, we filter out
horizontal scrolling."). This addon installs an application-level Qt event
filter that consumes horizontal wheel events over a 3D viewport first and
rotates the camera about a world axis.

## Installation

### Option A — drop into the Mod directory

Clone this repository into FreeCAD's user `Mod` directory and restart FreeCAD:

```sh
# Linux
git clone https://github.com/ilmal/freecad-horizonal-scroll-mod.git \
  ~/.local/share/FreeCAD/Mod/freecad-horizonal-scroll-mod
# macOS
git clone https://github.com/ilmal/freecad-horizonal-scroll-mod.git \
  ~/Library/Application\ Support/FreeCAD/Mod/freecad-horizonal-scroll-mod
# Windows (PowerShell)
git clone https://github.com/ilmal/freecad-horizonal-scroll-mod.git "$env:APPDATA\FreeCAD\Mod\freecad-horizonal-scroll-mod"
```

### Option B — Addon Manager (custom repository)

1. Open **Tools → Addon manager**.
2. **Configure… → Custom repositories** → add
   `https://github.com/ilmal/freecad-horizonal-scroll-mod` and close.
3. Install **Side Wheel Rotation** from the list and restart FreeCAD.

The package ships a `package.xml` so it installs the same way from either route.

## Preferences

**Edit → Preferences → Side Wheel**:

- **Rotation per notch (degrees)** — default 15.
- **Smoothing duration (ms)** — default 150; set to 0 for instant rotation.
- **Invert rotation direction** — reverses the sign so scrolling right turns the
  other way.

Preferences are stored under `BaseApp/Preferences/Mod/SideWheel`.

## Compatibility

- FreeCAD **1.1** (tested on Linux). Needs the `graphicsView()` /
  `setCameraOrientation()` Python API present in FreeCAD 1.0 and newer.
- Precise touchpad scrolls (pixel delta + scroll phase) are intentionally left
  to FreeCAD so touchpad panning keeps working.
- Uses PySide6 (falls back to PySide2 on older builds).

## Listing in the official Addon Manager index

Anyone can install via the custom repository URL above. To also appear in the
built-in Addon Manager list, open a pull request against
[FreeCAD/Addons](https://github.com/FreeCAD/Addons) adding an entry to
`Data/Index.json` pointing at this repository (see the
[Addon Index documentation](https://freecad.github.io/Addon-Academy/Guides/Publishing/Indexed)).

## Development

The addon is plain Python:

- `InitGui.py` — FreeCAD entry point: starts the filter and registers the
  preferences page.
- `sidewheel/__init__.py` — event filter, rotation math and animator.
- `sidewheel/preferences.ui` — preferences page.
- `Resources/examples/turbofan_engine.FCMacro` — the demo model shown in the GIF.

Rotation is applied as `Rotation(axis, angle) * camera_orientation`, which
rotates the camera about a world axis while keeping the view's focal point
fixed.

## License

MIT — see [LICENSE](LICENSE).
