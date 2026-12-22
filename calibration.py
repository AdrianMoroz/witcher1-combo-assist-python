"""Small Tkinter interface for labeling captured cursor images."""

from enum import Enum
from tkinter import Button, Frame, Label, Scale, Tk
from tkinter import HORIZONTAL, messagebox
from collections import Counter
from bisect import bisect_right

from PIL import Image, ImageTk

from cursor_model import train_profile
from recording import RecordedFrame, load_recording
from settings import PROFILE_PATH, RECORDINGS_DIRECTORY

WINDOW_SIZE = "800x690"
PREVIEW_SIZE = (320, 320)
LARGE_FRAME_STEP = 10
SLIDER_LENGTH = 600
TEXT_WRAP_WIDTH = 650
SECTION_PADDING = 8
CONTROL_PADDING = 5


class FrameLabel(Enum):
    FLAME = "Flame"
    OTHER = "Other"


class CalibrationWindow:
    def __init__(self, root: Tk, frames: list[RecordedFrame]):
        self.root = root
        self.frames = frames
        self.labels: dict[int, FrameLabel] = {}
        self.current_index = 0
        self.recording_starts = [
            index for index, frame in enumerate(frames)
            if index == 0 or frame.recording_name != frames[index - 1].recording_name
        ]

        root.title("Combo Assist – calibrate the actual cursor")
        root.geometry(WINDOW_SIZE)
        Label(
            root,
            text=(
                "Label the RIGHT image only if it actually shows the Witcher cursor.\n"
                "P = flame, N = other, U = unlabel. ←/→ = frame, ↑/↓ = 10 frames.\nPage Up / Page Down = previous / next recording. Ctrl+S = save profile."
            ),
            justify="center",
        ).pack(pady=SECTION_PADDING)

        previews = Frame(root)
        previews.pack(pady=SECTION_PADDING)
        self.desktop_preview = self.create_preview(previews, "Desktop screenshot")
        self.cursor_preview = self.create_preview(previews, "Separate Win32 cursor")

        self.status = Label(root, wraplength=TEXT_WRAP_WIDTH)
        self.status.pack()
        self.result = Label(root, wraplength=TEXT_WRAP_WIDTH, justify="left")
        self.result.pack(pady=CONTROL_PADDING)
        self.slider = Scale(
            root, from_=0, to=len(frames) - 1, orient=HORIZONTAL,
            length=SLIDER_LENGTH, showvalue=False, command=self.on_slider_change,
        )
        self.slider.pack()
        recording_navigation = Frame(root)
        recording_navigation.pack(pady=CONTROL_PADDING)
        Button(
            recording_navigation, text="Previous recording (PgUp)",
            command=lambda: self.navigate_recording(-1),
        ).pack(side="left", padx=CONTROL_PADDING)
        Button(
            recording_navigation, text="Next recording (PgDn)",
            command=lambda: self.navigate_recording(1),
        ).pack(side="left", padx=CONTROL_PADDING)

        controls = Frame(root)
        controls.pack()
        buttons = (
            ("Flame (P)", lambda: self.mark(FrameLabel.FLAME)),
            ("Other (N)", lambda: self.mark(FrameLabel.OTHER)),
            ("Undo (U)", lambda: self.mark(None)),
            ("Save profile", self.save_profile),
        )
        for title, action in buttons:
            Button(controls, text=title, command=action).pack(
                side="left", padx=CONTROL_PADDING
            )

        for key, step in (
            ("Left", -1), ("Right", 1), ("Up", -LARGE_FRAME_STEP),
            ("Down", LARGE_FRAME_STEP),
        ):
            root.bind(f"<{key}>", lambda event, delta=step: self.navigate(delta))

        for key in ("p", "P"):
            root.bind(f"<KeyPress-{key}>", lambda event: self.mark(FrameLabel.FLAME))
        for key in ("n", "N"):
            root.bind(f"<KeyPress-{key}>", lambda event: self.mark(FrameLabel.OTHER))
        for key in ("u", "U"):
            root.bind(f"<KeyPress-{key}>", lambda event: self.mark(None))
        root.bind("<Prior>", lambda event: self.navigate_recording(-1))
        root.bind("<Next>", lambda event: self.navigate_recording(1))
        root.bind("<Control-s>", lambda event: self.save_profile())
        self.refresh()

    @staticmethod
    def create_preview(parent: Frame, title: str) -> Label:
        column = Frame(parent)
        column.pack(side="left", padx=CONTROL_PADDING)
        Label(column, text=title).pack()
        preview = Label(column)
        preview.pack()
        return preview

    @staticmethod
    def display_image(preview: Label, pixels) -> None:
        image = Image.fromarray(pixels).resize(PREVIEW_SIZE, Image.Resampling.NEAREST)
        photo = ImageTk.PhotoImage(image)
        preview.configure(image=photo)
        preview.image = photo  # Keep a reference; Tk otherwise loses the image.

    def refresh(self) -> None:
        frame = self.frames[self.current_index]
        self.display_image(self.desktop_preview, frame.desktop_image)
        self.display_image(self.cursor_preview, frame.cursor_image)

        counts = Counter(self.labels.values())
        current_label = self.labels.get(self.current_index)
        label_text = current_label.value if current_label else "unlabelled"
        draw_status = "OK" if frame.cursor_valid else "FAILED"
        recording_index = bisect_right(self.recording_starts, self.current_index) - 1
        recording_start = self.recording_starts[recording_index]
        recording_end = (
            self.recording_starts[recording_index + 1]
            if recording_index + 1 < len(self.recording_starts) else len(self.frames)
        )
        local_frame = self.current_index - recording_start + 1
        local_total = recording_end - recording_start
        self.status.configure(
            text=(
                f"Recording {recording_index + 1}/{len(self.recording_starts)} • "
                f"Frame {local_frame}/{local_total} (overall {self.current_index + 1}/{len(self.frames)}) • "
                f"{frame.elapsed_seconds:.2f}s • {label_text}\n"
                f"Flame: {counts[FrameLabel.FLAME]} | Other: {counts[FrameLabel.OTHER]} | "
                f"Win32 cursor: {frame.cursor_handle:#x} flags {frame.cursor_flags} | "
                f"Draw: {draw_status}\n{frame.recording_name}"
            )
        )

    def show(self, index: int) -> None:
        self.current_index = max(0, min(len(self.frames) - 1, index))
        self.slider.set(self.current_index)
        self.refresh()

    def on_slider_change(self, value: str) -> None:
        index = int(float(value))
        if index != self.current_index:
            self.show(index)

    def navigate(self, step: int) -> str:
        self.show(self.current_index + step)
        return "break"  # Avoid the slider handling the same arrow key twice.

    def navigate_recording(self, step: int) -> str:
        current = bisect_right(self.recording_starts, self.current_index) - 1
        next_index = max(0, min(len(self.recording_starts) - 1, current + step))
        self.show(self.recording_starts[next_index])
        return "break"

    def mark(self, label: FrameLabel | None) -> None:
        if label is None:
            self.labels.pop(self.current_index, None)
        elif self.frames[self.current_index].cursor_valid:
            self.labels[self.current_index] = label
        else:
            self.result.configure(
                text="Cursor drawing failed for this frame; it cannot be labeled.",
                fg="red",
            )
        self.refresh()

    def save_profile(self) -> None:
        flame_images = [
            self.frames[index].cursor_image
            for index, label in self.labels.items() if label is FrameLabel.FLAME
        ]
        other_images = [
            self.frames[index].cursor_image
            for index, label in self.labels.items() if label is FrameLabel.OTHER
        ]

        try:
            profile = train_profile(flame_images, other_images)
            profile.save(PROFILE_PATH)
        except (ValueError, OSError) as exc:
            self.result.configure(text=str(exc), fg="red")
            return

        self.result.configure(
            text=(
                f"Saved {len(profile.flame_fingerprints)} distinct flame cursor images. "
                "Now test Dry run on a different fight."
            ),
            fg="green",
        )


def run_calibration() -> None:
    root = Tk()
    root.withdraw()
    frames = []
    skipped = []
    for path in sorted(RECORDINGS_DIRECTORY.glob("*.npz")):
        try:
            frames.extend(load_recording(path))
        except (ValueError, KeyError, OSError) as exc:
            skipped.append(f"{path.name}: {exc}")

    if not frames:
        details = "\n".join(skipped)
        messagebox.showwarning(
            "No usable recordings",
            "Record cursor samples first.\n" + details,
            parent=root,
        )
        root.destroy()
        return

    if skipped:
        messagebox.showwarning(
            "Skipped invalid recordings",
            "\n".join(skipped),
            parent=root,
        )
    CalibrationWindow(root, frames)
    root.deiconify()
    root.mainloop()
