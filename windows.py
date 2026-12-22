"""Win32 input and cursor capture.

This module reads the global cursor image and foreground-window metadata.
It does not inject DLLs, read game memory or modify game resources.
"""

import ctypes
from ctypes import wintypes
import ntpath

import numpy as np

from controls import Key
from models import CursorSample, GameTarget, ScreenPosition
from settings import (
    CAPTURE_SIZE,
    CURSOR_ANIMATION_FRAME,
    CURSOR_BACKGROUND_ALPHA,
    CURSOR_BACKGROUND_GRAY,
    CURSOR_DRAW_OFFSET,
)

GAME_EXECUTABLE = "witcher.exe"
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
MAX_PROCESS_PATH_LENGTH = 32768
KEY_IS_DOWN = 0x8000
GA_ROOT = 2
CURSOR_SHOWING = 1
DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
BI_RGB = 0
DIB_RGB_COLORS = 0
BITMAP_PLANES = 1
BITMAP_BITS_PER_PIXEL = 32
BGRA_CHANNELS = 4
DI_NORMAL = 0x0003
HGDI_ERROR = ctypes.c_void_p(-1).value

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)


def bind_api(library, function_name, argument_types, return_type):
    """Declare signatures explicitly, particularly pointer-sized handles."""
    function = getattr(library, function_name)
    function.argtypes = argument_types
    function.restype = return_type
    return function


try:
    set_dpi_context = bind_api(
        user32, "SetProcessDpiAwarenessContext", [ctypes.c_void_p], wintypes.BOOL
    )
    set_dpi_context(ctypes.c_void_p(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2))
except (AttributeError, OSError):
    user32.SetProcessDPIAware()

