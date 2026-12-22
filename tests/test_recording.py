import tempfile
import unittest
from pathlib import Path

import numpy as np

from recording import RecordedFrame, load_recording, save_recording
from settings import CAPTURE_SIZE, RGB_CHANNELS


class RecordingTests(unittest.TestCase):
    def test_roundtrip(self):
        image = np.zeros((CAPTURE_SIZE, CAPTURE_SIZE, RGB_CHANNELS), dtype=np.uint8)
        frame = RecordedFrame(image, image, True, 0.25, 123, 1, "")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recording.npz"
            save_recording([frame], path)
            restored = load_recording(path)[0]
            np.testing.assert_array_equal(restored.cursor_image, image)
            np.testing.assert_array_equal(restored.desktop_image, image)
            self.assertTrue(restored.cursor_valid)
            self.assertEqual(restored.elapsed_seconds, 0.25)
            self.assertEqual(restored.cursor_handle, 123)
            self.assertEqual(restored.recording_name, path.name)

    def test_malformed_images_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "malformed.npz"
            np.savez_compressed(
                path, frames=np.zeros((1, 2, 2, 3), dtype=np.uint8),
                cursor_frames=np.zeros((1, CAPTURE_SIZE, CAPTURE_SIZE, RGB_CHANNELS), dtype=np.uint8),
                valid=[True], times=[0], handles=[1], flags=[1],
            )
            with self.assertRaises(ValueError):
                load_recording(path)

    def test_truncated_zip_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "malformed.npz"
            path.write_bytes(b"PK\x03\x04broken")
            with self.assertRaises(ValueError):
                load_recording(path)
