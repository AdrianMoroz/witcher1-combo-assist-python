import unittest
from unittest.mock import MagicMock, patch
from threading import Event

from assistant import status_from_controller, AssistStatus
from chain import ChainController, ControlSnapshot
from settings import ASSIST_SETTINGS
from models import GameTarget
from panel_preferences import PanelPreferences
from panel_session import PanelSession


class StatusTests(unittest.TestCase):
    def test_display_updates_from_controller_state(self):
        controller = ChainController(log=lambda message: None)
        target = GameTarget(123, (500, 500), {})
        self.assertEqual(status_from_controller(controller, live=True).display_text,
                         "ASSIST OFF | Disabled")
        controller.tick(ControlSnapshot(target, True, False, False), 0)
        self.assertEqual(status_from_controller(controller, live=True).phase, "Ready")
        controller.tick(ControlSnapshot(target, False, True, False), .1)
        controller.tick(ControlSnapshot(target, False, False, False), .2)
        controller.register_click(.3, live=True)
        status = status_from_controller(controller, live=True)
        self.assertEqual(status.phase, "Monitoring")
        self.assertEqual(status.click_count, 1)
        controller.tick(ControlSnapshot(None, False, False, False), .4)
        self.assertEqual(status_from_controller(controller, live=True).phase, "Paused")

    def test_dry_run_indicator_cannot_look_live(self):
        controller = ChainController(log=lambda message: None)
        status = status_from_controller(controller, live=False)
        self.assertEqual(status.display_text, "DRY RUN OFF | Disabled")


class SessionTests(unittest.TestCase):
    def test_worker_stops_and_releases_resources(self):
        api = MagicMock()
        entered = Event()
        session = PanelSession(api)

        def fake_assist(windows, cursor, **kwargs):
            entered.set()
            kwargs["on_status"](AssistStatus(False, False, "Disabled", 0))
            session.stop_requested.wait(timeout=2)

        with patch("panel_session.run_assistance", side_effect=fake_assist):
            session.start("dry", PanelPreferences())
            self.assertTrue(entered.wait(timeout=2))
            with self.assertRaises(RuntimeError):
                session.start("live", PanelPreferences())
            session.stop()
            session.worker.join(timeout=2)
            self.assertFalse(session.running)

        self.assertEqual(session.events.get_nowait().kind, "status")
        self.assertEqual(session.events.get_nowait().kind, "finished")
        api.SessionLock.return_value.__exit__.assert_called_once()
        api.CursorCapture.return_value.__exit__.assert_called_once()

    def test_worker_failure_is_reported(self):
        api = MagicMock()
        api.SessionLock.return_value.__enter__.side_effect = RuntimeError("session already running")
        session = PanelSession(api)
        session.start("live", PanelPreferences())
        session.worker.join(timeout=2)
        self.assertFalse(session.running)
        error = session.events.get_nowait()
        self.assertEqual(error.kind, "error")
        self.assertIn("already running", error.payload)
        self.assertEqual(session.events.get_nowait().kind, "finished")
