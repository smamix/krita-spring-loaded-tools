# SPDX-License-Identifier: GPL-3.0-or-later
"""
Automated checks for the Spring-Loaded Tools plugin.

These tests run inside Krita's own Python (PyKrita + PyQt5), for example via a
temporary startup runner plugin. They do not need pytest: call run(), which
returns (report_text, all_passed).

They exercise the pure decision logic and the event handlers with fake toolbox
buttons / actions and real Qt key events, so no document or canvas is required.
"""

import os
import time
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLUGIN_PY = os.path.normpath(os.path.join(ROOT, "springloadedtools", "__init__.py"))
DESKTOP = os.path.normpath(os.path.join(ROOT, "springloadedtools.desktop"))


class FakeButton(object):
    """A minimal stand-in for a KoToolBoxButton with exclusive group behaviour."""

    def __init__(self, name, group, enabled=True):
        self._name = name
        self._group = group
        self._checked = False
        self._enabled = enabled

    def objectName(self):
        return self._name

    def isChecked(self):
        return self._checked

    def isEnabled(self):
        return self._enabled

    def click(self):
        for b in self._group:
            b._checked = False
        self._checked = True


class DeadButton(object):
    """Mimics a Qt object whose C++ side was destroyed."""

    def objectName(self):
        raise RuntimeError("wrapped C/C++ object of type KoToolBoxButton has been deleted")


class FakeAction(object):
    def __init__(self, checkable=True, checked=False):
        self._checkable = checkable
        self._checked = checked
        self.trigger_count = 0

    def isCheckable(self):
        return self._checkable

    def isChecked(self):
        return self._checked

    def trigger(self):
        self.trigger_count += 1
        self._checked = not self._checked


