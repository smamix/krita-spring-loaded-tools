# Changelog

All notable changes to **Spring-Loaded Tools for Krita** are documented here.
The version in `springloadedtools/__init__.py` (`__version__`),
`springloadedtools.desktop` (`X-KDE-PluginInfo-Version`), the release zip name,
and the Git tag are kept in sync.

## [1.0.1] - 2027-01-01

Performance-only update; no intended behavior change.

### Changed

- Cache the toolbox button list discovered by the periodic refresh and reuse it
  for current-tool lookups and tool restoration. A hold/release cycle previously
  re-walked every widget in Krita several times via `QApplication.allWidgets()`;
  it now iterates the cached toolbox buttons, rebuilding the cache automatically
  if the cached buttons are destroyed.
- Resolve the shortcut binding before running the text-field/dialog context walk,
  so keys not bound to a tool or eraser skip the ancestor walk entirely.
- Handle auto-repeat `ShortcutOverride` events for an already-held key without
  rebuilding the key sequence or re-checking the context.

### Fixed

- Corrected an outdated code comment that said modifier shortcuts were ignored;
  Ctrl/Alt/Meta combinations are and were supported through the portable
  shortcut mapping.

## [1.0.0] - 2026-12-30

First public release.

### Added

- **Tap vs. hold tool shortcuts** — a quick tap switches permanently; holding a
  tool key past a configurable delay (default 200 ms) switches temporarily and
  restores the previous tool on release.
- **Spring-loaded eraser** on `E` — hold to erase temporarily, release to
  restore the previous eraser state; quick tap toggles eraser mode normally.
- **Modifier shortcuts** — plain keys, `Shift+key`, and combinations involving
  `Ctrl`, `Alt`, `Meta`/Command, and `Shift` are supported through Qt portable
  shortcut text, so macOS Command (⌘) shortcuts work without platform code.
- **Follows Krita's own shortcuts** — any single-key / `Shift+key` / modifier
  shortcut assigned to a tool action (or to *Set eraser mode*) is detected
  automatically within about 2 seconds.
- **Tools-only interception** — only shortcuts bound to a toolbox tool or the
  eraser toggle are handled; all other Krita commands pass through untouched.
- **Typing-safe** — text fields, spin boxes, editable combos, and dialogs are
  ignored.
- **Auto-repeat safe** — held keys do not flicker or repeatedly toggle the
  tool/eraser; repeat press/release pairs are collapsed until physical release.
- **Configurable hold delay** via *Tools → Scripts → Spring-Loaded Hold Delay…*
  (50–2000 ms), plus an enable/disable menu item.
- **Cross-platform** — pure Python + PyQt5, no compiled or OS-specific code
  (Windows, Linux, macOS).
