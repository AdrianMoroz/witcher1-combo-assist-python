import unittest
from unittest.mock import Mock, patch

import numpy as np

from assistant import run_assistance
from controls import Key
from cursor_model import train_profile
from profile_store import LoadedProfile
from models import CursorSample, GameTarget
from settings import ASSIST_SETTINGS, CAPTURE_SIZE, RGB_CHANNELS
from dataclasses import replace


class AssistIntegrationTests(unittest.TestCase):
    def test_dry_run_never_calls_input(self):
        api, controller_log = self.run_loop(live=False)
        api.click_game_target.assert_not_called()
        self.assertTrue(any("Would click #1" in line for line in controller_log))

    def test_live_submits_one_click_per_cue(self):
        api, controller_log = self.run_loop(live=True)
        api.click_game_target.assert_called_once()
        self.assertTrue(any("Clicked #1" in line for line in controller_log))

    def test_remapped_hotkeys_work(self):
        api, controller_log = self.run_loop(live=False, toggle_key=Key.F9, exit_key=Key.F11)
        api.click_game_target.assert_not_called()
        self.assertTrue(any("Would click #1" in line for line in controller_log))
        self.assertTrue(any("F9: toggle" in line for line in controller_log))
        api.get_game_target.assert_called_with(require_capture_patch=False)

    def run_loop(self, *, live, toggle_key=Key.F8, exit_key=Key.F12):
        normal = np.zeros((CAPTURE_SIZE, CAPTURE_SIZE, RGB_CHANNELS), dtype=np.uint8)
        flame = normal.copy()
        flame[4:30, 4:7] = [250, 130, 12]
        profile = train_profile([flame] * 3, [normal] * 5)

        api = Mock()
        target = GameTarget(123, (500, 500), {})
        api.get_game_target.return_value = target
        api.click_game_target.return_value = True

        # Arm, release F8, press/release mouse, then monitor clear and flame.
        key_states = [(True, False), (False, False), (False, True), (False, False)]
        key_states.extend([(False, False)] * 5)
        poll = -1

        def is_key_down(key):
            nonlocal poll
            if key == exit_key:
                poll += 1
                return poll >= len(key_states)
            if key == toggle_key:
                return key_states[poll][0]
            if key == Key.LEFT_MOUSE:
                return key_states[poll][1]
            return False

        api.is_key_down.side_effect = is_key_down
        cursor = Mock()
        cursor.capture.side_effect = [
            CursorSample(image, 1, 1, True)
            for image in [normal, normal, flame, flame, flame]
        ]
        with (
            patch("assistant.load_effective_profile", return_value=LoadedProfile(profile, "test profile")),
            patch("assistant.log") as logger,
            patch("assistant.sleep_until_next_poll"),
            patch("assistant.time.monotonic", side_effect=[i / 10 for i in range(len(key_states))]),
        ):
            run_assistance(api, cursor, live=live, settings=replace(ASSIST_SETTINGS, audible_feedback=False, toggle_key=toggle_key.name, exit_key=exit_key.name))
        return api, [call.args[0] for call in logger.call_args_list]
