from pathlib import Path
import tempfile
import unittest

from panel_preferences import PanelPreferences


class PreferencesTests(unittest.TestCase):
    def test_defaults(self):
        preferences = PanelPreferences()
        self.assertEqual(preferences.toggle_key, "F8")
        self.assertEqual(preferences.exit_key, "F12")
        self.assertTrue(preferences.overlay_enabled)

    def test_roundtrip(self):
        expected = PanelPreferences(toggle_key="F9", movement_pixels=350,
                                    overlay_corner="Bottom right", overlay_size="Large",
                                    use_default_profile=True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "panel-settings.json"
            expected.save(path)
            self.assertEqual(PanelPreferences.load(path), expected)
        self.assertEqual(expected.assist_settings().maximum_cursor_distance_pixels, 350)

    def test_invalid_key_collision(self):
        with self.assertRaises(ValueError):
            PanelPreferences(toggle_key="F8", exit_key="F8")

    def test_bad_movement(self):
        for movement in (0, -1, float("inf"), float("nan"), True, "200", None):
            with self.subTest(movement=movement), self.assertRaises(ValueError):
                PanelPreferences(movement_pixels=movement)

    def test_invalid_overlay_corner(self):
        with self.assertRaises(ValueError):
            PanelPreferences(overlay_corner="center")

    def test_missing_preferences(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "panel-settings.json"
            self.assertEqual(PanelPreferences.load(path), PanelPreferences())
