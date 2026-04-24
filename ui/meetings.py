import tkinter as tk
import customtkinter as ctk
import uuid


DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


class MeetingFormPopup(ctk.CTkToplevel):
    """Popup form for adding / editing a meeting."""

    def __init__(self, parent, on_save, meeting: dict = None, **kwargs):
        super().__init__(parent, **kwargs)
        self.on_save = on_save
        self.meeting = meeting or {}
        self.title("Edit Meeting" if meeting else "Add Meeting")
        self.geometry("460x440")
        self.resizable(False, False)
        self.grab_set()
        self._build_form()

    def _build_form(self):
        self.grid_columnconfigure(1, weight=1)
        pad = {"padx": 16, "pady": 8}

        ctk.CTkLabel(self, text="Meeting Name").grid(row=0, column=0, sticky="w", **pad)
        self._name = ctk.CTkEntry(self, width=260)
        self._name.insert(0, self.meeting.get("name", ""))
        self._name.grid(row=0, column=1, sticky="ew", **pad)

        ctk.CTkLabel(self, text="Day").grid(row=1, column=0, sticky="w", **pad)
        self._day = ctk.CTkComboBox(self, values=DAYS, width=260)
        day_val = self.meeting.get("day", "Sunday")
        if day_val in DAYS:
            self._day.set(day_val)
        self._day.grid(row=1, column=1, sticky="ew", **pad)

        ctk.CTkLabel(self, text="Time (HH:MM)").grid(row=2, column=0, sticky="w", **pad)
        self._time = ctk.CTkEntry(self, width=260, placeholder_text="08:00")
        self._time.insert(0, self.meeting.get("time", ""))
        self._time.grid(row=2, column=1, sticky="ew", **pad)

        ctk.CTkLabel(self, text="Duration (minutes)").grid(row=3, column=0, sticky="w", **pad)
        self._duration = ctk.CTkEntry(self, width=260, placeholder_text="60")
        self._duration.insert(0, str(self.meeting.get("duration_minutes", 60)))
        self._duration.grid(row=3, column=1, sticky="ew", **pad)

        ctk.CTkLabel(self, text="Join URL").grid(row=4, column=0, sticky="w", **pad)
        self._url = ctk.CTkEntry(self, width=260, placeholder_text="https://...")
        self._url.insert(0, self.meeting.get("join_url", ""))
        self._url.grid(row=4, column=1, sticky="ew", **pad)

        ctk.CTkLabel(self, text="Enabled").grid(row=5, column=0, sticky="w", **pad)
        self._enabled_var = ctk.BooleanVar(value=self.meeting.get("enabled", True))
        self._enabled_switch = ctk.CTkSwitch(self, variable=self._enabled_var, text="")
        self._enabled_switch.grid(row=5, column=1, sticky="w", **pad)

        # Error label
        self._error_label = ctk.CTkLabel(self, text="", text_color="#FF4444", wraplength=380)
        self._error_label.grid(row=6, column=0, columnspan=2, pady=4)

        # Buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=7, column=0, columnspan=2, pady=12)
        ctk.CTkButton(btn_frame, text="Save", width=120, command=self._save).pack(side="left", padx=8)
        ctk.CTkButton(
            btn_frame, text="Cancel", width=120, command=self.destroy,
            fg_color="#555555", hover_color="#666666"
        ).pack(side="left", padx=8)

    def _save(self):
        name = self._name.get().strip()
        day = self._day.get()
        time_str = self._time.get().strip()
        duration = self._duration.get().strip()
        url = self._url.get().strip()
        enabled = self._enabled_var.get()

        if not name:
            self._error_label.configure(text="Meeting name is required")
            return
        if not time_str or len(time_str) != 5 or time_str[2] != ":":
            self._error_label.configure(text="Time must be in HH:MM format")
            return
        try:
            int(duration)
        except ValueError:
            self._error_label.configure(text="Duration must be a number")
            return
        if not url.startswith("http"):
            self._error_label.configure(text="Join URL must start with http(s)://")
            return

        meeting = {
            "id": self.meeting.get("id", str(uuid.uuid4())),
            "name": name,
            "day": day,
            "time": time_str,
            "duration_minutes": int(duration),
            "join_url": url,
            "enabled": enabled,
        }
        self.on_save(meeting)
        self.destroy()


