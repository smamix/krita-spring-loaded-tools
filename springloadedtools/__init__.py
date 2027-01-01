# SPDX-License-Identifier: GPL-3.0-or-later
# Spring-loaded tool shortcuts for Krita (Photoshop/CSP style):
# Quick tap switches permanently; press-and-hold switches temporarily and reverts on release.

import time

from PyQt5 import QtCore, QtGui, QtWidgets
from krita import Krita, Extension

#: Plugin version (kept in sync with springloadedtools.desktop and the git tag).
__version__ = "1.0.1"


class SpringLoadedTools(Extension):
    SETTINGS_GROUP = "springloadedtools"
    # Checkable mode-toggle actions that are spring-loaded like the tools
    # (hold = temporary state, release after a long hold = restore previous).
    MODE_ACTION_IDS = ("erase_action",)
    # Tool shortcuts resolve to a single letter/digit key with any standard
    # modifier combination (Shift/Ctrl/Alt/Meta). Keys not bound to a tool or
    # eraser (Space pan, X/D color swaps, ...) never enter the shortcut maps.

    def __init__(self, parent):
        super(SpringLoadedTools, self).__init__(parent)
        self.krita = Krita.instance()
        self.enabled = True
        self.hold_ms = 200
        self.active_presses = {}      # event.key() -> dict(tool_id, prev_tool, start)
        self.shortcut_map = {}        # PortableText shortcut -> tool_id
        self.tool_actions = {}        # tool_id -> QAction (may be None)
        self.mode_actions = {}        # PortableText shortcut -> checkable mode QAction
        self._toolbox_buttons = []    # cached KoToolBoxButton list from the last refresh
        self._toggle_actions = []
        self._filter_installed = False
        self._timer = None

        self._load_settings()

    def _load_settings(self):
        try:
            en = self.krita.readSetting(self.SETTINGS_GROUP, "enabled", "true")
            self.enabled = str(en).strip().lower() not in ("false", "0", "off", "no")
        except Exception:
            self.enabled = True
        try:
            ms = int(self.krita.readSetting(self.SETTINGS_GROUP, "hold_ms", "200"))
            self.hold_ms = max(50, min(2000, ms))
        except Exception:
            self.hold_ms = 200

    def setup(self):
        app = QtWidgets.QApplication.instance()
        if app is not None and not self._filter_installed:
            app.installEventFilter(self)
            self._filter_installed = True

        self._refresh_tools()

        # Keep toolbox mapping and shortcut cache fresh (handles new windows, shortcut edits)
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(2000)
        self._timer.timeout.connect(self._safe_refresh)
        self._timer.start()

        try:
            notif = self.krita.notifier()
            if notif is not None:
                notif.windowCreated.connect(self._on_window_or_view)
                notif.viewCreated.connect(self._on_window_or_view)
                notif.applicationClosing.connect(self._on_app_closing)
                # Re-read shortcuts promptly when Krita configuration is saved.
                # (There is no dedicated "shortcuts changed" signal, so the 2 s
                # timer remains as a fallback for the shortcut editor.)
                try:
                    notif.configurationChanged.connect(self._on_window_or_view)
                except Exception:
                    pass
        except Exception:
            pass

    def _on_window_or_view(self, *args):
        QtCore.QTimer.singleShot(600, self._safe_refresh)

    def _on_app_closing(self):
        try:
            self.active_presses.clear()
            if self._timer is not None:
                self._timer.stop()
            app = QtWidgets.QApplication.instance()
            if app is not None and self._filter_installed:
                app.removeEventFilter(self)
                self._filter_installed = False
        except Exception:
            pass

    def createActions(self, window):
        try:
            act = window.createAction("springloaded_tools_enabled", "Spring-Loaded Tools (Tap/Hold)", "tools/scripts")
            if act is not None:
                act.setCheckable(True)
                act.setChecked(self.enabled)
                act.triggered.connect(self._on_toggle_action)
                self._toggle_actions.append(act)
                act.destroyed.connect(self._prune_dead_actions)

            dact = window.createAction("springloaded_tools_hold_ms", "Spring-Loaded Hold Delay...", "tools/scripts")
            if dact is not None:
                dact.triggered.connect(self._show_delay_dialog)
        except Exception:
            pass

    def _prune_dead_actions(self, *args):
        alive = []
        for a in self._toggle_actions:
            try:
                a.isCheckable()
                alive.append(a)
            except RuntimeError:
                pass
        self._toggle_actions = alive

    def _on_toggle_action(self, checked):
        self.set_enabled(bool(checked))

    def set_enabled(self, value):
        self.enabled = bool(value)
        if not self.enabled:
            self.active_presses.clear()
        try:
            self.krita.writeSetting(self.SETTINGS_GROUP, "enabled", "true" if self.enabled else "false")
        except Exception:
            pass
        self._prune_dead_actions()
        for a in self._toggle_actions:
            try:
                if a.isChecked() != self.enabled:
                    a.setChecked(self.enabled)
            except RuntimeError:
                pass

    def set_hold_ms(self, ms):
        self.hold_ms = max(50, min(2000, int(ms)))
        try:
            self.krita.writeSetting(self.SETTINGS_GROUP, "hold_ms", str(self.hold_ms))
        except Exception:
            pass

    def _show_delay_dialog(self, *args):
        parent = None
        try:
            w = self.krita.activeWindow()
            if w is not None:
                parent = w.qwindow()
        except Exception:
            pass
        val, ok = QtWidgets.QInputDialog.getInt(
            parent,
            "Spring-Loaded Hold Delay",
            "Hold time before release reverts the tool (ms):",
            self.hold_ms, 50, 2000, 10
        )
        if ok:
            self.set_hold_ms(val)

    # ---------------- Toolbox & shortcut mapping ----------------

    def _safe_refresh(self):
        try:
            self._refresh_tools()
        except Exception:
            pass

    def _active_window_qwidget(self):
        try:
            w = self.krita.activeWindow()
            if w is not None and w.qwindow() is not None:
                return w.qwindow()
            wins = self.krita.windows()
            if wins:
                return wins[0].qwindow()
        except Exception:
            pass
        return None

    def _collect_toolbox_buttons(self):
        app = QtWidgets.QApplication.instance()
        if app is None:
            return []
        result = []
        try:
            # QApplication.allWidgets() already returns every live widget, so a
            # second recursive findChildren() walk over the top-level windows
            # would only duplicate the same tree scan.
            for wd in app.allWidgets():
                try:
                    if wd.metaObject().className() == "KoToolBoxButton" and wd.isCheckable():
                        result.append(wd)
                except RuntimeError:
                    continue
        except Exception:
            pass
        return result

    def _buttons_for_active_window(self):
        all_btns = self._collect_toolbox_buttons()
        qwin = self._active_window_qwidget()
        if qwin is not None:
            local = []
            for b in all_btns:
                try:
                    if qwin.isAncestorOf(b):
                        local.append(b)
                except RuntimeError:
                    continue
            if local:
                return local
        return all_btns

    @staticmethod
    def _valid_combo_text(s):
        """Accept one letter/digit key with only standard modifiers."""
        if not s:
            return ""
        allowed_mods = {"Shift", "Ctrl", "Alt", "Meta"}
        parts = s.split("+")
        key = parts[-1]
        for mod in parts[:-1]:
            if mod not in allowed_mods:
                return ""  # rejects Keypad/Num and any non-standard token
        if len(key) != 1 or not key.isalnum():
            return ""
        return s

    @staticmethod
    def _normalize_seq_string(qseq):
        if qseq is None or qseq.isEmpty():
            return ""
        # Reject multi-stroke sequences (like "Ctrl+K, Ctrl+C")
        try:
            if qseq.count() != 1:
                return ""
        except Exception:
            pass
        s = qseq.toString(QtGui.QKeySequence.PortableText)
        return SpringLoadedTools._valid_combo_text(s)

    def _refresh_tools(self):
        k = self.krita
        shortcut_map = {}
        tool_actions = {}
        buttons = self._buttons_for_active_window()
        self._toolbox_buttons = buttons
        for b in buttons:
            try:
                tool_id = b.objectName()
            except RuntimeError:
                continue
            if not tool_id or tool_id == "InteractionTool":
                continue
            try:
                act = k.action(tool_id)
            except Exception:
                act = None
            if act is not None:
                s = self._normalize_seq_string(act.shortcut())
                if s and s not in shortcut_map:
                    shortcut_map[s] = tool_id
                    tool_actions[tool_id] = act
        self.shortcut_map = shortcut_map
        self.tool_actions = tool_actions

        # Checkable mode toggles (e.g. E = eraser mode). Read their current
        # shortcut from the action so user rebindings are followed automatically.
        mode_actions = {}
        for action_id in self.MODE_ACTION_IDS:
            try:
                act = k.action(action_id)
            except Exception:
                act = None
            if act is None or not act.isCheckable():
                continue
            s = self._normalize_seq_string(act.shortcut())
            if s and s not in mode_actions:
                mode_actions[s] = act
        self.mode_actions = mode_actions

    def _tool_buttons(self):
        """Cached toolbox buttons; rebuild the cache if it is empty or destroyed."""
        cached = getattr(self, "_toolbox_buttons", None)
        if cached:
            alive = []
            destroyed = False
            for b in cached:
                try:
                    b.objectName()  # raises RuntimeError once the C++ button is gone
                    alive.append(b)
                except RuntimeError:
                    destroyed = True
                    continue
            if not destroyed:
                return cached
            if alive:
                self._toolbox_buttons = alive
                return alive
        fresh = self._buttons_for_active_window()
        self._toolbox_buttons = fresh
        return fresh

    def current_tool_id(self):
        for b in self._tool_buttons():
            try:
                if b.isChecked():
                    return b.objectName()
            except RuntimeError:
                continue
        return None

    def _switch_to_tool(self, tool_id):
        if not tool_id:
            return False
        try:
            if self.current_tool_id() == tool_id:
                return True
        except Exception:
            pass
        # Prefer clicking the toolbox button for the active window (native Krita path).
        # Reuse the cached button list so a revert does not re-walk every widget.
        for b in self._tool_buttons():
            try:
                if b.objectName() == tool_id and b.isEnabled():
                    b.click()
                    if self.current_tool_id() == tool_id:
                        return True
                    break
            except RuntimeError:
                continue
        # Fallback to triggering the action
        try:
            act = self.tool_actions.get(tool_id) or self.krita.action(tool_id)
            if act is not None:
                act.trigger()
                return True
        except Exception:
            pass
        return False

    # ---------------- Context guards ----------------

    def _context_allows_spring(self):
        app = QtWidgets.QApplication.instance()
        if app is None:
            return False
        try:
            if app.activeModalWidget() is not None:
                return False
            if app.activePopupWidget() is not None:
                return False
        except Exception:
            return False

        fw = app.focusWidget()
        if fw is None:
            return False

        # Walk focus widget and ancestors to catch line edits inside compound widgets
        w = fw
        depth = 0
        while w is not None and depth < 30:
            depth += 1
            try:
                if (w.inherits("QLineEdit") or w.inherits("QTextEdit") or w.inherits("QPlainTextEdit")
                        or w.inherits("QAbstractSpinBox")):
                    return False
                if w.inherits("QComboBox") and w.isEditable():
                    return False
                if w.inherits("QAbstractItemView"):
                    if w.state() == QtWidgets.QAbstractItemView.EditingState:
                        return False
                if w.inherits("QDialog"):
                    return False
                w = w.parentWidget()
            except RuntimeError:
                break
            except Exception:
                break
        return True

    # ---------------- Event filter ----------------

    def eventFilter(self, obj, event):
        try:
            et = event.type()
            if et == QtCore.QEvent.ShortcutOverride:
                return self._handle_override(event)
            if et == QtCore.QEvent.KeyRelease:
                return self._handle_release(event)
            if et == QtCore.QEvent.KeyPress:
                return self._handle_press(event)
        except Exception:
            return False
        return False

    @staticmethod
    def _combo_from_key(k, mods):
        # Support any combination of the standard modifiers (Shift/Ctrl/Alt/Meta).
        # On macOS, Qt reports the Command key as ControlModifier, so Cmd+key
        # shortcuts are represented and matched exactly like Ctrl+key elsewhere.
        # Keypad/group-switch modifiers are masked out so numpad input is ignored.
        std_mods = int(mods) & (
            int(QtCore.Qt.ShiftModifier) | int(QtCore.Qt.ControlModifier)
            | int(QtCore.Qt.AltModifier) | int(QtCore.Qt.MetaModifier))
        combo_str = QtGui.QKeySequence(int(k) | std_mods).toString(
            QtGui.QKeySequence.PortableText)
        return SpringLoadedTools._valid_combo_text(combo_str)

    def _handle_override(self, event):
        # ShortcutOverride is delivered before Krita's QAction shortcut consumes
        # the KeyPress, so this is where we intercept spring-loaded keys.
        try:
            if not self.enabled:
                return False
            k = event.key()

            # Fast path for the auto-repeat overrides of a key already held:
            # no key-sequence build or context walk is needed.
            existing = self.active_presses.get(k)
            if existing is not None:
                # Keep suppressing a mode toggle so its native shortcut cannot
                # fire repeatedly while the key is held.
                if existing.get("kind") == "mode":
                    event.accept()
                    return True
                return False

            combo_str = self._combo_from_key(k, int(event.modifiers()))
            if not combo_str:
                return False

            # Resolve the binding first so keys unrelated to tools/eraser skip
            # the (comparatively expensive) focus-widget context walk.
            mode_act = self.mode_actions.get(combo_str)
            tool_id = self.shortcut_map.get(combo_str)
            if mode_act is None and tool_id is None:
                return False

            if not self._context_allows_spring():
                return False

            # ---- Checkable mode toggle (eraser E, ...) ----
            if mode_act is not None:
                prev_checked = bool(mode_act.isChecked())
                # Apply the temporary ON state now; we swallow the native toggle.
                try:
                    if not mode_act.isChecked():
                        mode_act.trigger()
                except Exception:
                    pass
                self.active_presses[k] = {
                    "kind": "mode",
                    "action": mode_act,
                    "prev_checked": prev_checked,
                    "start": time.monotonic(),
                }
                event.accept()
                return True  # override the native shortcut for this press

            # ---- Tool shortcut: observe only; Krita switches natively ----
            try:
                prev_tool = self.current_tool_id()
            except Exception:
                prev_tool = None
            self.active_presses[k] = {
                "kind": "tool",
                "tool_id": tool_id,
                "prev_tool": prev_tool,
                "start": time.monotonic(),
            }
        except Exception:
            return False
        return False

    def _handle_press(self, event):
        k = event.key()
        # A spring-held key whose shortcut we overrode now arrives as a normal
        # KeyPress: consume it (and its auto-repeats) so it does nothing else.
        if k in self.active_presses:
            return True
        # Other presses (including tool shortcuts Krita handles itself) pass through.
        return False

    def _set_action_checked(self, act, target):
        try:
            for _ in range(4):
                if bool(act.isChecked()) == bool(target):
                    return
                act.trigger()
        except Exception:
            pass

    def _handle_release(self, event):
        k = event.key()
        info = self.active_presses.get(k)
        if info is None:
            return False
        # While held, Qt emits auto-repeat release/press pairs. Keep the hold
        # state until the real (non-auto-repeat) release arrives.
        if event.isAutoRepeat():
            return True
        self.active_presses.pop(k, None)
        elapsed_ms = (time.monotonic() - info["start"]) * 1000.0

        if info.get("kind") == "mode":
            act = info["action"]
            prev_checked = bool(info["prev_checked"])
            # Long hold: restore the state from before the press.
            # Quick tap: behave like a normal toggle (end on the opposite state).
            target = prev_checked if elapsed_ms >= self.hold_ms else (not prev_checked)
            self._set_action_checked(act, target)
            return True

        # Tool spring: long hold reverts to the previous tool; quick tap keeps it.
        if elapsed_ms >= self.hold_ms:
            prev = info["prev_tool"]
            try:
                cur = self.current_tool_id()
            except Exception:
                cur = None
            # Revert only if the temporary tool is still the active tool
            # (don't stomp on a tool the user deliberately picked meanwhile)
            if prev and prev != cur and cur == info["tool_id"]:
                self._switch_to_tool(prev)
        return True


def _register():
    inst = Krita.instance()
    ext = SpringLoadedTools(inst)
    inst.addExtension(ext)
    # Keep a reference on Krita object so it isn't garbage collected
    setattr(inst, "_spring_loaded_tools_ext", ext)


_register()
