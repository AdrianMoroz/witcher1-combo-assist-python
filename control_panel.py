"""Native desktop control panel. Tk widgets are accessed only on the GUI thread."""

from pathlib import Path
from queue import Empty
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

from assistant import AssistStatus
from controls import FUNCTION_KEY_NAMES
from overlay_layout import OVERLAY_CORNERS, OVERLAY_SIZES
from panel_preferences import PanelPreferences
from panel_session import PanelSession
from profile_store import load_effective_profile
from settings import PROJECT_DIRECTORY, RECORDINGS_DIRECTORY

UI_REFRESH_MS = 90
WINDOW_PADDING = 20
SECTION_PADDING = 12
ROW_PADDING = 5
LOG_VISIBLE_LINES = 7
MAX_LOG_LINES = 350


class ControlPanel:
    def __init__(self, root: tk.Tk, windows_api):
        self.root = root
        self.windows_api = windows_api
        self.session = PanelSession(windows_api)
        self.current_mode = None
        self.assist_status: AssistStatus | None = None
        self.overlay = None
        self.calibration_process: subprocess.Popen | None = None
        self.closing = False
        self.session_finished = False
        self.session_error = False
        self.locked_widgets = []

        preference_error = None
        try:
            preferences = PanelPreferences.load()
        except (ValueError, TypeError, OSError) as exc:
            preferences = PanelPreferences()
            preference_error = f"Saved settings could not be loaded: {exc}. Defaults restored."

        root.title("Witcher 1 Combo Assist")
        root.minsize(630, 640)
        root.geometry("710x730")
        root.protocol("WM_DELETE_WINDOW", self.close)

        self.toggle_key = tk.StringVar(value=preferences.toggle_key)
        self.exit_key = tk.StringVar(value=preferences.exit_key)
        self.movement = tk.StringVar(value=f"{preferences.movement_pixels:g}")
        self.sound = tk.BooleanVar(value=preferences.audible_feedback)
        self.default_profile = tk.BooleanVar(value=preferences.use_default_profile)
        self.overlay_enabled = tk.BooleanVar(value=preferences.overlay_enabled)
        self.overlay_corner = tk.StringVar(value=preferences.overlay_corner)
        self.overlay_size = tk.StringVar(value=preferences.overlay_size)
        self.status_text = tk.StringVar(value="Stopped · Assist OFF")
        self.profile_text = tk.StringVar()
        self.instruction = tk.StringVar(
            value="Start a dry run first, then switch to the game and use your toggle key."
        )

        self.build()
        root.update_idletasks()
        desired_width = min(max(710, root.winfo_reqwidth()), root.winfo_screenwidth() - 40)
        desired_height = min(max(730, root.winfo_reqheight()), root.winfo_screenheight() - 80)
        root.geometry(f"{desired_width}x{desired_height}")
        self.refresh_profile_text()
        if preference_error:
            self.append_log(preference_error)
        self.root.after(UI_REFRESH_MS, self.poll_events)

    def build(self):
        main = ttk.Frame(self.root, padding=WINDOW_PADDING)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(5, weight=1)

        ttk.Label(main, text="Witcher 1 Combo Assist", font=("Segoe UI", 19, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(main, textvariable=self.status_text, font=("Segoe UI", 14, "bold"),
                  wraplength=620).grid(row=1, column=0, sticky="ew", pady=(6, 3))
        ttk.Label(main, textvariable=self.instruction, wraplength=620,
                  justify="left").grid(row=2, column=0, sticky="ew", pady=(0, 10))

        actions = ttk.Frame(main)
        actions.grid(row=3, column=0, sticky="ew", pady=(0, SECTION_PADDING))
        self.start_dry = ttk.Button(actions, text="Start dry run", command=lambda: self.start("dry"))
        self.start_live = ttk.Button(actions, text="Start live mode", command=lambda: self.start("live"))
        self.stop_button = ttk.Button(actions, text="Stop session", command=self.stop, state="disabled")
        for button in (self.start_dry, self.start_live, self.stop_button):
            button.pack(side="left", padx=(0, ROW_PADDING), ipadx=6, ipady=3)

        options = ttk.Frame(main)
        options.grid(row=4, column=0, sticky="ew", pady=(0, SECTION_PADDING))
        options.columnconfigure(0, weight=1)
        options.columnconfigure(1, weight=1)

        controls = ttk.LabelFrame(options, text="Combat controls", padding=SECTION_PADDING)
        controls.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.choice(controls, 0, "Toggle key", self.toggle_key, FUNCTION_KEY_NAMES, lock=True)
        self.choice(controls, 1, "Exit key", self.exit_key, FUNCTION_KEY_NAMES, lock=True)
        ttk.Label(controls, text="Movement allowance (px)").grid(row=2, column=0, sticky="w", pady=ROW_PADDING)
        entry = ttk.Entry(controls, textvariable=self.movement, width=9)
        entry.grid(row=2, column=1, sticky="ew", pady=ROW_PADDING)
        self.locked_widgets.append((entry, "normal"))
        sound = ttk.Checkbutton(controls, text="Play toggle sounds", variable=self.sound)
        sound.grid(row=3, column=0, columnspan=2, sticky="w", pady=ROW_PADDING)
        self.locked_widgets.append((sound, "normal"))

        indicator = ttk.LabelFrame(options, text="In-game indicator", padding=SECTION_PADDING)
        indicator.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        ttk.Checkbutton(indicator, text="Show in-game status", variable=self.overlay_enabled).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=ROW_PADDING
        )
        self.choice(indicator, 1, "Position", self.overlay_corner, OVERLAY_CORNERS)
        self.choice(indicator, 2, "Text size", self.overlay_size, OVERLAY_SIZES)
        ttk.Label(indicator, text="Windowed or borderless mode recommended.",
                  wraplength=240).grid(row=3, column=0, columnspan=2, sticky="w", pady=ROW_PADDING)

        calibration = ttk.LabelFrame(options, text="Calibration", padding=SECTION_PADDING)
        calibration.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(SECTION_PADDING, 0))
        ttk.Label(calibration, textvariable=self.profile_text, wraplength=600).pack(anchor="w")
        force_default = ttk.Checkbutton(calibration, text="Always use bundled calibration",
                                        variable=self.default_profile, command=self.refresh_profile_text)
        force_default.pack(anchor="w", pady=(ROW_PADDING, 0))
        self.locked_widgets.append((force_default, "normal"))
        calibration_actions = ttk.Frame(calibration)
        calibration_actions.pack(fill="x", pady=(ROW_PADDING, 0))
        self.record_button = ttk.Button(calibration_actions, text="Record samples", command=lambda: self.start("record"))
        self.calibrate_button = ttk.Button(calibration_actions, text="Label recordings", command=self.launch_calibration)
        self.record_button.pack(side="left", padx=(0, ROW_PADDING))
        self.calibrate_button.pack(side="left")

        log_frame = ttk.LabelFrame(main, text="Activity", padding=8)
        log_frame.grid(row=5, column=0, sticky="nsew")
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        self.log_box = ScrolledText(log_frame, height=LOG_VISIBLE_LINES, width=65,
                                    wrap="word", state="disabled", font=("Consolas", 10))
        self.log_box.grid(row=0, column=0, sticky="nsew")
        self.start_dry.focus_set()

    def choice(self, parent, row, label, variable, values, *, lock=False):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=ROW_PADDING)
        chooser = ttk.Combobox(parent, textvariable=variable, values=values,
                               state="readonly", width=14)
        chooser.grid(row=row, column=1, sticky="ew", padx=(ROW_PADDING, 0), pady=ROW_PADDING)
        if lock:
            self.locked_widgets.append((chooser, "readonly"))
        parent.columnconfigure(1, weight=1)

    def preferences(self) -> PanelPreferences:
        try:
            movement = float(self.movement.get())
        except ValueError as exc:
            raise ValueError("Movement allowance must be a positive number.") from exc
        return PanelPreferences(
            toggle_key=self.toggle_key.get(), exit_key=self.exit_key.get(),
            movement_pixels=movement, audible_feedback=self.sound.get(),
            use_default_profile=self.default_profile.get(),
            overlay_enabled=self.overlay_enabled.get(),
            overlay_corner=self.overlay_corner.get(), overlay_size=self.overlay_size.get(),
        )

    def refresh_profile_text(self):
        try:
            loaded = load_effective_profile(use_default=self.default_profile.get())
            self.profile_text.set(f"Using: {loaded.source}. Manual calibration is optional.")
        except (ValueError, KeyError, OSError) as exc:
            self.profile_text.set(f"Profile unavailable: {exc}")

    def append_log(self, message: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        total_lines = int(self.log_box.index("end-1c").split(".")[0])
        if total_lines > MAX_LOG_LINES:
            self.log_box.delete("1.0", f"{total_lines - MAX_LOG_LINES + 1}.0")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def start(self, mode: str):
        if self.session.running or self.current_mode is not None:
            self.append_log("Stop the current session first.")
            return
        if self.calibration_process is not None and self.calibration_process.poll() is None:
            messagebox.showinfo("Calibration open", "Close the calibration window first.", parent=self.root)
            return
        try:
            preferences = self.preferences()
            if mode != "record":
                load_effective_profile(use_default=preferences.use_default_profile)
        except (ValueError, KeyError, OSError) as exc:
            messagebox.showerror("Check settings", str(exc), parent=self.root)
            return

        try:
            preferences.save()
        except OSError as exc:
            self.append_log(f"Settings could not be saved: {exc}")

        self.current_mode = mode
        self.session_finished = False
        self.session_error = False
        self.assist_status = None
        self.status_text.set("Starting session…")
        self.instruction.set(
            "Switch to The Witcher. F6 records a sample; F7 stops recording."
            if mode == "record" else
            f"Switch to The Witcher. Press {preferences.toggle_key} once to enable. "
            f"{preferences.exit_key} stops the session. Starts OFF."
        )
        self.set_running_controls(True)
        try:
            self.session.start(mode, preferences)
        except (ValueError, RuntimeError) as exc:
            self.append_log(f"Could not start: {exc}")
            self.finish_session()

    def set_running_controls(self, running: bool):
        for button in (self.start_dry, self.start_live, self.record_button, self.calibrate_button):
            button.configure(state="disabled" if running else "normal")
        for widget, normal_state in self.locked_widgets:
            widget.configure(state="disabled" if running else normal_state)
        self.stop_button.configure(state="normal" if running else "disabled")

    def stop(self):
        if self.current_mode is not None:
            self.status_text.set("Stopping…")
            self.stop_button.configure(state="disabled")
            self.session.stop()
            self.hide_overlay()

    def finish_session(self):
        self.current_mode = None
        self.assist_status = None
        self.hide_overlay()
        self.status_text.set("Stopped · Assist OFF" if not self.session_error else "Stopped · See activity for error")
        self.instruction.set("Start a dry run first, then switch to the game and use your toggle key.")
        self.set_running_controls(False)
        self.refresh_profile_text()

    def launch_calibration(self):
        if self.current_mode is not None:
            return
        if self.calibration_process is not None and self.calibration_process.poll() is None:
            messagebox.showinfo("Calibration", "The calibration window is already open.", parent=self.root)
            return
        if not any(RECORDINGS_DIRECTORY.glob("*.npz")):
            messagebox.showinfo(
                "No recordings", "Start Record samples, switch to the game and press F6. "
                "Press F7 afterwards.", parent=self.root
            )
            return
        interpreter = Path(sys.executable).with_name("pythonw.exe")
        if not interpreter.exists():
            interpreter = Path(sys.executable)
        try:
            self.calibration_process = subprocess.Popen(
                [str(interpreter), str(PROJECT_DIRECTORY / "combo.py"), "label"],
                cwd=PROJECT_DIRECTORY,
            )
        except OSError as exc:
            messagebox.showerror("Cannot open calibration", str(exc), parent=self.root)

    def update_overlay(self):
        if self.closing or self.session.stop_requested.is_set():
            self.hide_overlay()
            return

        if (
            self.current_mode not in ("dry", "live") or self.assist_status is None
            or not self.overlay_enabled.get()
        ):
            self.hide_overlay()
            return

        try:
            client = self.windows_api.foreground_game_rectangle()
            if client is None:
                self.hide_overlay()
                return
            if self.overlay is None:
                from overlay import StatusOverlay

                self.overlay = StatusOverlay()
            self.overlay.update(
                client, self.assist_status.display_text,
                self.overlay_corner.get(), self.overlay_size.get(),
            )
        except Exception as exc:
            self.release_overlay()
            self.overlay_enabled.set(False)
            self.append_log(f"Overlay disabled after an error: {exc}. Assistance remains available.")

    def hide_overlay(self):
        if self.overlay is not None:
            self.overlay.hide()

    def release_overlay(self):
        if self.overlay is not None:
            self.overlay.close()
            self.overlay = None

    def poll_events(self):
        while True:
            try:
                event = self.session.events.get_nowait()
            except Empty:
                break
            if event.kind == "log":
                self.append_log(str(event.payload))
                if self.current_mode == "record" and not self.session.stop_requested.is_set():
                    self.status_text.set("Recorder active · F6 to capture / F7 to stop")
            elif event.kind == "status" and isinstance(event.payload, AssistStatus):
                self.assist_status = event.payload
                if not self.session.stop_requested.is_set():
                    suffix = f" · Chain clicks: {event.payload.click_count}" if event.payload.phase == "Monitoring" else ""
                    self.status_text.set(event.payload.display_text + suffix)
            elif event.kind == "error":
                self.session_error = True
                self.append_log(f"Session error: {event.payload}")
            elif event.kind == "finished":
                self.session_finished = True

        if self.session_finished and not self.session.running and self.current_mode is not None:
            self.finish_session()

        if self.calibration_process is not None and self.calibration_process.poll() is not None:
            self.calibration_process = None
            self.refresh_profile_text()

        if self.closing:
            if not self.session.running:
                self.release_overlay()
                self.root.destroy()
                return
        else:
            self.update_overlay()

        self.root.after(UI_REFRESH_MS, self.poll_events)

    def close(self):
        if self.closing:
            return
        self.closing = True
        try:
            self.preferences().save()
        except (ValueError, TypeError, OSError):
            pass
        self.stop()
        self.release_overlay()


def run_control_panel(windows_api):
    root = tk.Tk()
    ControlPanel(root, windows_api)
    root.mainloop()
