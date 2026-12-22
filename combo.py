"""Witcher 1 Combo Assist – local cursor-based combat accessibility utility."""

import argparse
from dataclasses import replace
import math
import sys

from controls import FUNCTION_KEY_NAMES
from settings import ASSIST_SETTINGS


def positive_distance(value: str) -> float:
    try:
        distance = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Distance must be a positive number.") from exc
    if not math.isfinite(distance) or distance <= 0:
        raise argparse.ArgumentTypeError("Distance must be a positive finite number.")
    return distance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["record", "label", "assist", "panel"])
    parser.add_argument(
        "--click", action="store_true", help="Explicitly allow live clicks in assist mode."
    )
    parser.add_argument(
        "--max-movement",
        type=positive_distance,
        default=ASSIST_SETTINGS.maximum_cursor_distance_pixels,
        metavar="PIXELS",
        help="Maximum mouse displacement from the initial attack position.",
    )
    parser.add_argument(
        "--toggle-key", type=str.upper, choices=FUNCTION_KEY_NAMES,
        default=ASSIST_SETTINGS.toggle_key, help="Key to toggle assistance ON/OFF.",
    )
    parser.add_argument(
        "--exit-key", type=str.upper, choices=FUNCTION_KEY_NAMES,
        default=ASSIST_SETTINGS.exit_key, help="Key to exit assistance.",
    )
    parser.add_argument(
        "--no-sound", action="store_true", help="Disable the toggle sound.",
    )
    parser.add_argument(
        "--default-profile", action="store_true",
        help="Use the packaged fingerprint profile instead of a local calibration.",
    )
    args = parser.parse_args()
    if args.toggle_key == args.exit_key:
        parser.error("Choose different toggle and exit keys.")
    if args.click and args.mode != "assist":
        parser.error("--click requires assist mode")

    if args.mode == "label":
        from calibration import run_calibration

        run_calibration()
        return

    if sys.platform != "win32":
        raise SystemExit("Capture and input require Windows.")

    # Keep Windows imports out of the platform-independent modules and tests.
    import windows

    if args.mode == "panel":
        from control_panel import run_control_panel

        run_control_panel(windows)
        return

    with windows.SessionLock(), windows.CursorCapture() as cursor_capture:
        if args.mode == "record":
            import mss
            from recording import run_recorder

            with mss.mss() as screen_capture:
                run_recorder(windows, screen_capture, cursor_capture)
        else:
            from assistant import run_assistance

            settings = replace(
                ASSIST_SETTINGS,
                maximum_cursor_distance_pixels=args.max_movement,
                toggle_key=args.toggle_key,
                exit_key=args.exit_key,
                audible_feedback=not args.no_sound,
            )
            run_assistance(
                windows, cursor_capture, live=args.click, settings=settings,
                use_default_profile=args.default_profile,
            )


if __name__ == "__main__":
    main()
