"""Platform-independent positioning for the optional in-game indicator."""

from dataclasses import dataclass

OVERLAY_CORNERS = ("Top left", "Top right", "Bottom left", "Bottom right")
OVERLAY_SIZES = ("Normal", "Large")
NORMAL_WIDTH = 330
NORMAL_HEIGHT = 42
LARGE_WIDTH = 440
LARGE_HEIGHT = 58
EDGE_MARGIN = 14
NORMAL_FONT_HEIGHT = 20
LARGE_FONT_HEIGHT = 27


@dataclass(frozen=True)
class OverlayPlacement:
    x: int
    y: int
    width: int
    height: int
    font_height: int


def calculate_placement(
    client: tuple[int, int, int, int], corner: str, size: str
) -> OverlayPlacement | None:
    if corner not in OVERLAY_CORNERS or size not in OVERLAY_SIZES:
        raise ValueError("Invalid overlay position or size.")
    client_x, client_y, client_width, client_height = client
    width, height, font = (
        (LARGE_WIDTH, LARGE_HEIGHT, LARGE_FONT_HEIGHT)
        if size == "Large" else (NORMAL_WIDTH, NORMAL_HEIGHT, NORMAL_FONT_HEIGHT)
    )
    if client_width < width + 2 * EDGE_MARGIN or client_height < height + 2 * EDGE_MARGIN:
        return None

    x = (
        client_x + EDGE_MARGIN if corner.endswith("left")
        else client_x + client_width - width - EDGE_MARGIN
    )
    y = (
        client_y + EDGE_MARGIN if corner.startswith("Top")
        else client_y + client_height - height - EDGE_MARGIN
    )
    return OverlayPlacement(x, y, width, height, font)
