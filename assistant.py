"""Connect the pure chain controller to Windows cursor capture and input."""

import time
from collections.abc import Callable
from dataclasses import dataclass

from chain import ChainController, ChainState, ControlSnapshot
from controls import CANCEL_KEYS, Key
from profile_store import load_effective_profile
from runtime import log, sleep_until_next_poll
from settings import ASSIST_SETTINGS, AssistSettings


def notify_toggle(enabled: bool) -> None:
    """Optional non-blocking system sound; audio failure cannot stop assistance."""
    try:
        import winsound

        alias = "SystemAsterisk" if enabled else "SystemExclamation"
        winsound.PlaySound(
            alias, winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NODEFAULT
        )
    except (ImportError, RuntimeError, OSError):
        pass


@dataclass(frozen=True)
class AssistStatus:
    """Immutable snapshot sent from the polling loop to a graphical interface."""

    live: bool
    enabled: bool
    phase: str
    click_count: int

    @property
    def display_text(self) -> str:
        prefix = "ASSIST" if self.live else "DRY RUN"
        return f"{prefix} {'ON' if self.enabled else 'OFF'} | {self.phase}"


def status_from_controller(controller: ChainController, *, live: bool) -> AssistStatus:
    if not controller.enabled:
        phase = "Disabled"
    elif not controller.target_available:
        phase = "Paused"
    elif controller.state is ChainState.MONITORING:
        phase = "Monitoring"
    elif controller.state is ChainState.WAITING_FOR_RELEASE:
        phase = "Attack pressed"
    else:
        phase = "Ready"
    return AssistStatus(live, controller.enabled, phase,
                        controller.click_count if phase == "Monitoring" else 0)


def run_assistance(
    windows_api, cursor_capture, *, live: bool,
    settings: AssistSettings = ASSIST_SETTINGS,
    use_default_profile: bool = False,
    should_stop: Callable[[], bool] = lambda: False,
    logger: Callable[[str], None] | None = None,
    on_status: Callable[[AssistStatus], None] | None = None,
) -> None:
    report = logger or log
    try:
        loaded = load_effective_profile(use_default=use_default_profile)
        profile = loaded.profile
    except FileNotFoundError:
        raise SystemExit("No profile found. Restore default-profile.json or record and label.") from None
    except (ValueError, KeyError, OSError) as exc:
        raise SystemExit(f"Cannot load profile: {exc}. Use --default-profile to bypass a custom profile.") from exc

    mode = "LIVE INPUT" if live else "DRY RUN (no clicks)"
    report(f"{mode} — Assist OFF. Focus the game and press {settings.toggle_key} to enable.")
    report(f"{settings.toggle_key}: toggle ON/OFF | {settings.exit_key}: quit | "
        "When ON, click enemies normally; no rearming required.")
    report(f"Cursor movement allowance per attack: {settings.maximum_cursor_distance_pixels:g} px")
    report(f"Calibration: {loaded.source}. Test in dry-run mode before live input.")
    report(f"Toggle sounds: {'ON' if settings.audible_feedback else 'OFF'}")

    toggle_key = Key[settings.toggle_key]
    exit_key = Key[settings.exit_key]
    controller = ChainController(
        settings, report, notify_toggle if settings.audible_feedback else None
    )

    previous_status = None

    def publish_status() -> None:
        nonlocal previous_status
        if on_status is None:
            return
        status = status_from_controller(controller, live=live)
        if status != previous_status:
            on_status(status)
            previous_status = status

    publish_status()
    while not should_stop() and not windows_api.is_key_down(exit_key):
        poll_started_at = time.monotonic()
        # The live detector uses the independent Win32 cursor image; the full
        # 80x80 desktop patch is needed only in the recorder.
        target = windows_api.get_game_target(require_capture_patch=False)
        controls = ControlSnapshot(
            target=target,
            toggle_pressed=windows_api.is_key_down(toggle_key),
            left_mouse_pressed=windows_api.is_key_down(Key.LEFT_MOUSE),
            cancel_pressed=any(windows_api.is_key_down(key) for key in CANCEL_KEYS),
        )

        if controller.tick(controls, poll_started_at):
            sample = cursor_capture.capture()
            if not sample.valid:
                controller.end_chain("Win32 cursor capture failed")
            elif controller.observe_cue(
                profile.matches(sample.image, valid=sample.valid), poll_started_at
            ):
                # Dry run never calls the input API. Live mode rechecks focus
                # and the mouse position immediately before injecting a click.
                if should_stop():
                    break
                if live and not windows_api.click_game_target(target):
                    controller.end_chain("input rejected or target changed")
                else:
                    controller.register_click(poll_started_at, live=live)

        publish_status()
        sleep_until_next_poll(poll_started_at, settings.polling_interval_seconds)

    if on_status is not None:
        on_status(AssistStatus(live, False, "Stopped", 0))
    report("Exited. Assist OFF.")
