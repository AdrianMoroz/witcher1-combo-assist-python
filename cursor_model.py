"""Recognize a calibrated cursor by its exact RGB image, not its Win32 handle."""

import hashlib
import re
from zipfile import BadZipFile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from local_files import atomic_binary_writer
from models import CursorImage
from settings import (
    CAPTURE_SIZE,
    MIN_FLAME_SAMPLES,
    MIN_NON_FLAME_SAMPLES,
    RGB_CHANNELS,
)


SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


def fingerprint(image: CursorImage) -> str:
    """Return a stable hash of the same pixels used by v0.2."""
    pixels = np.asarray(image, dtype=np.uint8)
    if pixels.shape != (CAPTURE_SIZE, CAPTURE_SIZE, RGB_CHANNELS):
        raise ValueError("Invalid cursor image dimensions.")
    return hashlib.sha256(pixels.tobytes()).hexdigest()


@dataclass(frozen=True)
class CursorProfile:
    flame_fingerprints: frozenset[str]
    non_flame_fingerprints: frozenset[str]

    def __post_init__(self) -> None:
        if not all(
            isinstance(value, str) and SHA256_PATTERN.fullmatch(value)
            for value in self.flame_fingerprints | self.non_flame_fingerprints
        ):
            raise ValueError("Invalid cursor fingerprint. Recalibrate.")
        if (
            not self.flame_fingerprints
            or not self.non_flame_fingerprints
            or self.flame_fingerprints & self.non_flame_fingerprints
        ):
            raise ValueError("Invalid or conflicting cursor profile. Recalibrate.")

    def matches(self, image: CursorImage, *, valid: bool) -> bool:
        return valid and fingerprint(image) in self.flame_fingerprints

    def save(self, path: Path) -> None:
        # Keep the original NPZ keys so users can reuse profiles across versions.
        with atomic_binary_writer(path) as file:
            np.savez_compressed(
                file,
                positive=sorted(self.flame_fingerprints),
                negative=sorted(self.non_flame_fingerprints),
            )

    @classmethod
    def load(cls, path: Path) -> "CursorProfile":
        try:
            with path.open("rb") as file, np.load(file, allow_pickle=False) as data:
                arrays = [data[key] for key in ("positive", "negative")]
                if any(array.ndim != 1 or array.dtype.kind != "U" for array in arrays):
                    raise ValueError("Expected one-dimensional arrays of fingerprint strings.")
                return cls(*(frozenset(array.tolist()) for array in arrays))
        except (BadZipFile, EOFError, KeyError, TypeError) as exc:
            raise ValueError("Invalid cursor profile archive. Recalibrate.") from exc


def train_profile(
    flame_images: Sequence[CursorImage],
    non_flame_images: Sequence[CursorImage],
) -> CursorProfile:
    """Reject ambiguous labels instead of guessing at an attack opportunity."""
    if (
        len(flame_images) < MIN_FLAME_SAMPLES
        or len(non_flame_images) < MIN_NON_FLAME_SAMPLES
    ):
        raise ValueError(
            f"Label at least {MIN_FLAME_SAMPLES} flame frames and "
            f"{MIN_NON_FLAME_SAMPLES} non-flame frames."
        )

    for image in flame_images:
        pixels = np.asarray(image)
        fingerprint(pixels)  # Validate the image shape.
        if np.all(pixels == pixels[0, 0]):
            raise ValueError("A flame label is blank. The cursor was not captured.")

    flame_hashes = frozenset(fingerprint(image) for image in flame_images)
    non_flame_hashes = frozenset(fingerprint(image) for image in non_flame_images)
    if flame_hashes & non_flame_hashes:
        raise ValueError(
            "Identical cursor images were labeled as flame and non-flame. "
            "Win32 might not expose the real sword cursor."
        )

    return CursorProfile(flame_hashes, non_flame_hashes)
