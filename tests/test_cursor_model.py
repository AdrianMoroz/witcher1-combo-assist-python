import tempfile
import unittest
from pathlib import Path

import numpy as np

from cursor_model import CursorProfile, fingerprint, train_profile
from settings import CAPTURE_SIZE, CURSOR_BACKGROUND_GRAY, RGB_CHANNELS


class CursorProfileTests(unittest.TestCase):
    def setUp(self):
        self.normal = np.full(
            (CAPTURE_SIZE, CAPTURE_SIZE, RGB_CHANNELS),
            CURSOR_BACKGROUND_GRAY, dtype=np.uint8,
        )
        self.normal[4:30, 4:7] = [240, 240, 240]
        self.flame = self.normal.copy()
        self.flame[4:30, 7:9] = [250, 130, 12]

    def test_exact_recognition(self):
        profile = train_profile([self.flame] * 3, [self.normal] * 5)
        self.assertTrue(profile.matches(self.flame.copy(), valid=True))
        self.assertFalse(profile.matches(self.normal, valid=True))
        self.assertFalse(profile.matches(self.flame, valid=False))

    def test_same_cursor_rejected(self):
        with self.assertRaises(ValueError):
            train_profile([self.flame] * 3, [self.flame] * 5)

    def test_blank_rejected(self):
        blank = np.full_like(self.flame, CURSOR_BACKGROUND_GRAY)
        with self.assertRaises(ValueError):
            train_profile([blank] * 3, [self.normal] * 5)

    def test_insufficient_samples_rejected(self):
        with self.assertRaises(ValueError):
            train_profile([self.flame], [self.normal])

    def test_unseen_image_rejected(self):
        profile = train_profile([self.flame] * 3, [self.normal] * 5)
        changed = self.flame.copy()
        changed[8, 9] = [120, 80, 40]
        self.assertFalse(profile.matches(changed, valid=True))

    def test_bad_shape(self):
        with self.assertRaises(ValueError):
            fingerprint(np.zeros((1, 1, 3)))

    def test_profile_roundtrip_and_v02_keys(self):
        profile = train_profile([self.flame] * 3, [self.normal] * 5)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cursor-profile.npz"
            profile.save(path)
            self.assertEqual(CursorProfile.load(path), profile)
            with np.load(path, allow_pickle=False) as data:
                self.assertEqual(set(data.files), {"positive", "negative"})
            np.savez_compressed(path, positive=[fingerprint(self.flame)],
                                negative=[fingerprint(self.normal)])
            self.assertEqual(CursorProfile.load(path), profile)

    def test_invalid_fingerprint_rejected(self):
        with self.assertRaises(ValueError):
            CursorProfile(frozenset({"invalid"}), frozenset({"a" * 64}))

    def test_nested_or_non_string_profile_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cursor-profile.npz"
            for bad_array in ([1, 2], [["a" * 64]], "a" * 64):
                with self.subTest(array=bad_array):
                    np.savez_compressed(path, positive=bad_array, negative=["b" * 64])
                    with self.assertRaises(ValueError):
                        CursorProfile.load(path)

    def test_truncated_zip_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cursor-profile.npz"
            path.write_bytes(b"PK\x03\x04broken")
            with self.assertRaises(ValueError):
                CursorProfile.load(path)
