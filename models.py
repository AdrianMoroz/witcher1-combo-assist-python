"""Shared types; importing them does not require Windows."""

from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

CursorImage = NDArray[np.uint8]
ScreenPosition = tuple[int, int]


class GameTarget(NamedTuple):
    window_handle: int
    position: ScreenPosition
    capture_rectangle: dict[str, int]


@dataclass(frozen=True)
class CursorSample:
    image: CursorImage
    handle: int
    flags: int
    valid: bool
