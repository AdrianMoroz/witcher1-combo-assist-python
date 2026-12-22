"""User-tunable settings and compatibility-sensitive capture constants."""

from dataclasses import dataclass
from pathlib import Path

PROJECT_DIRECTORY = Path(__file__).resolve().parent
RECORDINGS_DIRECTORY = PROJECT_DIRECTORY / "cursor-captures"
PROFILE_PATH = PROJECT_DIRECTORY / "cursor-profile.npz"
DEFAULT_PROFILE_PATH = PROJECT_DIRECTORY / "default-profile.json"
SESSION_LOG_PATH = PROJECT_DIRECTORY / "session.log"

# These values determine the byte representation of a captured cursor.
# Changing them invalidates existing calibration fingerprints.
CAPTURE_SIZE = 80
RGB_CHANNELS = 3
CURSOR_DRAW_OFFSET = 4
CURSOR_BACKGROUND_GRAY = 96
CURSOR_BACKGROUND_ALPHA = 255
CURSOR_ANIMATION_FRAME = 0

MIN_FLAME_SAMPLES = 3
MIN_NON_FLAME_SAMPLES = 5


@dataclass(frozen=True)
class AssistSettings:
    """Timing is expressed in seconds, distances in screen pixels."""

    polling_rate_hz: int = 60
    toggle_key: str = "F8"
    exit_key: str = "F12"
    audible_feedback: bool = True
    initial_release_timeout_seconds: float = 3.0
    inactivity_timeout_seconds: float = 5.0
    maximum_chain_duration_seconds: float = 45.0
    maximum_automatic_clicks: int = 8
    maximum_cursor_distance_pixels: float = 200.0
    clear_frames_required: int = 2
    matching_frames_required: int = 2
    minimum_click_interval_seconds: float = 0.24

    @property
    def polling_interval_seconds(self) -> float:
        return 1 / self.polling_rate_hz


@dataclass(frozen=True)
class RecordingSettings:
    duration_seconds: float = 6.0
    polling_rate_hz: int = 60
    idle_poll_interval_seconds: float = 0.015

    @property
    def polling_interval_seconds(self) -> float:
        return 1 / self.polling_rate_hz


ASSIST_SETTINGS = AssistSettings()
RECORDING_SETTINGS = RecordingSettings()