class MeetingsTab(ctk.CTkFrame):
    def __init__(self, parent, config_manager, **kwargs):
        super().__init__(parent, **kwargs)
        self.config_manager = config_manager
        self._rows = []
        self._dirty = True          # list needs a rebuild
        self._build_ui()            # build skeleton only — no data yet

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Toolbar
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 0))
        ctk.CTkLabel(toolbar, text="Meetings", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left", padx=5)
        ctk.CTkButton(
            toolbar, text="+ Add Meeting", width=130, command=self._open_add_form,
            fg_color="#226633", hover_color="#338844"
        ).pack(side="right", padx=5)

        # Header row
        header = ctk.CTkFrame(self, fg_color="#2A2A3E", corner_radius=8)
        header.grid(row=1, column=0, sticky="ew", padx=10, pady=(8, 0))
        header.grid_columnconfigure((0, 1, 2, 3, 4, 5, 6), weight=1)
        for i, col in enumerate(["Name", "Day", "Time", "Duration", "URL", "Enabled", "Actions"]):
            ctk.CTkLabel(
                header, text=col, font=ctk.CTkFont(size=12, weight="bold"), text_color="#AAAAAA"
            ).grid(row=0, column=i, padx=8, pady=8, sticky="w")

        # Scrollable list
        self._scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self._scroll.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._scroll.grid_columnconfigure((0, 1, 2, 3, 4, 5, 6), weight=1)
        self.grid_rowconfigure(2, weight=1)

    def refresh_if_dirty(self):
        """Called by app.py when user switches to this tab."""
        if self._dirty:
            self._refresh_list()
            self._dirty = False

    def _refresh_list(self):
        # Clear existing rows
        for widgets in self._rows:
            for w in widgets:
                w.destroy()
        self._rows.clear()

        config = self.config_manager.get_config()
        meetings = config.get("meetings", [])

        for idx, meeting in enumerate(meetings):
            row_bg = "#1A1A2E" if idx % 2 == 0 else "#1E1E33"
            row_frame = ctk.CTkFrame(self._scroll, fg_color=row_bg, corner_radius=6)
            row_frame.grid(row=idx, column=0, columnspan=7, sticky="ew", pady=2, padx=2)
            row_frame.grid_columnconfigure((0, 1, 2, 3, 4, 5, 6), weight=1)

            row_widgets = [row_frame]

            # Name
            lbl_name = ctk.CTkLabel(row_frame, text=meeting.get("name", ""), anchor="w")
            lbl_name.grid(row=0, column=0, padx=8, pady=6, sticky="w")
            row_widgets.append(lbl_name)

            # Day
            lbl_day = ctk.CTkLabel(row_frame, text=meeting.get("day", ""), anchor="w")
            lbl_day.grid(row=0, column=1, padx=8, pady=6, sticky="w")
            row_widgets.append(lbl_day)

            # Time
            lbl_time = ctk.CTkLabel(row_frame, text=meeting.get("time", ""), anchor="w")
            lbl_time.grid(row=0, column=2, padx=8, pady=6, sticky="w")
            row_widgets.append(lbl_time)

            # Duration
            lbl_dur = ctk.CTkLabel(row_frame, text=f"{meeting.get('duration_minutes', 60)} min", anchor="w")
            lbl_dur.grid(row=0, column=3, padx=8, pady=6, sticky="w")
            row_widgets.append(lbl_dur)

            # URL (truncated)
            url = meeting.get("join_url", "")
            short_url = url[:30] + "..." if len(url) > 30 else url
            lbl_url = ctk.CTkLabel(row_frame, text=short_url, anchor="w", text_color="#4488FF")
            lbl_url.grid(row=0, column=4, padx=8, pady=6, sticky="w")
            row_widgets.append(lbl_url)

            # Enabled badge
            enabled = meeting.get("enabled", True)
            badge_color = "#44FF88" if enabled else "#FF4444"
            badge_text = "Yes" if enabled else "No"
            lbl_en = ctk.CTkLabel(row_frame, text=badge_text, text_color=badge_color, anchor="w")
            lbl_en.grid(row=0, column=5, padx=8, pady=6, sticky="w")
            row_widgets.append(lbl_en)

            # Actions
            actions_frame = ctk.CTkFrame(row_frame, fg_color="transparent")
            actions_frame.grid(row=0, column=6, padx=4, pady=4, sticky="e")

            mid = meeting.get("id", str(idx))

            edit_btn = ctk.CTkButton(
                actions_frame, text="Edit", width=60, height=28,
                fg_color="#2255AA", hover_color="#3366BB",
                command=lambda m=meeting: self._open_edit_form(m),
            )
            edit_btn.pack(side="left", padx=3)

            del_btn = ctk.CTkButton(
                actions_frame, text="Delete", width=65, height=28,
                fg_color="#662222", hover_color="#883333",
                command=lambda mid=mid: self._delete_meeting(mid),
            )
            del_btn.pack(side="left", padx=3)

            row_widgets.extend([actions_frame, edit_btn, del_btn])
            self._rows.append(row_widgets)

    def _open_add_form(self):
        MeetingFormPopup(self, on_save=self._add_meeting)

    def _open_edit_form(self, meeting: dict):
        MeetingFormPopup(self, on_save=self._update_meeting, meeting=meeting)

    def _add_meeting(self, meeting: dict):
        config = self.config_manager.get_config()
        config.setdefault("meetings", []).append(meeting)
        self.config_manager.save_config(config)
        self._refresh_list()

    def _update_meeting(self, updated: dict):
        config = self.config_manager.get_config()
        meetings = config.get("meetings", [])
        for i, m in enumerate(meetings):
            if m.get("id") == updated.get("id"):
                meetings[i] = updated
                break
        config["meetings"] = meetings
        self.config_manager.save_config(config)
        self._refresh_list()

    def _delete_meeting(self, meeting_id: str):
        popup = ctk.CTkToplevel(self)
        popup.title("Confirm Delete")
        popup.geometry("320x130")
        popup.grab_set()
        ctk.CTkLabel(popup, text="Delete this meeting?", font=ctk.CTkFont(size=14)).pack(pady=20)
        btn_frame = ctk.CTkFrame(popup, fg_color="transparent")
        btn_frame.pack()

        def confirm():
            config = self.config_manager.get_config()
            config["meetings"] = [m for m in config.get("meetings", []) if m.get("id") != meeting_id]
            self.config_manager.save_config(config)
            self._refresh_list()
            popup.destroy()

        ctk.CTkButton(btn_frame, text="Delete", fg_color="#662222", hover_color="#883333",
                      command=confirm).pack(side="left", padx=8)
        ctk.CTkButton(btn_frame, text="Cancel", fg_color="#555555", hover_color="#666666",
                      command=popup.destroy).pack(side="left", padx=8)
