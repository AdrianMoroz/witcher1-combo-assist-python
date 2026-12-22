import unittest

from overlay_layout import calculate_placement, EDGE_MARGIN, OVERLAY_CORNERS


class OverlayPlacementTests(unittest.TestCase):
    def test_every_corner_is_within_client(self):
        client = (100, 200, 1280, 720)
        for corner in OVERLAY_CORNERS:
            for size in ("Normal", "Large"):
                with self.subTest(corner=corner, size=size):
                    p = calculate_placement(client, corner, size)
                    self.assertGreaterEqual(p.x, 100 + EDGE_MARGIN)
                    self.assertGreaterEqual(p.y, 200 + EDGE_MARGIN)
                    self.assertLessEqual(p.x + p.width, 1380 - EDGE_MARGIN)
                    self.assertLessEqual(p.y + p.height, 920 - EDGE_MARGIN)

    def test_secondary_monitor_negative_coordinates(self):
        client = (-1920, -100, 1920, 1080)
        p = calculate_placement(client, "Top left", "Normal")
        self.assertEqual(p.x, -1920 + EDGE_MARGIN)
        self.assertEqual(p.y, -100 + EDGE_MARGIN)

    def test_small_window_hides_indicator(self):
        self.assertIsNone(calculate_placement((0, 0, 100, 100), "Top left", "Normal"))

    def test_large_is_larger(self):
        client = (0, 0, 1920, 1080)
        normal = calculate_placement(client, "Top right", "Normal")
        large = calculate_placement(client, "Top right", "Large")
        self.assertGreater(large.font_height, normal.font_height)
