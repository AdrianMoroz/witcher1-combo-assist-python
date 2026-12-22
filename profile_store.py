"""Load a custom profile if present, or a transparent hash-only default."""

from dataclasses import dataclass
import json
from pathlib import Path

from cursor_model import CursorProfile, SHA256_PATTERN
from settings import (
    CAPTURE_SIZE,
    CURSOR_ANIMATION_FRAME,
    CURSOR_BACKGROUND_ALPHA,
    CURSOR_BACKGROUND_GRAY,
    CURSOR_DRAW_OFFSET,
    DEFAULT_PROFILE_PATH,
    PROFILE_PATH,
    RGB_CHANNELS,
)

SCHEMA_VERSION = 1
EXPECTED_CAPTURE_FORMAT = {
    "size": CAPTURE_SIZE,
    "color_channels": RGB_CHANNELS,
    "draw_offset": CURSOR_DRAW_OFFSET,
    "background_gray": CURSOR_BACKGROUND_GRAY,
    "background_alpha": CURSOR_BACKGROUND_ALPHA,
    "animation_frame": CURSOR_ANIMATION_FRAME,
    "fingerprint_algorithm": "sha256",
}


@dataclass(frozen=True)
class LoadedProfile:
    profile: CursorProfile
    source: str


def load_default_profile(path: Path) -> CursorProfile:
    with path.open(encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("Invalid default profile format.")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported default profile schema.")
    if data.get("capture_format") != EXPECTED_CAPTURE_FORMAT:
        raise ValueError("Default profile capture format is incompatible.")

    def validated_hashes(key: str) -> frozenset[str]:
        values = data.get(key)
        if not isinstance(values, list) or not all(
            isinstance(value, str) and SHA256_PATTERN.fullmatch(value)
            for value in values
        ):
            raise ValueError(f"Invalid default profile fingerprints: {key}.")
        return frozenset(values)

    return CursorProfile(validated_hashes("positive"), validated_hashes("negative"))


def load_effective_profile(
    *,
    use_default: bool = False,
    custom_path: Path = PROFILE_PATH,
    default_path: Path = DEFAULT_PROFILE_PATH,
) -> LoadedProfile:
    """Only fall back when a local profile is absent, never when one is corrupt."""
    if not use_default:
        try:
            return LoadedProfile(CursorProfile.load(custom_path), "custom local profile")
        except FileNotFoundError:
            pass

    return LoadedProfile(load_default_profile(default_path), "bundled default profile")
