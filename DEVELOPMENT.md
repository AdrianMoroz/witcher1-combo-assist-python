# Developer guide

This document describes the implementation and the parameters used by the Python reference edition. See [README.md](README.md) for installation and player-facing controls.

## Persistent behavior

Assistance and individual attack chains have separate states:

- **Assist OFF:** no automatic clicks; physical controls function normally.
- **Assist ON, waiting:** stays enabled indefinitely until you click.
- **Assist ON, monitoring:** recognizes fresh combo cues for the current attack.

A movement limit, manual input, inactivity timeout, chain limit, capture error,
or focus loss ends only the current chain. Assistance stays ON and waits for
a fresh in-game click. A manual left-click during monitoring also immediately
takes priority as the start of a new chain. If you held the mouse button
while switching windows, release it and deliberately click again.

F8 toggles assistance off; F12 exits the session. Both work even outside
the game when the polling loop can receive the key. If the game is not focused,
enabling assistance is refused. The input layer checks that the game is foreground and that the pointer is
still at the expected position before submitting a click. This is a conservative
guard, not knowledge of the actual enemy or UI state; a timing race is possible.

**Before opening inventory, dialogue, menus, or interacting with objects, turn
Assist OFF if you want to avoid any possibility of assistance there.** The
utility recognizes cursor images, not game state or enemies. Hotkeys pass through
to the game or other applications and may conflict with their own bindings.

## Controls

| Key | Action |
| --- | --- |
| F6 | Start recording a six-second clip |
| F7 | Stop recorder |
| P / N / U | Mark flame / other / remove label in calibration |
| Left / Right, Up / Down | Previous / next frame, jump ten frames |
| Page Up / Page Down | Previous / next recording |
| Ctrl+S | Save calibration profile |
| F8 | Toggle assistance ON or OFF (persistent until disabled or exit) |
| F12 | Exit assistance |
| Manual left click | Start a new attack, taking priority over the previous chain |
| Right click, Esc, Tab, Space, Shift/Ctrl/Alt, letter/number keys | End current chain, leave assistance ON |

The toggle and exit keys are configurable. Launcher arguments are forwarded
to Python, so the following commands work in Windows Command Prompt:

```bat
live.bat --toggle-key F9 --exit-key F11
live.bat --no-sound
dry-run.bat --max-movement 300
```

All commands can also be combined. F1–F12 are supported; toggle and exit must
be different. Keys are not intercepted, so choose ones not bound to game
actions, Steam screenshots or other software. Optional toggle sounds use
Windows system sound aliases; their audibility and distinctiveness depend on
your sound scheme. The terminal also reports each toggle in plain text.

## Settings

Configuration lives in `settings.py`:

| Setting | Default |
| --- | --- |
| Toggle / exit keys | F8 / F12 |
| Toggle sounds | Enabled (optional, non-blocking) |
| Poll rate | 60 Hz |
| Maximum cursor distance from initial click | 200 px |
| Wait for initial manual click | No timeout |
| Wait for initial mouse release | 3 seconds |
| Inactivity timeout for current chain | 5 seconds |
| Maximum chain duration | 45 seconds |
| Maximum automatic clicks per chain | 8 |
| Clear frames required before cue | 2 |
| Matching frames required | 2 |
| Minimum click interval | 0.24 seconds |

The movement limit and timeouts are per-chain, not global. A higher movement
limit allows more tracking but also permits a larger change in target location.
Capture dimensions, cursor background and draw offset are part of the
fingerprint format; changing those requires recalibration.

## Source layout and implementation

| Module | Responsibility |
| --- | --- |
| `combo.py` | CLI, validation, and mode selection |
| `settings.py` | Central tuning parameters and paths |
| `controls.py` | Named Win32 virtual keys and cancellation controls |
| `models.py` | Shared cursor and target data structures |
| `windows.py` | Win32 capture, input, and foreground-game guards |
| `recording.py` | Recording and compatible NPZ serialization |
| `calibration.py` | Tkinter calibration interface |
| `cursor_model.py` | Exact image fingerprints and profile serialization |
| `profile_store.py` | Packaged/default and local profile selection |
| `default-profile.json` | Shareable hash-only default calibration |
| `cue_gate.py` | One event per fresh flame cue and cooldown |
| `chain.py` | Persistent toggle and independent per-chain state machine |
| `assistant.py` | Connects the state machine to native input and capture |
| `control_panel.py` | Native Tkinter control panel and activity display |
| `panel_session.py` | Worker thread and thread-safe session events |
| `panel_preferences.py` | Validated local panel settings |
| `overlay.py` | Native non-activating layered status window |
| `overlay_layout.py` | Tested indicator positioning and text-size presets |
| `runtime.py` | Logging and polling timing |
| `tests/` | Platform-independent unit and mocked integration tests |

The cursor is drawn into a private fixed-format bitmap using GetCursorInfo
and DrawIconEx. The profile stores hashes of flame/non-flame cursor pixels,
not temporary Win32 handles. A sustained flame cannot repeatedly trigger clicks:
the cue gate requires a clear interval before a new confirmed match.
All recognition is local. No game files or proprietary cursor graphics
are included; recordings, profiles and logs are ignored by Git.

Additional module: `local_files.py` performs atomic writes of preferences, profiles and recordings, preventing partial writes from replacing the previous valid calibration.

## Testing

Run `python -m unittest discover -v` in the project directory. The platform-independent suite mocks Win32 capture and input. GitHub Actions adds a Windows import smoke test; neither automated test suite runs the actual game.

Before a release, manually verify dry-run recognition, repeated attack chains, focus loss, toggle/exit keys, manual cancellation, calibration save/load, and both fullscreen and windowed behavior. A click log records successful SendInput submission, not in-game attack acceptance.

## Windows implementation references

- [Layered window hit-testing](https://learn.microsoft.com/windows/win32/winmsg/window-features)
- [Extended window styles](https://learn.microsoft.com/windows/win32/winmsg/extended-window-styles)
- [SetWindowPos](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-setwindowpos)
- [Named objects](https://learn.microsoft.com/windows/win32/sync/object-names)
