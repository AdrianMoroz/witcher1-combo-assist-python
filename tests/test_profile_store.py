import json
from pathlib import Path
import tempfile
import unittest

from cursor_model import CursorProfile
from profile_store import load_default_profile, load_effective_profile
from settings import DEFAULT_PROFILE_PATH


class ProfileStoreTests(unittest.TestCase):
    def setUp(self):
        self.default = load_default_profile(DEFAULT_PROFILE_PATH)
        self.custom = CursorProfile(frozenset({"a" * 64}), frozenset({"b" * 64}))

    def test_bundled_profile_contains_valid_hashes(self):
        self.assertEqual(len(self.default.flame_fingerprints), 1)
        self.assertTrue(self.default.non_flame_fingerprints)

    def test_missing_custom_profile_uses_default(self):
        with tempfile.TemporaryDirectory() as directory:
            result = load_effective_profile(custom_path=Path(directory) / "missing.npz")
            self.assertEqual(result.profile, self.default)
            self.assertEqual(result.source, "bundled default profile")

    def test_custom_profile_takes_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "custom.npz"
            self.custom.save(path)
            result = load_effective_profile(custom_path=path)
            self.assertEqual(result.profile, self.custom)

    def test_force_default_ignores_custom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "custom.npz"
            self.custom.save(path)
            result = load_effective_profile(custom_path=path, use_default=True)
            self.assertEqual(result.profile, self.default)

    def test_corrupt_custom_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "custom.npz"
            path.write_text("invalid")
            with self.assertRaises((ValueError, OSError)):
                load_effective_profile(custom_path=path)

    def test_incompatible_capture_format_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            data = json.loads(DEFAULT_PROFILE_PATH.read_text())
            data["capture_format"]["size"] *= 2
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_default_profile(path)

    def test_bad_hash_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            data = json.loads(DEFAULT_PROFILE_PATH.read_text())
            data["positive"] = ["not a valid hash"]
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_default_profile(path)
