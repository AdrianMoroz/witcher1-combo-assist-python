"""Platform-independent persistent assist toggle and per-attack state machine."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
import math

from cue_gate import CueGate
from models import GameTarget, ScreenPosition
from settings import ASSIST_SETTINGS, AssistSettings


class ChainState(Enum):
    IDLE = auto()
    WAITING_FOR_CLICK = auto()
    WAITING_FOR_RELEASE = auto()
    MONITORING = auto()


@dataclass(frozen=True)
class ControlSnapshot:
    target: GameTarget | None
    toggle_pressed: bool
    left_mouse_pressed: bool
    cancel_pressed: bool


class ChainController:
    """Enable assistance once; each fresh manual click starts a new chain.

    A cancelled chain returns to waiting, rather than disabling assistance.
    No click is requested until a manual click and a newly appeared flame.
    """

    def __init__(
        self,
        settings: AssistSettings = ASSIST_SETTINGS,
        log: Callable[[str], None] = print,
        on_toggle: Callable[[bool], None] | None = None,
    ):
        self.settings = settings
        self.log = log
        self.on_toggle = on_toggle
        self.enabled = False
        self.state = ChainState.IDLE
        self.gate = CueGate(settings)
        self.previous_toggle_pressed = False
        self.previous_mouse_pressed = False
        self.window_handle: int | None = None
        self.anchor: ScreenPosition | None = None
        self.started_at = 0.0
        self.last_activity_at = 0.0
        self.click_count = 0
        self.target_available = True

    def toggle(self) -> None:
        self.enabled = not self.enabled
        if self.enabled:
            self.state = ChainState.WAITING_FOR_CLICK
            self.target_available = True
            self.log("Assist ON — click enemies normally. Waiting for a manual attack.")
        else:
            self.state = ChainState.IDLE
            self.log("Assist OFF — no automatic clicks.")
        self.window_handle = None
        self.anchor = None
        if self.on_toggle is not None:
            self.on_toggle(self.enabled)

    def end_chain(self, reason: str) -> None:
        if self.state in (ChainState.WAITING_FOR_RELEASE, ChainState.MONITORING):
            self.log(f"Chain ended: {reason}. Assist remains ON — click next enemy.")
        self.state = ChainState.WAITING_FOR_CLICK if self.enabled else ChainState.IDLE
        self.window_handle = None
        self.anchor = None

    def begin_chain(self, target: GameTarget, timestamp: float) -> None:
        self.window_handle = target.window_handle
        self.anchor = target.position
        self.started_at = timestamp
        self.state = ChainState.WAITING_FOR_RELEASE

    def cursor_moved_too_far(self, target: GameTarget) -> bool:
        return (
            self.anchor is not None
            and math.dist(self.anchor, target.position)
            > self.settings.maximum_cursor_distance_pixels
        )

    def tick(self, controls: ControlSnapshot, timestamp: float) -> bool:
        """Advance the chain and return whether the cursor should be sampled."""
        toggle_edge = controls.toggle_pressed and not self.previous_toggle_pressed
        mouse_edge = controls.left_mouse_pressed and not self.previous_mouse_pressed
        self.previous_toggle_pressed = controls.toggle_pressed
        self.previous_mouse_pressed = controls.left_mouse_pressed
        target = controls.target

        if toggle_edge:
            # Turning off is always available, even after switching windows.
            # Enabling requires a valid game target. Never start a chain from
            # the same input snapshot as the toggle itself.
            if self.enabled or target is not None:
                self.toggle()
            else:
                self.log("Cannot enable: focus the game and move the cursor inside it.")
            return False

        if not self.enabled:
            return False

        if target is None:
            if self.target_available and self.state is ChainState.WAITING_FOR_CLICK:
                self.log("Assist ON — paused outside the game. Return and click an enemy.")
            self.target_available = False
            self.end_chain("game lost focus or cursor outside game client")
            return False

        if not self.target_available:
            self.target_available = True
            self.log("Game target restored. Assist ON — waiting for a fresh manual click.")
            # A mouse press that brought the game back into focus must not
            # initiate automation. Wait for a subsequent deliberate press.
            return False

        if self.window_handle is not None and target.window_handle != self.window_handle:
            self.end_chain("game window changed")
            return False

        if controls.cancel_pressed:
            self.end_chain("manual control / cancel key")
            return False

        if self.state is ChainState.WAITING_FOR_CLICK:
            if mouse_edge:
                self.begin_chain(target, timestamp)
            return False

        elapsed = timestamp - self.started_at

        if self.state is ChainState.WAITING_FOR_RELEASE:
            if (
                self.cursor_moved_too_far(target)
                or elapsed > self.settings.initial_release_timeout_seconds
            ):
                self.end_chain("initial mouse press moved or held too long")
            elif not controls.left_mouse_pressed:
                self.state = ChainState.MONITORING
                self.gate = CueGate(self.settings)
                self.started_at = timestamp
                self.last_activity_at = timestamp
                self.click_count = 0
                self.log("Monitoring new attack.")
            return False

        # A manual click takes priority over an old chain. Treat its rising edge
        # as the start of a new chain, so changing enemies requires no hotkey.
        if controls.left_mouse_pressed:
            self.end_chain("manual click")
            if mouse_edge:
                self.begin_chain(target, timestamp)
        elif self.cursor_moved_too_far(target):
            self.end_chain("cursor moved away")
        elif (
            timestamp - self.last_activity_at > self.settings.inactivity_timeout_seconds
            or elapsed > self.settings.maximum_chain_duration_seconds
            or self.click_count >= self.settings.maximum_automatic_clicks
        ):
            self.end_chain("chain limit or no recent cue")
        else:
            return True

        return False

    def observe_cue(self, matches_flame: bool, timestamp: float) -> bool:
        if not self.enabled or self.state is not ChainState.MONITORING:
            return False
        return self.gate.update(matches_flame, timestamp)

    def register_click(self, timestamp: float, *, live: bool) -> None:
        self.click_count += 1
        self.last_activity_at = timestamp
        action = "Clicked" if live else "Would click"
        self.log(f"{action} #{self.click_count} (exact cursor-image match)")
