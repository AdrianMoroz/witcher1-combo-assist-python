"""Win32 virtual-key values used by the utility and its cancellation guards."""

from enum import IntEnum


class Key(IntEnum):
    LEFT_MOUSE = 0x01
    RIGHT_MOUSE = 0x02
    TAB = 0x09
    SHIFT = 0x10
    CONTROL = 0x11
    ALT = 0x12
    ESCAPE = 0x1B
    SPACE = 0x20
    F1 = 0x70
    F2 = 0x71
    F3 = 0x72
    F4 = 0x73
    F5 = 0x74
    F6 = 0x75
    F7 = 0x76
    F8 = 0x77
    F9 = 0x78
    F10 = 0x79
    F11 = 0x7A
    F12 = 0x7B


RECORD_KEY = Key.F6
STOP_RECORDING_KEY = Key.F7
FUNCTION_KEY_NAMES = tuple(key.name for key in Key if key.name.startswith("F"))

CANCEL_KEYS = (
    Key.RIGHT_MOUSE,
    Key.ESCAPE,
    Key.TAB,
    Key.SPACE,
    Key.SHIFT,
    Key.CONTROL,
    Key.ALT,
    *range(ord("0"), ord("9") + 1),
    *range(ord("A"), ord("Z") + 1),
)