get_foreground_window = bind_api(user32, "GetForegroundWindow", [], wintypes.HWND)
get_window_process_id = bind_api(
    user32, "GetWindowThreadProcessId",
    [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD,
)
open_process = bind_api(
    kernel32, "OpenProcess",
    [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE,
)
query_process_image = bind_api(
    kernel32, "QueryFullProcessImageNameW",
    [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)],
    wintypes.BOOL,
)
close_handle = bind_api(kernel32, "CloseHandle", [wintypes.HANDLE], wintypes.BOOL)
get_cursor_position = bind_api(
    user32, "GetCursorPos", [ctypes.POINTER(wintypes.POINT)], wintypes.BOOL
)
get_client_rectangle = bind_api(
    user32, "GetClientRect",
    [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL,
)
client_to_screen = bind_api(
    user32, "ClientToScreen",
    [wintypes.HWND, ctypes.POINTER(wintypes.POINT)], wintypes.BOOL,
)
window_from_point = bind_api(user32, "WindowFromPoint", [wintypes.POINT], wintypes.HWND)
get_ancestor = bind_api(
    user32, "GetAncestor", [wintypes.HWND, wintypes.UINT], wintypes.HWND
)
get_async_key_state = bind_api(
    user32, "GetAsyncKeyState", [ctypes.c_int], ctypes.c_short
)


def is_key_down(virtual_key: int) -> bool:
    return bool(get_async_key_state(virtual_key) & KEY_IS_DOWN)


def process_name(window_handle: int) -> str:
    if not window_handle:
        return ""

    process_id = wintypes.DWORD()
    get_window_process_id(window_handle, ctypes.byref(process_id))
    process_handle = open_process(
        PROCESS_QUERY_LIMITED_INFORMATION, False, process_id.value
    )
    if not process_handle:
        return ""

    try:
        path_buffer = ctypes.create_unicode_buffer(MAX_PROCESS_PATH_LENGTH)
        buffer_size = wintypes.DWORD(len(path_buffer))
        if not query_process_image(
            process_handle, 0, path_buffer, ctypes.byref(buffer_size)
        ):
            return ""

        return ntpath.basename(path_buffer.value).lower()
    finally:
        close_handle(process_handle)


def cursor_position() -> ScreenPosition | None:
    point = wintypes.POINT()
    if not get_cursor_position(ctypes.byref(point)):
        return None
    return point.x, point.y


def get_game_target(
    capture_size: int = CAPTURE_SIZE, *, require_capture_patch: bool = True
) -> GameTarget | None:
    """Verify that the mouse (and optionally the recording patch) is in-game."""
    window_handle = get_foreground_window()
    if process_name(window_handle) != GAME_EXECUTABLE:
        return None

    position = cursor_position()
    if position is None:
        return None

    cursor_x, cursor_y = position
    client_rectangle = wintypes.RECT()
    client_origin = wintypes.POINT()
    if not get_client_rectangle(window_handle, ctypes.byref(client_rectangle)):
        return None
    if not client_to_screen(window_handle, ctypes.byref(client_origin)):
        return None

    left = cursor_x - capture_size // 2
    top = cursor_y - capture_size // 2
    right = left + capture_size
    bottom = top + capture_size
    if not (
        client_origin.x <= cursor_x < client_origin.x + client_rectangle.right
        and client_origin.y <= cursor_y < client_origin.y + client_rectangle.bottom
    ):
        return None

    if require_capture_patch and (
        left < client_origin.x
        or top < client_origin.y
        or right > client_origin.x + client_rectangle.right
        or bottom > client_origin.y + client_rectangle.bottom
    ):
        return None

    # Check the center and all four corners for a covering window.
    screen_points = (position,)
    if require_capture_patch:
        screen_points += (
            (left, top), (right - 1, top),
            (left, bottom - 1), (right - 1, bottom - 1),
        )
    for screen_x, screen_y in screen_points:
        point_window = window_from_point(wintypes.POINT(screen_x, screen_y))
        if get_ancestor(point_window, GA_ROOT) != window_handle:
            return None

    return GameTarget(
        window_handle, position,
        {"left": left, "top": top, "width": capture_size, "height": capture_size},
    )


class CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", wintypes.HANDLE),
        ("ptScreenPos", wintypes.POINT),
    ]


get_cursor_info = bind_api(
    user32, "GetCursorInfo", [ctypes.POINTER(CURSORINFO)], wintypes.BOOL
)


def cursor_info() -> tuple[int, int]:
    info = CURSORINFO()
    info.cbSize = ctypes.sizeof(info)
    if not get_cursor_info(ctypes.byref(info)):
        return 0, 0
    return int(info.hCursor or 0), int(info.flags)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("union",)
    _fields_ = [("type", wintypes.DWORD), ("union", INPUTUNION)]


send_input = bind_api(
    user32, "SendInput",
    [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int], wintypes.UINT,
)


def click_game_target(expected_target: GameTarget) -> bool:
    """Send one click only if focus and pointer position have not changed."""
    current_target = get_game_target(require_capture_patch=False)
    if current_target != expected_target:
        return False
    if is_key_down(Key.LEFT_MOUSE) or is_key_down(Key.RIGHT_MOUSE):
        return False

    # Preserve the down/up pair used in the tested prototype.
    click_events = (INPUT * 2)()
    click_events[0].type = INPUT_MOUSE
    click_events[0].mi.dwFlags = MOUSEEVENTF_LEFTDOWN
    click_events[1].type = INPUT_MOUSE
    click_events[1].mi.dwFlags = MOUSEEVENTF_LEFTUP
    sent_count = send_input(len(click_events), click_events, ctypes.sizeof(INPUT))

    if sent_count == 1:
        # Best-effort release if Windows accepted only the button-down event.
        release = INPUT()
        release.type = INPUT_MOUSE
        release.mi.dwFlags = MOUSEEVENTF_LEFTUP
        send_input(1, ctypes.byref(release), ctypes.sizeof(INPUT))

    return sent_count == len(click_events)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("header", BITMAPINFOHEADER), ("colors", wintypes.DWORD * 1)]


create_compatible_dc = bind_api(
    gdi32, "CreateCompatibleDC", [wintypes.HDC], wintypes.HDC
)
create_dib_section = bind_api(
    gdi32, "CreateDIBSection",
    [
        wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
    ],
    wintypes.HANDLE,
)
select_object = bind_api(
    gdi32, "SelectObject", [wintypes.HDC, wintypes.HANDLE], wintypes.HANDLE
)
delete_object = bind_api(gdi32, "DeleteObject", [wintypes.HANDLE], wintypes.BOOL)
delete_dc = bind_api(gdi32, "DeleteDC", [wintypes.HDC], wintypes.BOOL)
flush_gdi = bind_api(gdi32, "GdiFlush", [], wintypes.BOOL)
draw_icon = bind_api(
    user32, "DrawIconEx",
    [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HANDLE,
        ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.HANDLE, wintypes.UINT,
    ],
    wintypes.BOOL,
)


