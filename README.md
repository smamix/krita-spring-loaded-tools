# Spring-Loaded Tools for Krita

[![Krita](https://img.shields.io/badge/Krita-5.x-orange?logo=krita&logoColor=white)](https://krita.org)
[![Platform](https://img.shields.io/badge/Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)]()
[![License](https://img.shields.io/badge/License-GPL--3.0--or--later-blue)]()

Photoshop / Clip Studio Paint style **spring-loaded tool shortcuts** for [Krita](https://krita.org).

**Quick tap** a tool key → switch to that tool **permanently**.
**Press and hold** the key → use the tool **temporarily**, and **release to switch back** to the tool you were using before.

The same tap/hold behavior works for the **eraser** (`E`), and it works with plain keys, `Shift+key`, and modifier shortcuts such as `Ctrl+key`, `Alt+key`, `Meta/⌘+key`, and `Ctrl+Shift+key`.

---

## Features

- **Tap vs. hold** — a fast tap switches permanently; holding past a configurable delay (default **200 ms**) switches temporarily and restores the previous tool on release.
- **Spring-loaded eraser** — hold `E` to erase temporarily, release to return to your brush; quick-tap `E` toggles eraser mode permanently.
- **Modifier shortcuts supported** — `Ctrl`, `Alt`, `Meta/Command`, `Shift`, and combinations. On macOS the Command (⌘) key is handled through Qt's portable shortcut mapping automatically.
- **Follows your shortcuts** — the plugin reads Krita's own tool actions, so any single-key / `Shift+key` / modifier shortcut you assign to a tool (or to *Set eraser mode*) becomes spring-loaded within ~2 seconds. No plugin editing required.
- **Only tools are affected** — shortcuts that do not activate a toolbox tool (undo, save, copy/paste, brush-size, filters, …) are never intercepted.
- **Typing-safe** — keys typed into text fields, spin boxes, editable combos, dialogs, etc. behave normally.
- **Auto-repeat safe** — holding a key does not flicker or repeatedly toggle the tool/eraser.
- **Cross-platform** — pure Python + PyQt5, no compiled code and no OS-specific calls. Same zip on Windows, Linux, and macOS.

---

## Requirements

- [Krita](https://krita.org) **5.x** with Python plugin support enabled (included in the official Krita.org, Steam, and AppImage builds).
- Linux distribution packages may split PyKrita into a separate package; install it if Krita has no *Tools → Scripts* menu.

---

## Installation

### Option A — Install the release zip (recommended)

1. Download `spring-loaded-tools_1.0.0_krita-plugin.zip` from the [Releases](../../releases) page.
2. In Krita: **Tools → Scripts → Import Python Plugin from File…** and select the zip.
3. Restart Krita.
4. If prompted, enable **Spring-Loaded Tools** in **Settings → Configure Krita → Python Plugin Manager**, then restart again.

### Option B — Manual copy

Copy **both** items into Krita's `pykrita` resource folder:

- `springloadedtools.desktop`
- the `springloadedtools/` folder (containing `__init__.py`)

| OS | `pykrita` folder |
|---|---|
| Windows | `%APPDATA%\krita\pykrita\` |
| Linux | `~/.local/share/krita/pykrita/` |
| Linux (Flatpak) | `~/.var/app/org.kde.krita/data/krita/pykrita/` |
| macOS | `~/Library/Application Support/krita/pykrita/` |

Restart Krita and enable the plugin if needed.

### From source

Clone or download this repository and copy `springloadedtools.desktop` + `springloadedtools/` into the `pykrita` folder above.

---

## Usage

Open or create a **document** (the toolbox is disabled on Krita's start screen), pick a tool such as the Brush (`B`), then:

- **Tap `G`** quickly → Gradient tool becomes active and stays active.
- **Hold `G`** for about half a second → Gradient is active while held; **release `G`** → you are back on the Brush.
- **Hold `E`** → eraser is on while held; release → previous eraser state is restored. **Tap `E`** → normal permanent eraser toggle.

### Default shortcuts detected

The exact list is whatever your Krita configuration currently binds to tools; with Krita's defaults it includes:

| Shortcut | Tool |
|---|---|
| `B` | Freehand Brush |
| `N` | Line |
| `F` | Fill |
| `G` | Gradient |
| `T` | Move |
| `C` | Crop |
| `J` | Elliptical Selection |
| `P` | Color Sampler |
| `Q` | Multibrush |
| `Shift+R` | Rectangle shape |
| `Shift+J` | Ellipse shape |
| `Ctrl+R` | Rectangular Selection |
| `Ctrl+T` | Transform |
| `E` | Eraser mode (hold = temporary, release = restore) |

> A normal quick chord (for example `Ctrl` held, tap `T`, release `T` quickly) is below the hold threshold, so it behaves exactly like Krita's default. The temporary/revert behavior only appears when the final key is held past the delay.

### Assign your own shortcut

1. **Settings → Configure Krita → Keyboard Shortcuts**.
2. Find the tool action (or **Set eraser mode**) and assign a single key, `Shift+key`, or a modifier combination.
3. Click **OK**.

The plugin refreshes its shortcut map automatically (every ~2 seconds and on window/view changes).

---

## Settings

- **Tools → Scripts → Spring-Loaded Tools (Tap/Hold)** — enable/disable the plugin (checkable menu item).
- **Tools → Scripts → Spring-Loaded Hold Delay…** — hold threshold in milliseconds (default `200`, range `50–2000`).

Settings are stored by Krita in the `[springloadedtools]` group of `kritarc` (`enabled`, `hold_ms`).

---

## How it works

The plugin installs a Qt event filter on the application. It observes `ShortcutOverride` events (which Qt sends before a shortcut is triggered) to record the press and the tool/eraser state, then handles the matching `KeyRelease`.

- For **tools**, Krita performs the native tool switch; the plugin only remembers the previous tool and clicks its toolbox button (or triggers its action) to restore it after a long hold.
- For the **eraser toggle**, the plugin suppresses the native toggle for the held key and drives the checkable `erase_action` itself, so auto-repeat cannot flip the state repeatedly.
- Key auto-repeat release/press pairs are ignored until the physical release.
- Only shortcuts present in the tool-action map or the eraser action are ever consumed; everything else is passed through untouched.

No files are written by the plugin itself and no network access is used.

---

## Troubleshooting

- **Nothing happens:** confirm the plugin is enabled in the Python Plugin Manager and **restart Krita** after installing/updating.
- **Hold never reverts:** hold the final key a little longer than the configured delay; make sure a document is open and focus is on the canvas, not a text field.
- **Keys type into a field instead of switching tools:** this is intentional — text entry widgets are ignored. Click the canvas first.
- **A shortcut still does the old thing:** the plugin only spring-loads shortcuts bound to **tools** or the eraser. Rebind the action in Keyboard Shortcuts and wait ~2 seconds.
- **After updating:** fully quit Krita (check the system tray / Task Manager) and reopen it so the new Python code loads.

---

## Contributing

Issues and pull requests are welcome. The entire plugin is the single file `springloadedtools/__init__.py` plus its `.desktop` entry. Please keep changes cross-platform and avoid adding compiled dependencies.

---

## License

Copyright © Spring-Loaded Tools contributors.

This program is free software: you can redistribute it and/or modify it under the terms of the **GNU General Public License version 3 or later**, as published by the Free Software Foundation. See [LICENSE](LICENSE) for the full text.
