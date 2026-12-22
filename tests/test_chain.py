import unittest

from chain import ChainController, ChainState, ControlSnapshot
from models import GameTarget
from settings import ASSIST_SETTINGS


class ChainTests(unittest.TestCase):
    def setUp(self):
        self.messages = []
        self.feedback = []
        self.controller = ChainController(log=self.messages.append, on_toggle=self.feedback.append)
        self.target = GameTarget(123, (500, 500), {})

    def tick(self, timestamp, *, target=None, toggle=False, left=False,
             cancel=False, use_default_target=True):
        if use_default_target and target is None:
            target = self.target
        return self.controller.tick(ControlSnapshot(target, toggle, left, cancel), timestamp)

    def enable(self, timestamp=0.0):
        self.tick(timestamp, toggle=True)
        self.tick(timestamp + 0.1)
        self.assertTrue(self.controller.enabled)

    def start_chain(self):
        self.enable()
        self.tick(0.2, left=True)
        self.tick(0.3)
        self.assertEqual(self.controller.state, ChainState.MONITORING)

    def assert_waiting_enabled(self):
        self.assertTrue(self.controller.enabled)
        self.assertEqual(self.controller.state, ChainState.WAITING_FOR_CLICK)

    def test_idle_ignores_cue_and_click(self):
        self.tick(0, left=True)
        self.tick(0.1)
        self.assertFalse(self.controller.observe_cue(True, 0.2))
        self.assertEqual(self.controller.state, ChainState.IDLE)

    def test_valid_sequence_and_one_click(self):
        self.start_chain()
        self.assertTrue(self.tick(0.4))
        for timestamp, match, expected in [
            (0.4, False, False), (0.5, False, False),
            (0.6, True, False), (0.7, True, True), (0.8, True, False),
        ]:
            self.assertEqual(self.controller.observe_cue(match, timestamp), expected)
        self.controller.register_click(0.7, live=False)
        self.assertEqual(self.controller.click_count, 1)
        self.assertIn("Would click #1", self.messages[-1])

    def test_movement_tolerance(self):
        self.start_chain()
        self.assertEqual(ASSIST_SETTINGS.maximum_cursor_distance_pixels, 200)
        inside = GameTarget(123, (680, 500), {})
        self.assertTrue(self.tick(0.4, target=inside))
        outside = GameTarget(123, (701, 500), {})
        self.assertFalse(self.tick(0.5, target=outside))
        self.assert_waiting_enabled()

    def test_focus_loss_ends_chain_without_disabled_toggle(self):
        self.start_chain()
        self.assertFalse(self.tick(0.4, target=None, use_default_target=False))
        self.assert_waiting_enabled()
        self.assertFalse(self.tick(0.5))
        self.assertFalse(self.controller.observe_cue(True, 0.6))
        self.tick(0.7, left=True)
        self.tick(0.8)
        self.assertEqual(self.controller.state, ChainState.MONITORING)

    def test_focus_regain_with_button_already_held_waits(self):
        self.start_chain()
        self.tick(0.4, target=None, left=True, use_default_target=False)
        self.tick(0.5, left=True)
        self.tick(0.6)
        self.assert_waiting_enabled()

    def test_manual_click_starts_next_chain(self):
        self.start_chain()
        self.controller.register_click(0.4, live=True)
        self.tick(0.5, left=True)
        self.assertEqual(self.controller.state, ChainState.WAITING_FOR_RELEASE)
        self.tick(0.6)
        self.assertEqual(self.controller.state, ChainState.MONITORING)
        self.assertEqual(self.controller.click_count, 0)

    def test_cancel_key_ends_chain(self):
        self.start_chain()
        self.assertFalse(self.tick(0.4, cancel=True))
        self.assert_waiting_enabled()

    def test_inactivity_ends_chain_but_next_enemy_restarts(self):
        self.start_chain()
        self.assertFalse(self.tick(5.4))
        self.assert_waiting_enabled()
        self.tick(6.0, left=True)
        self.tick(6.1)
        self.assertEqual(self.controller.state, ChainState.MONITORING)

    def test_toggle_off_even_outside_game(self):
        self.start_chain()
        self.assertFalse(self.tick(0.4, toggle=True, use_default_target=False))
        self.assertFalse(self.controller.enabled)
        self.assertEqual(self.controller.state, ChainState.IDLE)
        self.assertEqual(self.feedback, [True, False])

    def test_waiting_has_no_timeout(self):
        self.enable()
        self.assertFalse(self.tick(600))
        self.assert_waiting_enabled()
        self.tick(601, left=True)
        self.tick(601.1)
        self.assertEqual(self.controller.state, ChainState.MONITORING)

    def test_initial_release_timeout(self):
        self.enable()
        self.tick(.2, left=True)
        self.tick(3.3, left=True)
        self.assert_waiting_enabled()

    def test_chain_click_limit(self):
        self.start_chain()
        for _ in range(ASSIST_SETTINGS.maximum_automatic_clicks):
            self.controller.register_click(1, live=True)
        self.assertFalse(self.tick(1.1))
        self.assert_waiting_enabled()

    def test_held_toggle_does_not_repeat(self):
        self.tick(0, toggle=True)
        self.tick(0.1, toggle=True)
        self.tick(0.2, toggle=True)
        self.assertTrue(self.controller.enabled)
        self.assertEqual(self.feedback, [True])

    def test_cannot_enable_outside_game(self):
        self.tick(0, toggle=True, use_default_target=False)
        self.assertFalse(self.controller.enabled)

    def test_toggle_on_while_mouse_held_requires_fresh_press(self):
        self.tick(0, toggle=True, left=True)
        self.tick(0.1, left=True)
        self.tick(0.2)
        self.assert_waiting_enabled()
        self.tick(0.3, left=True)
        self.tick(0.4)
        self.assertEqual(self.controller.state, ChainState.MONITORING)

    def test_movement_cancel_then_new_target_works(self):
        self.start_chain()
        new_target = GameTarget(123, (800, 500), {})
        self.tick(0.4, target=new_target)
        self.assert_waiting_enabled()
        self.tick(0.5, target=new_target, left=True)
        self.tick(0.6, target=new_target)
        self.assertEqual(self.controller.anchor, new_target.position)
        self.assertEqual(self.controller.state, ChainState.MONITORING)

    def test_refocus_click_does_not_start_chain(self):
        self.enable()
        self.tick(0.2, use_default_target=False)
        self.tick(0.3, left=True)
        self.tick(0.4)
        self.assert_waiting_enabled()
        self.tick(0.5, left=True)
        self.tick(0.6)
        self.assertEqual(self.controller.state, ChainState.MONITORING)

    def test_two_successful_chains_without_rearming(self):
        self.start_chain()
        for timestamp, match in [(0.4, False), (0.5, False), (0.6, True)]:
            self.assertFalse(self.controller.observe_cue(match, timestamp))
        self.assertTrue(self.controller.observe_cue(True, 0.7))
        self.controller.register_click(0.7, live=True)
        self.tick(5.8)
        self.assert_waiting_enabled()
        self.tick(6.0, left=True)
        self.tick(6.1)
        self.assertEqual(self.controller.click_count, 0)
        for timestamp, match in [(6.2, False), (6.3, False), (6.4, True)]:
            self.assertFalse(self.controller.observe_cue(match, timestamp))
        self.assertTrue(self.controller.observe_cue(True, 6.5))
        self.controller.register_click(6.5, live=True)
        self.assertTrue(self.controller.enabled)
        self.assertEqual(self.feedback, [True])
