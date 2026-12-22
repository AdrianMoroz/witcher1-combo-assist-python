"""Native click-through desktop indicator; no rendering hook or game injection.

Create/show/hide on the main GUI thread. The window is layered, non-activating,
and transparent to mouse events. It is not intended for exclusive fullscreen.
"""

import ctypes
from ctypes import wintypes

from overlay_layout import calculate_placement, OverlayPlacement
from windows import bind_api, user32, kernel32, gdi32, delete_object

WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_POPUP = 0x80000000
WS_BORDER = 0x00800000
SS_CENTER = 0x0001
SS_CENTERIMAGE = 0x0200
SS_NOPREFIX = 0x0080
LWA_ALPHA = 0x00000002
OVERLAY_OPACITY = 240
HWND_TOPMOST = wintypes.HWND(-1)
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SWP_HIDEWINDOW = 0x0080
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
WM_SETFONT = 0x0030
FONT_WEIGHT_BOLD = 700
DEFAULT_CHARSET = 1
CLEARTYPE_QUALITY = 5
FONT_FACE = "Segoe UI"

create_window = bind_api(
    user32, "CreateWindowExW",
    [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
     ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     wintypes.HWND, wintypes.HANDLE, wintypes.HINSTANCE, ctypes.c_void_p],
    wintypes.HWND,
)
get_module_handle = bind_api(
    kernel32, "GetModuleHandleW", [wintypes.LPCWSTR], wintypes.HINSTANCE
)
set_layered_attributes = bind_api(
    user32, "SetLayeredWindowAttributes",
    [wintypes.HWND, wintypes.DWORD, wintypes.BYTE, wintypes.DWORD], wintypes.BOOL,
)
set_window_position = bind_api(
    user32, "SetWindowPos",
    [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     ctypes.c_int, wintypes.UINT],
    wintypes.BOOL,
)
set_window_text = bind_api(
    user32, "SetWindowTextW", [wintypes.HWND, wintypes.LPCWSTR], wintypes.BOOL
)
destroy_window = bind_api(user32, "DestroyWindow", [wintypes.HWND], wintypes.BOOL)
send_message = bind_api(
    user32, "SendMessageW",
    [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM],
    ctypes.c_ssize_t,
)
create_font = bind_api(
    gdi32, "CreateFontW", [ctypes.c_int] * 5 + [wintypes.DWORD] * 8 + [wintypes.LPCWSTR],
    wintypes.HANDLE,
)


class StatusOverlay:
    def __init__(self):
        self.handle = create_window(
            WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW,
            "STATIC", "", WS_POPUP | WS_BORDER | SS_CENTER | SS_CENTERIMAGE | SS_NOPREFIX,
            0, 0, 1, 1, None, None, get_module_handle(None), None,
        )
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        self.font = None
        self.visible = False
        self.last_text = ""
        self.last_placement: OverlayPlacement | None = None

        if not set_layered_attributes(self.handle, 0, OVERLAY_OPACITY, LWA_ALPHA):
            self.close()
            raise ctypes.WinError(ctypes.get_last_error())

    def update(self, client, text: str, corner: str, size: str) -> None:
        placement = calculate_placement(client, corner, size) if client else None
        if placement is None:
            self.hide()
            return

        if not self.last_placement or placement.font_height != self.last_placement.font_height:
            new_font = create_font(
                -placement.font_height, 0, 0, 0, FONT_WEIGHT_BOLD,
                0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, FONT_FACE,
            )
            if not new_font:
                raise ctypes.WinError(ctypes.get_last_error())
            send_message(self.handle, WM_SETFONT, new_font, 1)
            if self.font:
                delete_object(self.font)
            self.font = new_font

        if text != self.last_text:
            if not set_window_text(self.handle, text):
                raise ctypes.WinError(ctypes.get_last_error())
            self.last_text = text

        if not self.visible or placement != self.last_placement:
            if not set_window_position(
                self.handle, HWND_TOPMOST, placement.x, placement.y,
                placement.width, placement.height, SWP_NOACTIVATE | SWP_SHOWWINDOW,
            ):
                raise ctypes.WinError(ctypes.get_last_error())
            self.visible = True
            self.last_placement = placement

    def hide(self) -> None:
        if self.handle and self.visible:
            set_window_position(
                self.handle, None, 0, 0, 0, 0,
                SWP_NOACTIVATE | SWP_HIDEWINDOW | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER,
            )
            self.visible = False

    def close(self) -> None:
        if self.handle:
            destroy_window(self.handle)
            self.handle = None
        if self.font:
            delete_object(self.font)
            self.font = None
        self.visible = False
