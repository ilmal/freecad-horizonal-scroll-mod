"""Use the horizontal scroll wheel (side/thumb wheel) to rotate the FreeCAD 3D view.

FreeCAD's viewer event filter drops horizontal wheel events before navigation
sees them (View3DInventorViewer.cpp, "filter out horizontal scrolling"). This
addon installs an application-level Qt event filter that catches horizontal
wheel events over any 3D viewport and rotates the camera about a world axis:

- side wheel              -> rotate about world Z (turntable)
- Shift + side wheel      -> rotate about world X
- Ctrl  + side wheel      -> rotate about world Y

Precise touchpad scrolls (pixel delta + scroll phase) are left untouched so
FreeCAD's own touchpad behaviour keeps working.
"""

from __future__ import annotations

import time

import FreeCAD
import FreeCADGui

try:
    from PySide6 import QtCore, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtWidgets

PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/SideWheel"
DEFAULT_DEGREES_PER_STEP = 15.0
DEFAULT_SMOOTHING_MS = 150.0
TICK_MS = 16

_AXIS_Z = FreeCAD.Vector(0, 0, 1)
_AXIS_X = FreeCAD.Vector(1, 0, 0)
_AXIS_Y = FreeCAD.Vector(0, 1, 0)

_WHEEL = getattr(QtCore.QEvent.Type, "Wheel", getattr(QtCore.QEvent, "Wheel", None))
_NO_SCROLL_PHASE = getattr(QtCore.Qt, "NoScrollPhase", None)
_VIEW_CLASS = "Gui::View3DInventorViewer"

_FILTER = None


def _prefs():
    return FreeCAD.ParamGet(PARAM_PATH)


def degrees_per_step() -> float:
    return _prefs().GetFloat("DegreesPerStep", DEFAULT_DEGREES_PER_STEP)


def invert_direction() -> bool:
    return _prefs().GetBool("InvertDirection", False)


def smoothing_ms() -> float:
    return _prefs().GetFloat("SmoothingMs", DEFAULT_SMOOTHING_MS)


def _is_precise_scroll(event) -> bool:
    if event.pixelDelta().isNull():
        return False
    phase = event.phase()
    if _NO_SCROLL_PHASE is not None:
        return phase != _NO_SCROLL_PHASE
    return phase != 0


def _horizontal_delta(event) -> float:
    """Horizontal scroll delta in wheel units, or 0.0 if not a horizontal wheel event."""
    dx = event.angleDelta().x()
    dy = event.angleDelta().y()
    if dx == 0:
        dx = event.pixelDelta().x()
        dy = event.pixelDelta().y()
    if dx == 0 or abs(dx) <= abs(dy):
        return 0.0
    return float(dx)


def _rotation_axis(modifiers):
    if modifiers & QtCore.Qt.ShiftModifier:
        return _AXIS_X
    if modifiers & QtCore.Qt.ControlModifier:
        return _AXIS_Y
    return _AXIS_Z


def _viewer_widget(obj):
    """Return the 3D viewer widget that contains the event target, or None."""
    widget = obj if isinstance(obj, QtWidgets.QWidget) else None
    while widget is not None:
        try:
            if widget.metaObject().className() == _VIEW_CLASS:
                return widget
            parent = widget.parentWidget() if widget.isWidgetType() else None
        except Exception:
            return None
        widget = parent
    return None


def _find_view(widget):
    try:
        docs = list(FreeCAD.listDocuments().values())
    except Exception:
        return None
    for doc in docs:
        try:
            gui_doc = FreeCADGui.getDocument(doc.Name)
            if gui_doc is None:
                continue
            views = gui_doc.mdiViewsOfType("Gui::View3DInventor")
        except Exception:
            continue
        for view in views:
            try:
                if view.graphicsView() is widget:
                    return view
            except Exception:
                continue
    return None


def _rotation_for(delta: float, modifiers):
    angle = delta / 120.0 * degrees_per_step()
    if invert_direction():
        angle = -angle
    return FreeCAD.Rotation(_rotation_axis(modifiers), angle)


class ViewAnimator(QtCore.QObject):
    """Smoothly interpolates a view's camera toward a target orientation."""

    def __init__(self, view):
        super().__init__()
        self._view = view
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)
        self._start_orientation = None
        self._target = None
        self._last_applied = None
        self._started_at = 0.0

    def rotate_by(self, rotation) -> None:
        view = self._view
        if view is None:
            return
        current = view.getCameraOrientation()
        base = current if self._target is None else self._target
        target = rotation * base
        self._start_orientation = current
        self._target = target
        self._last_applied = current
        self._started_at = time.monotonic()
        if smoothing_ms() <= 0.0:
            self._apply(target)
            self._clear()
            return
        if not self._timer.isActive():
            self._timer.start()

    def _tick(self) -> None:
        view = self._view
        if view is None or self._target is None:
            self._clear()
            return
        try:
            current = view.getCameraOrientation()
            if self._last_applied is not None and not current.isSame(self._last_applied, 1e-4):
                self._clear()
                return
            duration = max(smoothing_ms(), float(TICK_MS)) / 1000.0
            elapsed = time.monotonic() - self._started_at
            t = min(1.0, elapsed / duration)
            eased = 1.0 - (1.0 - t) * (1.0 - t)
            orientation = self._start_orientation.slerp(self._target, eased)
            self._apply(orientation)
            self._last_applied = orientation
            if t >= 1.0:
                self._clear()
        except Exception:
            self._clear()

    def _apply(self, orientation) -> None:
        view = self._view
        was_animated = view.isAnimationEnabled()
        if was_animated:
            view.setAnimationEnabled(False)
        try:
            view.setCameraOrientation(orientation)
        finally:
            if was_animated:
                view.setAnimationEnabled(True)
        view.redraw()

    def _clear(self) -> None:
        self._timer.stop()
        self._start_orientation = None
        self._target = None
        self._last_applied = None
        self._started_at = 0.0


_ANIMATORS: dict[int, ViewAnimator] = {}


def _animator_for(view) -> ViewAnimator:
    key = id(view)
    animator = _ANIMATORS.get(key)
    if animator is None or animator._view is not view:
        animator = ViewAnimator(view)
        _ANIMATORS[key] = animator
    return animator


def _rotate(view, delta: float, modifiers) -> None:
    _animator_for(view).rotate_by(_rotation_for(delta, modifiers))


class WheelFilter(QtCore.QObject):
    def eventFilter(self, obj, event):
        try:
            if event.type() != _WHEEL:
                return False
            if _is_precise_scroll(event):
                return False
            delta = _horizontal_delta(event)
            if delta == 0.0:
                return False
            widget = _viewer_widget(obj)
            if widget is None:
                return False
            try:
                if obj is not widget.viewport():
                    return False
            except Exception:
                return False
            view = _find_view(widget)
            if view is None:
                return False
            _rotate(view, delta, event.modifiers())
            event.accept()
            return True
        except Exception as exc:
            FreeCAD.Console.PrintError(f"SideWheel: event handling failed: {exc}\n")
            return False


def start() -> None:
    global _FILTER
    if _FILTER is not None:
        return
    app = QtWidgets.QApplication.instance()
    if app is None:
        return
    _FILTER = WheelFilter()
    app.installEventFilter(_FILTER)


def stop() -> None:
    global _FILTER
    if _FILTER is None:
        return
    app = QtWidgets.QApplication.instance()
    if app is not None:
        app.removeEventFilter(_FILTER)
    _FILTER = None
    for animator in _ANIMATORS.values():
        animator._clear()
    _ANIMATORS.clear()
