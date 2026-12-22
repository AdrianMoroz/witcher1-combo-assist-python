"""Thread-safe connection between the control panel and runtime sessions."""

from dataclasses import dataclass
from queue import Queue
from threading import Event, Thread

from assistant import AssistStatus, run_assistance
from panel_preferences import PanelPreferences
from recording import run_recorder
from runtime import log


@dataclass(frozen=True)
class SessionEvent:
    kind: str
    payload: str | AssistStatus | None = None


class PanelSession:
    """One worker at a time; GUI objects remain entirely on the main thread."""

    def __init__(self, windows_api):
        self.windows_api = windows_api
        self.events: Queue[SessionEvent] = Queue()
        self.stop_requested = Event()
        self.worker: Thread | None = None

    @property
    def running(self) -> bool:
        return bool(self.worker and self.worker.is_alive())

    def start(self, mode: str, preferences: PanelPreferences) -> None:
        if self.running:
            raise RuntimeError("Stop the current session first.")
        if mode not in ("dry", "live", "record"):
            raise ValueError("Invalid session mode.")
        self.stop_requested.clear()
        self.worker = Thread(
            target=self._run, args=(mode, preferences),
            name="witcher-combo-session",
        )
        self.worker.start()

    def stop(self) -> None:
        self.stop_requested.set()

    def _report(self, message: str) -> None:
        log(message)
        self.events.put(SessionEvent("log", message))

    def _run(self, mode: str, preferences: PanelPreferences) -> None:
        try:
            # GDI capture objects belong to the thread that creates them.
            with self.windows_api.SessionLock(), self.windows_api.CursorCapture() as cursor:
                if mode == "record":
                    import mss

                    with mss.mss() as screen:
                        run_recorder(
                            self.windows_api, screen, cursor,
                            should_stop=self.stop_requested.is_set,
                            logger=self._report,
                        )
                else:
                    run_assistance(
                        self.windows_api, cursor, live=(mode == "live"),
                        settings=preferences.assist_settings(),
                        use_default_profile=preferences.use_default_profile,
                        should_stop=self.stop_requested.is_set,
                        logger=self._report,
                        on_status=lambda status: self.events.put(SessionEvent("status", status)),
                    )
        except (Exception, SystemExit) as exc:
            self.events.put(SessionEvent("error", str(exc)))
        finally:
            self.events.put(SessionEvent("finished"))
