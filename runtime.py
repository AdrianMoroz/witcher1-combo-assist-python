"""Small runtime utilities shared by recording and assistance."""

import time
import sys
from datetime import datetime

from settings import SESSION_LOG_PATH


def log(message: str) -> None:
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    line = f"{timestamp} {message}"
    if sys.stdout is not None:
        print(line, flush=True)
    with SESSION_LOG_PATH.open("a", encoding="utf-8") as log_file:
        log_file.write(line + "\n")


def sleep_until_next_poll(started_at: float, interval_seconds: float) -> None:
    # Subtract work time to maintain the target polling frequency.
    elapsed_seconds = time.monotonic() - started_at
    time.sleep(max(0.0, interval_seconds - elapsed_seconds))
