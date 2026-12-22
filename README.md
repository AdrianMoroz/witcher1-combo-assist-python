# Witcher 1 Combo Assist — Python edition

An experimental Windows accessibility utility for **The Witcher: Enhanced Edition**.
It detects the flaming sword cursor and clicks when the game allows a combo
continuation. Attack initiation, target selection, movement, signs and other
gameplay remain under your control.

It is an **external utility**, not an in-game mod. It does not modify game files,
read game memory, inject code into the game, or change damage, talents or
difficulty settings. Automating timed clicks does make combat easier.

## Quick start

Requirements: Windows 10/11, 64-bit Python 3.12 (including the Python launcher
and Tcl/Tk), and The Witcher: Enhanced Edition. Other Windows versions are not
tested. No administrator access is normally required.

1. Download the project as a ZIP using GitHub's **Code → Download ZIP** and
   extract it to a writable folder.
2. Install [Python 3.12](https://www.python.org/downloads/) if needed.
3. Double-click `setup.bat` once. It creates a private virtual environment and
   installs dependencies. Keep the extracted folder.
4. Open `control-panel.bat`. No terminal interaction is required after setup.
5. Choose **Start dry run**. Switch to the game, move the cursor into the game,
   press **F8**, then click an enemy once. Wait for the combo cue.
6. Press **F12** to end the dry run and return to the panel. Check Activity
   for **Would click**. Repeat in a few fights before enabling live input.
7. Choose **Start live mode**, return to the game, and press **F8** again.
   Click enemies normally; recognized follow-up attacks are automated.

Every session starts **OFF**. Starting live mode permits input but does not
enable assistance until you press the toggle key in the game. Once enabled,
assistance stays on across enemies; there is no need to rearm every attack.

Do not run two versions simultaneously. Toggle assistance off before opening inventory, dialogue or menus if you do
not want any assistance there. No game state is inspected: the tool cannot tell whether
an enemy has died or a cursor is over an interactive object.

## Controls

| Key / action | Behavior |
| --- | --- |
| F8 | Enable or disable assistance (configurable) |
| F12 | Stop the active session (configurable) |
| Manual left-click | Start a new attack while enabled |
| Right-click, Esc, Tab, Space, Shift/Ctrl/Alt, letter/number keys | End the current attack chain without disabling assistance |
| Stop session / close panel | Stop automation |

The assistant ends the current chain on focus loss, pointer movement beyond
the configured allowance, timeout or manual cancellation, then waits for a new
manual click. It rechecks the foreground game and pointer before submitting
input. These guards are conservative, not guarantees against all timing races.

### Accessibility options

- Configurable function keys (F1–F12), movement allowance, and toggle sounds.
- Optional in-game indicator showing OFF, Ready, Monitoring or Paused.
- Keyboard-operable panel and textual activity log. No color-only status cues.
- Built-in calibration means labeling images is optional.

The indicator is a separate, click-through Windows window. It works in
windowed mode on the original tester's setup, but does **not** reliably appear
in exclusive fullscreen. Borderless mode may work but has not been tested.
The detector does not depend on the indicator; toggle sounds are an alternative.
Choose a different corner or size if it covers the HUD.
Screen-reader compatibility has not been independently verified.

## Calibration

The included `default-profile.json` contains only SHA-256 fingerprints of one
confirmed flaming cursor image and two ordinary cursor images. It was derived
from a test recording and contains no captured images or game graphics.
The same calibration worked across different sword styles on the original PC.
Other cursor mods, DPI settings, game builds and rendering paths may need a
custom profile. The detector intentionally ignores unseen fingerprints.

If dry-run produces no correct events:

1. Choose **Record samples**, enter the game and press **F6** to record six
   seconds while manually fighting. F7 stops the recorder.
2. Return to the panel and select **Label recordings**. Label the actual Win32
   cursor shown on the right, not the desktop patch on the left.
3. Mark at least 3 recognizable flame frames with P and 5 ordinary frames with
   N. U removes a label. Arrows navigate frames; Up/Down jump ten frames;
   Page Up/Down navigate recordings; Ctrl+S or **Save profile** saves.
4. Close the labeler and test another fight in dry-run before trying live mode.

If the actual flame never appears in the right preview, do not mislabel another
image. This rendering configuration may not be compatible. Use the bundled
profile checkbox to bypass a local profile. Corrupt custom profiles are rejected
rather than silently used.

**Privacy:** assistance captures only the cursor image in memory. The optional
recorder also saves small desktop screenshot patches around the cursor into
`cursor-captures/`. These images may contain game or on-screen information.
Don't publish raw recordings, local preferences or session logs without
reviewing them. No network service is used by the utility itself; initial
dependency installation requires internet access. Files stay in the extracted
folder and can be removed by deleting that folder after exiting.

## Troubleshooting

| Problem | Try this |
| --- | --- |
| Live mode opens a terminal and asks for a key | If using `live.bat`, press any key **in the terminal** before returning to the game. The panel avoids this prompt. |
| No automatic clicks | Enable F8 in the focused game, then deliberately click an enemy. Try dry-run and inspect the activity log. |
| No overlay | Switch to windowed mode or use the toggle sounds. |
| F8 or F12 conflicts with a game binding | Change the keys in the control panel (choose unused keys). |
| Chain stops early | Check Activity; adjust movement allowance if applicable. Click the next enemy without rearming. |
| Flame is not recognized | Try bundled calibration or record and label a custom profile. |
| Click logged but combo doesn't advance | Windows accepted the input events, but the game may not have acted on them. Check the game focus, elevation, and cue timing. |
| Setup fails | Check that 64-bit Python 3.12, its launcher, and Tcl/Tk are installed. |

## Development

The Python edition is the reference implementation for a possible separate Rust
edition. See [DEVELOPMENT.md](DEVELOPMENT.md) for the architecture, CLI
commands, tunable settings, testing and known limitations.

Run the automated tests:

```bat
.venv\Scripts\python.exe -m unittest discover -v
```

The Python edition through v0.6 was tested in the game by its original user,
including multiple sword styles and persistent assistance across enemies.
The v0.6 indicator was reported visible in windowed mode. This maintenance
revision (v0.6.1) preserves the classifier and combo engine; 60 automated
tests passed on Linux with Python 3.12. The revised build has not yet been
retested in a live Windows game. GitHub Actions runs tests on Windows and Linux
once the workflow is enabled; a passing CI run is not an in-game test.

This is an unofficial fan-made accessibility utility, not affiliated with CD
PROJEKT RED. The Witcher and its game assets belong to their respective owners.
No game graphics or original recordings are distributed.