class CursorCapture:
    """Draw the current cursor into a private, reusable top-down BGRA bitmap."""

    def __init__(self, size: int = CAPTURE_SIZE):
        self.device_context = create_compatible_dc(None)
        if not self.device_context:
            raise ctypes.WinError(ctypes.get_last_error())

        self.bitmap = None
        self.previous_bitmap = None

        try:
            bitmap_info = BITMAPINFO()
            bitmap_info.header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bitmap_info.header.biWidth = size
            # Negative height produces a top-down bitmap.
            bitmap_info.header.biHeight = -size
            bitmap_info.header.biPlanes = BITMAP_PLANES
            bitmap_info.header.biBitCount = BITMAP_BITS_PER_PIXEL
            bitmap_info.header.biCompression = BI_RGB

            pixels_pointer = ctypes.c_void_p()
            self.bitmap = create_dib_section(
                self.device_context, ctypes.byref(bitmap_info), DIB_RGB_COLORS,
                ctypes.byref(pixels_pointer), None, 0,
            )
            if not self.bitmap or not pixels_pointer.value:
                raise ctypes.WinError(ctypes.get_last_error())

            self.previous_bitmap = select_object(self.device_context, self.bitmap)
            if not self.previous_bitmap or self.previous_bitmap == HGDI_ERROR:
                self.previous_bitmap = None
                raise ctypes.WinError(ctypes.get_last_error())

            buffer_type = ctypes.c_ubyte * (size * size * BGRA_CHANNELS)
            self.pixels = np.ctypeslib.as_array(
                buffer_type.from_address(pixels_pointer.value)
            ).reshape(size, size, BGRA_CHANNELS)
        except Exception:
            self.close()
            raise

    def capture(self) -> CursorSample:
        handle, flags = cursor_info()

        # Keep the background and draw offset identical to v0.2 so existing
        # exact-image hashes remain compatible.
        self.pixels[:, :, :3] = CURSOR_BACKGROUND_GRAY
        self.pixels[:, :, 3] = CURSOR_BACKGROUND_ALPHA
        valid = bool(
            handle and flags == CURSOR_SHOWING
            and draw_icon(
                self.device_context, CURSOR_DRAW_OFFSET, CURSOR_DRAW_OFFSET,
                handle, 0, 0, CURSOR_ANIMATION_FRAME, None, DI_NORMAL,
            )
        )
        flush_gdi()

        # Convert BGRA into RGB and copy before the next capture overwrites it.
        image = self.pixels[:, :, :3][:, :, ::-1].copy()
        return CursorSample(image, handle, flags, valid)

    def close(self) -> None:
        if not self.device_context:
            return
        if self.previous_bitmap:
            select_object(self.device_context, self.previous_bitmap)
        if self.bitmap:
            delete_object(self.bitmap)
        delete_dc(self.device_context)
        self.device_context = None

    def __enter__(self) -> "CursorCapture":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()


# A named kernel object prevents concurrent CLI/GUI sessions from issuing
# duplicate clicks. Existence, not mutex ownership, is the lock.
SESSION_MUTEX_NAME = "Local\\OpenWitcherComboAssistSession"
ERROR_ALREADY_EXISTS = 183
create_mutex = bind_api(
    kernel32, "CreateMutexW", [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR],
    wintypes.HANDLE,
)


class SessionLock:
    def __enter__(self):
        ctypes.set_last_error(0)
        self.handle = create_mutex(None, False, SESSION_MUTEX_NAME)
        error_code = ctypes.get_last_error()
        if not self.handle:
            raise ctypes.WinError(error_code)
        if error_code == ERROR_ALREADY_EXISTS:
            close_handle(self.handle)
            self.handle = None
            raise RuntimeError("Another Combo Assist session is running. Stop it first.")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self.handle:
            close_handle(self.handle)
            self.handle = None


def foreground_game_rectangle() -> tuple[int, int, int, int] | None:
    """Client screen bounds for overlay positioning, independent of the mouse."""
    window_handle = get_foreground_window()
    if process_name(window_handle) != GAME_EXECUTABLE:
        return None
    rectangle = wintypes.RECT()
    origin = wintypes.POINT()
    if not get_client_rectangle(window_handle, ctypes.byref(rectangle)):
        return None
    if not client_to_screen(window_handle, ctypes.byref(origin)):
        return None
    return origin.x, origin.y, rectangle.right, rectangle.bottom
