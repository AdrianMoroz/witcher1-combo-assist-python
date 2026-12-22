"""Validated, local-only control-panel preferences."""

from dataclasses import asdict, dataclass, fields, replace
import json
import math
from pathlib import Path

from controls import FUNCTION_KEY_NAMES
from local_files import atomic_binary_writer
from overlay_layout import OVERLAY_CORNERS, OVERLAY_SIZES
from settings import ASSIST_SETTINGS, PROJECT_DIRECTORY, AssistSettings

PREFERENCES_PATH = PROJECT_DIRECTORY / "panel-settings.json"


@dataclass(frozen=True)
class PanelPreferences:
    toggle_key: str = ASSIST_SETTINGS.toggle_key
    exit_key: str = ASSIST_SETTINGS.exit_key
    movement_pixels: float = ASSIST_SETTINGS.maximum_cursor_distance_pixels
    audible_feedback: bool = True
    use_default_profile: bool = False
    overlay_enabled: bool = True
    overlay_corner: str = "Top left"
    overlay_size: str = "Normal"

    def __post_init__(self):
        if self.toggle_key not in FUNCTION_KEY_NAMES or self.exit_key not in FUNCTION_KEY_NAMES:
            raise ValueError("Choose valid function keys.")
        if self.toggle_key == self.exit_key:
            raise ValueError("Toggle and exit keys must be different.")
        if (
            type(self.movement_pixels) not in (int, float)
            or not math.isfinite(self.movement_pixels)
            or self.movement_pixels <= 0
        ):
            raise ValueError("Movement allowance must be a positive number.")
        if self.overlay_corner not in OVERLAY_CORNERS or self.overlay_size not in OVERLAY_SIZES:
            raise ValueError("Choose a valid overlay corner and size.")
        for flag in (self.audible_feedback, self.use_default_profile, self.overlay_enabled):
            if type(flag) is not bool:
                raise ValueError("Invalid checkbox preference.")

    def assist_settings(self) -> AssistSettings:
        return replace(
            ASSIST_SETTINGS,
            toggle_key=self.toggle_key,
            exit_key=self.exit_key,
            maximum_cursor_distance_pixels=self.movement_pixels,
            audible_feedback=self.audible_feedback,
        )

    def save(self, path: Path = PREFERENCES_PATH) -> None:
        with atomic_binary_writer(path) as file:
            file.write((json.dumps(asdict(self), indent=2) + "\n").encode("utf-8"))

    @classmethod
    def load(cls, path: Path = PREFERENCES_PATH) -> "PanelPreferences":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Preferences must be an object.")
            known_fields = {field.name for field in fields(cls)}
            return cls(**{key: value for key, value in data.items() if key in known_fields})
        except FileNotFoundError:
            return cls()
