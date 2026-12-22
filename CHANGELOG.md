# Changelog

## 0.6.1 — maintenance and public-release preparation

- Preserve the tested persistent attack state machine, cursor fingerprints,
  click timing and default calibration.
- Save calibration, recordings and preferences through atomic file replacement.
- Reject corrupt or malformed fingerprint and recording archives.
- Show a graphical warning when recordings cannot be opened, including when
  launched without a console.
- Add seven regression tests, for 60 total.
- Add Windows/Linux GitHub Actions testing and a Windows import smoke test.
- Clarify setup, user controls, optional calibration, fullscreen overlay
  limitations, and privacy; separate player and developer documentation.
- Expand exclusions for local settings, captures, logs and build products.

## 0.6 — graphical control panel

Added graphical dry/live mode controls, persisted preferences, optional
click-through overlay, named session lock, and calibration controls.

## 0.5 — bundled calibration

Added the portable hash-only default profile, making visual labeling optional.

## 0.4 — persistent assistance

Added persistent F8 enable/disable, independent attack chains, remappable
shortcuts, optional toggle sounds and improved calibration navigation.

## 0.3 — refactoring

Split capture, classification, timing and controls into focused modules,
with tests of the core state machine and profile formats.

## 0.2 — separate Win32 cursor recognition

Replaced desktop screenshot matching with exact cursor-pixel fingerprint
matching, using a private GDI bitmap.