def _load_plugin():
    spec = importlib.util.spec_from_file_location("slt_under_test", PLUGIN_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run():
    results = []

    def check(name, condition, detail=""):
        results.append((name, bool(condition), detail))

    try:
        from PyQt5.QtCore import QEvent, Qt
        from PyQt5.QtGui import QKeyEvent
        from krita import Krita

        slt = _load_plugin()

        def key_event(kind, key, mods=Qt.NoModifier, auto_repeat=False):
            return QKeyEvent(kind, key, mods, "", auto_repeat)

        # ---- T1: version metadata stays in sync ---------------------------
        try:
            check("T1 plugin __version__ is 1.0.1", getattr(slt, "__version__", "") == "1.0.1",
                  "got %r" % getattr(slt, "__version__", None))
            desktop_version = ""
            with open(DESKTOP, "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("X-KDE-PluginInfo-Version="):
                        desktop_version = line.split("=", 1)[1].strip()
            check("T1 .desktop version is 1.0.1", desktop_version == "1.0.1",
                  "got %r" % desktop_version)
        except Exception as exc:  # noqa: BLE001
            check("T1 version metadata", False, repr(exc))

        # ---- T2: shortcut string validation --------------------------------
        try:
            v = slt.SpringLoadedTools._valid_combo_text
            check("T2 accepts B", v("B") == "B")
            check("T2 accepts Shift+R", v("Shift+R") == "Shift+R")
            check("T2 accepts Ctrl+T", v("Ctrl+T") == "Ctrl+T")
            check("T2 accepts Alt+E", v("Alt+E") == "Alt+E")
            check("T2 accepts Meta+A", v("Meta+A") == "Meta+A")
            check("T2 rejects F5 (multi-char key)", v("F5") == "")
            check("T2 rejects chord sequences", v("Ctrl+K, Ctrl+C") == "")
            check("T2 rejects unknown modifier token", v("Keypad+5") == "")
            check("T2 rejects empty", v("") == "")
        except Exception as exc:  # noqa: BLE001
            check("T2 shortcut validation", False, repr(exc))

        # ---- T3: real Qt key -> portable shortcut ---------------------------
        try:
            c = slt.SpringLoadedTools._combo_from_key
            check("T3 G -> G", c(Qt.Key_G, Qt.NoModifier) == "G", c(Qt.Key_G, Qt.NoModifier))
            check("T3 Shift+R -> Shift+R",
                  c(Qt.Key_R, int(Qt.ShiftModifier)) == "Shift+R",
                  c(Qt.Key_R, int(Qt.ShiftModifier)))
            check("T3 Ctrl+T -> Ctrl+T",
                  c(Qt.Key_T, int(Qt.ControlModifier)) == "Ctrl+T",
                  c(Qt.Key_T, int(Qt.ControlModifier)))
        except Exception as exc:  # noqa: BLE001
            check("T3 combo from key", False, repr(exc))

        # Build one real extension instance (safe: no document needed).
        ext = slt.SpringLoadedTools(Krita.instance())
        ext.enabled = True
        ext.hold_ms = 200
        ext.active_presses = {}
        ext.shortcut_map = {}
        ext.tool_actions = {}
        ext.mode_actions = {}
        ext._toolbox_buttons = []

        # ---- T4: toolbox button cache ---------------------------------------
        try:
            group = []
            brush = FakeButton("BrushTool", group)
            gradient = FakeButton("GradientTool", group)
            group.extend([brush, gradient])
            brush.click()  # start on the brush

            calls = {"n": 0}
            buttons = [brush, gradient]

            def fake_collect():
                calls["n"] += 1
                return buttons

            ext._buttons_for_active_window = fake_collect
            ext._toolbox_buttons = []

            first = ext._tool_buttons()
            check("T4 first access builds cache", calls["n"] == 1 and first is buttons)
            second = ext._tool_buttons()
            check("T4 second access reuses cache",
                  calls["n"] == 1
                  and [b.objectName() for b in second] == ["BrushTool", "GradientTool"])

            ext._toolbox_buttons = [DeadButton(), brush]
            alive = ext._tool_buttons()
            check("T4 destroyed buttons are filtered",
                  len(alive) == 1 and alive[0] is brush)
        except Exception as exc:  # noqa: BLE001
            check("T4 button cache", False, repr(exc))

        # ---- T5: current_tool_id reads the cache ----------------------------
        try:
            ext._toolbox_buttons = group
            check("T5 current tool is BrushTool", ext.current_tool_id() == "BrushTool",
                  ext.current_tool_id())
            gradient.click()
            check("T5 current tool follows checked button",
                  ext.current_tool_id() == "GradientTool", ext.current_tool_id())
            brush.click()
        except Exception as exc:  # noqa: BLE001
            check("T5 current_tool_id", False, repr(exc))

        # ---- T6: long hold on a tool key reverts on release -----------------
        try:
            ext.active_presses = {}
            ext.shortcut_map = {"G": "GradientTool"}
            ext.mode_actions = {}
            ext.hold_ms = 200
            ext._toolbox_buttons = group
            brush.click()
            ext._context_allows_spring = lambda: True

            press = key_event(QEvent.ShortcutOverride, Qt.Key_G)
            press_result = ext._handle_override(press)
            recorded = ext.active_presses.get(Qt.Key_G)
            check("T6 tool override is observed (not swallowed)", press_result is False)
            check("T6 records previous tool",
                  recorded is not None and recorded.get("prev_tool") == "BrushTool"
                  and recorded.get("tool_id") == "GradientTool")

            # Krita performs the native switch to Gradient.
            gradient.click()
            # Simulate a hold longer than the threshold.
            ext.active_presses[Qt.Key_G]["start"] = time.monotonic() - 1.0

            release = key_event(QEvent.KeyRelease, Qt.Key_G)
            release_result = ext._handle_release(release)
            check("T6 release handled", release_result is True)
            check("T6 press cleared", Qt.Key_G not in ext.active_presses)
            check("T6 reverted to BrushTool", ext.current_tool_id() == "BrushTool",
                  ext.current_tool_id())
        except Exception as exc:  # noqa: BLE001
            check("T6 long-hold tool revert", False, repr(exc))

        # ---- T7: quick tap keeps the new tool -------------------------------
        try:
            ext.active_presses = {}
            ext.shortcut_map = {"G": "GradientTool"}
            ext.mode_actions = {}
            ext.hold_ms = 10000  # ensure the immediate release is a "tap"
            ext._toolbox_buttons = group
            brush.click()
            ext._context_allows_spring = lambda: True

            ext._handle_override(key_event(QEvent.ShortcutOverride, Qt.Key_G))
            gradient.click()  # native switch
            ext._handle_release(key_event(QEvent.KeyRelease, Qt.Key_G))

            check("T7 quick tap keeps GradientTool",
                  ext.current_tool_id() == "GradientTool", ext.current_tool_id())
            check("T7 press cleared", Qt.Key_G not in ext.active_presses)
            brush.click()
            ext.hold_ms = 200
        except Exception as exc:  # noqa: BLE001
            check("T7 quick tap keeps tool", False, repr(exc))

        # ---- T8: eraser mode long hold restores, quick tap toggles ---------
        try:
            erase = FakeAction(checkable=True, checked=False)
            ext.active_presses = {}
            ext.shortcut_map = {}
            ext.mode_actions = {"E": erase}
            ext.hold_ms = 200
            ext._context_allows_spring = lambda: True

            # Long hold: press turns eraser on ...
            r = ext._handle_override(key_event(QEvent.ShortcutOverride, Qt.Key_E))
            check("T8 eraser override swallowed", r is True)
            check("T8 eraser turned on while held", erase.isChecked() is True)
            ext.active_presses[Qt.Key_E]["start"] = time.monotonic() - 1.0
            # ... release restores the previous (off) state.
            ext._handle_release(key_event(QEvent.KeyRelease, Qt.Key_E))
            check("T8 long release restores eraser off", erase.isChecked() is False,
                  "checked=%s" % erase.isChecked())
            check("T8 mode press cleared", Qt.Key_E not in ext.active_presses)

            # Quick tap: ends in the toggled-on state.
            erase2 = FakeAction(checkable=True, checked=False)
            ext.mode_actions = {"E": erase2}
            ext.hold_ms = 10000
            ext._handle_override(key_event(QEvent.ShortcutOverride, Qt.Key_E))
            ext._handle_release(key_event(QEvent.KeyRelease, Qt.Key_E))
            check("T8 quick tap leaves eraser toggled on", erase2.isChecked() is True,
                  "checked=%s" % erase2.isChecked())
            ext.hold_ms = 200
        except Exception as exc:  # noqa: BLE001
            check("T8 eraser spring behaviour", False, repr(exc))

        # ---- T9: unrelated keys skip the context walk ----------------------
        try:
            ext.active_presses = {}
            ext.shortcut_map = {}
            ext.mode_actions = {}
            ctx_calls = {"n": 0}

            def ctx_true():
                ctx_calls["n"] += 1
                return True

            ext._context_allows_spring = ctx_true
            r = ext._handle_override(key_event(QEvent.ShortcutOverride, Qt.Key_Z))
            check("T9 unmatched key passes through", r is False)
            check("T9 context walk skipped for unmatched key", ctx_calls["n"] == 0)
            check("T9 no press recorded", Qt.Key_Z not in ext.active_presses)

            ext.shortcut_map = {"G": "GradientTool"}
            ext._context_allows_spring = lambda: False
            r2 = ext._handle_override(key_event(QEvent.ShortcutOverride, Qt.Key_G))
            check("T9 matched key blocked by context", r2 is False)
            check("T9 context-blocked key not recorded", Qt.Key_G not in ext.active_presses)
        except Exception as exc:  # noqa: BLE001
            check("T9 context ordering", False, repr(exc))

        # ---- T10: KeyPress consumption for held keys ------------------------
        try:
            ext.active_presses = {Qt.Key_G: {"kind": "tool"}}
            check("T10 held key press consumed",
                  ext._handle_press(key_event(QEvent.KeyPress, Qt.Key_G)) is True)
            check("T10 other press passes",
                  ext._handle_press(key_event(QEvent.KeyPress, Qt.Key_H)) is False)
            ext.active_presses = {}
        except Exception as exc:  # noqa: BLE001
            check("T10 press consumption", False, repr(exc))

        # ---- T11: auto-repeat release is ignored ----------------------------
        try:
            ext.active_presses = {Qt.Key_G: {"kind": "tool", "start": time.monotonic()}}
            r = ext._handle_release(
                key_event(QEvent.KeyRelease, Qt.Key_G, auto_repeat=True))
            check("T11 auto-repeat release ignored", r is True)
            check("T11 press retained during auto-repeat", Qt.Key_G in ext.active_presses)
            ext.active_presses = {}
        except Exception as exc:  # noqa: BLE001
            check("T11 auto-repeat release", False, repr(exc))

    except Exception as exc:  # noqa: BLE001
        import traceback
        results.append(("HARNESS", False, "Failed to start tests:\n" + traceback.format_exc()))

    passed = sum(1 for _, ok, _ in results if ok)
    failed = len(results) - passed
    lines = []
    for name, ok, detail in results:
        lines.append("%s  %s%s" % ("PASS" if ok else "FAIL", name,
                                   ("\n        " + detail) if (detail and not ok) else ""))
    lines.append("")
    lines.append("TOTAL %d   PASSED %d   FAILED %d" % (len(results), passed, failed))
    lines.append("ALL TESTS PASSED" if failed == 0 else "SOME TESTS FAILED")
    return "\n".join(lines), failed == 0


if __name__ == "__main__":
    report, ok = run()
    print(report)
    raise SystemExit(0 if ok else 1)
