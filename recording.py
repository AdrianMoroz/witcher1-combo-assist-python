"""Record local desktop patches and separate Win32 cursor samples."""

from dataclasses import dataclass
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
import time
from zipfile import BadZipFile

import numpy as np

from controls import RECORD_KEY, STOP_RECORDING_KEY
from cursor_model import fingerprint
from local_files import atomic_binary_writer
from models import CursorImage
from runtime import log, sleep_until_next_poll
from settings import (
    CAPTURE_SIZE, RGB_CHANNELS, RECORDINGS_DIRECTORY, RECORDING_SETTINGS, RecordingSettings,
)


@dataclass(frozen=True)
class RecordedFrame:
    desktop_image: CursorImage
    cursor_image: CursorImage
    cursor_valid: bool
    elapsed_seconds: float
    cursor_handle: int
    cursor_flags: int
    recording_name: str


def save_recording(frames: list[RecordedFrame], path: Path) -> None:
    """Preserve v0.2 keys so existing recordings can still be opened."""
    with atomic_binary_writer(path) as file:
        np.savez_compressed(
            file,
            frames=np.asarray([frame.desktop_image for frame in frames]),
            cursor_frames=np.asarray([frame.cursor_image for frame in frames]),
            valid=[frame.cursor_valid for frame in frames],
            times=[frame.elapsed_seconds for frame in frames],
            handles=np.asarray([frame.cursor_handle for frame in frames], dtype=np.uint64),
            flags=[frame.cursor_flags for frame in frames],
        )


def load_recording(path: Path) -> list[RecordedFrame]:
    """Validate a recording before passing it to the graphical preview."""
    try:
        with path.open("rb") as file, np.load(file, allow_pickle=False) as data:
            desktop = data["frames"]
            cursor = data["cursor_frames"]
            expected_shape = (CAPTURE_SIZE, CAPTURE_SIZE, RGB_CHANNELS)
            if any(
                array.ndim != 4 or array.shape[1:] != expected_shape
                or array.dtype != np.uint8
                for array in (desktop, cursor)
            ):
                raise ValueError("Invalid recording image dimensions or format.")
            metadata = [data[key] for key in ("valid", "times", "handles", "flags")]
            if any(array.ndim != 1 for array in metadata):
                raise ValueError("Invalid recording metadata dimensions.")
            return [
                RecordedFrame(image, cursor_image, bool(valid), float(timestamp),
                              int(handle), int(flags), path.name)
                for image, cursor_image, valid, timestamp, handle, flags in zip(
                    desktop, cursor, *metadata, strict=True
                )
            ]
    except (BadZipFile, EOFError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid recording archive.") from exc



def record_one_clip(windows_api, screen_capture, cursor_capture,
                    settings: RecordingSettings,
                    should_stop: Callable[[], bool] = lambda: False) -> list[RecordedFrame]:
    frames = []
    recording_started_at = time.monotonic()

    while time.monotonic() - recording_started_at < settings.duration_seconds:
        if should_stop() or windows_api.is_key_down(STOP_RECORDING_KEY):
            break

        poll_started_at = time.monotonic()
        target = windows_api.get_game_target()
        if target is None:
            break

        # MSS returns BGRA; convert to RGB for the local preview.
        desktop_image = np.asarray(
            screen_capture.grab(target.capture_rectangle)
        )[:, :, :3][:, :, ::-1].copy()
        cursor = cursor_capture.capture()

        frames.append(
            RecordedFrame(
                desktop_image, cursor.image, cursor.valid,
                poll_started_at - recording_started_at,
                cursor.handle, cursor.flags, "",
            )
        )
        sleep_until_next_poll(poll_started_at, settings.polling_interval_seconds)

    return frames


def run_recorder(windows_api, screen_capture, cursor_capture,
                 settings: RecordingSettings = RECORDING_SETTINGS,
                 should_stop: Callable[[], bool] = lambda: False,
                 logger: Callable[[str], None] | None = None) -> None:
    RECORDINGS_DIRECTORY.mkdir(exist_ok=True)
    report = logger or log
    report(
        f"Focus witcher.exe. F6 records {settings.duration_seconds:g} seconds "
        f"at up to {settings.polling_rate_hz} FPS; manually fight. F7 quits."
    )
    previous_record_pressed = False

    while not should_stop() and not windows_api.is_key_down(STOP_RECORDING_KEY):
        record_pressed = windows_api.is_key_down(RECORD_KEY)
        if record_pressed and not previous_record_pressed and windows_api.get_game_target():
            report("Recording cursor samples...")
            frames = record_one_clip(windows_api, screen_capture, cursor_capture, settings, should_stop)
            if frames:
                path = RECORDINGS_DIRECTORY / (
                    datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".npz"
                )
                save_recording(frames, path)
                valid_frames = [frame for frame in frames if frame.cursor_valid]
                distinct_images = {fingerprint(frame.cursor_image) for frame in valid_frames}
                distinct_handles = {frame.cursor_handle for frame in frames}
                report(
                    f"Saved {len(frames)} local patches; "
                    f"{len(valid_frames)} successful Win32 draws; "
                    f"{len(distinct_handles)} handles; "
                    f"{len(distinct_images)} distinct cursor images to {path.name}."
                )

        previous_record_pressed = record_pressed
        time.sleep(settings.idle_poll_interval_seconds)

    report("Recorder stopped.")
