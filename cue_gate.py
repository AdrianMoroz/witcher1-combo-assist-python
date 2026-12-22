"""Debounce the attack cue, independent of the operating system."""

from dataclasses import dataclass, field

from settings import ASSIST_SETTINGS, AssistSettings


@dataclass
class CueGate:
    """Allow one event per newly illuminated cursor, never per captured frame."""

    settings: AssistSettings = ASSIST_SETTINGS
    clear_frames: int = field(default=0, init=False)
    matching_frames: int = field(default=0, init=False)
    ready_for_cue: bool = field(default=False, init=False)
    last_event_at: float = field(default=float("-inf"), init=False)

    def update(self, matches_flame: bool, timestamp: float) -> bool:
        if not matches_flame:
            self.matching_frames = 0
            self.clear_frames += 1
            if self.clear_frames >= self.settings.clear_frames_required:
                self.ready_for_cue = True
            return False

        self.clear_frames = 0
        self.matching_frames += 1

        # A continuous flame may last hundreds of milliseconds. Only the
        # first confirmed transition is eligible for an automatic click.
        if not self.ready_for_cue:
            return False
        if self.matching_frames < self.settings.matching_frames_required:
            return False

        self.ready_for_cue = False
        if timestamp - self.last_event_at < self.settings.minimum_click_interval_seconds:
            return False

        self.last_event_at = timestamp
        return True
