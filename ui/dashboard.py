import threading
import customtkinter as ctk
import datetime
import pytz


RIYADH_TZ = pytz.timezone("Asia/Riyadh")

STATUS_COLORS = {
    "RUNNING":    "#44FF88",
    "STOPPED":    "#FF4444",
    "IN MEETING": "#FFD700",
}
STATUS_BG = {
    "RUNNING":    "#1A3A2A",
    "STOPPED":    "#3A1A1A",
    "IN MEETING": "#3A3A1A",
}
STATUS_SUBS = {
    "RUNNING":    "يراقب الجدول الزمني...",
    "STOPPED":    "البوت متوقف",
    "IN MEETING": "يحضر جلسة الآن",
}


class DashboardTab(ctk.CTkFrame):
    def __init__(self, parent, on_start_stop, scheduler, **kwargs):
        super().__init__(parent, **kwargs)
        self.on_start_stop = on_start_stop
        self.scheduler = scheduler
        self._bot_running = False

        # Cache to avoid unnecessary widget redraws
        self._last_status = None
        self._last_name = None
        self._last_time_str = None
        self._last_countdown = None

        # Next-meeting cache updated every 15s in background
        self._next_meeting = None
        self._next_seconds_at = None   # seconds until meeting at time of calculation
        self._next_calc_ts = 0.0       # time.monotonic() when we last calculated

        self._build_ui()
        self._refresh_next_meeting()   # first background fetch
        self._tick()                   # start 1-second ticker

    # ── Build UI ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        title_frame = ctk.CTkFrame(self, fg_color="transparent")
        title_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 10))
        ctk.CTkLabel(
            title_frame,
            text="🤖  بوت الحضور التلقائي",
            font=ctk.CTkFont(size=26, weight="bold"),
        ).pack(side="left")

        # Status card
        self._status_card = ctk.CTkFrame(self, corner_radius=16, fg_color="#3A1A1A")
        self._status_card.grid(row=1, column=0, sticky="ew", padx=20, pady=10)
        self._status_card.grid_columnconfigure(0, weight=1)

        self._status_label = ctk.CTkLabel(
            self._status_card,
            text="● متوقف",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#FF4444",
        )
        self._status_label.grid(row=0, column=0, pady=(16, 4))

        self._status_sub = ctk.CTkLabel(
            self._status_card,
            text="البوت متوقف",
            font=ctk.CTkFont(size=13),
            text_color="#AAAAAA",
        )
        self._status_sub.grid(row=1, column=0, pady=(0, 16))

        # Next meeting card
        self._meeting_card = ctk.CTkFrame(self, corner_radius=16, fg_color="#1A1A2E")
        self._meeting_card.grid(row=2, column=0, sticky="ew", padx=20, pady=10)
        self._meeting_card.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            self._meeting_card,
            text="الاجتماع القادم",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#AAAAAA",
        ).grid(row=0, column=0, columnspan=2, padx=16, pady=(12, 4), sticky="w")

        self._meeting_name_label = ctk.CTkLabel(
            self._meeting_card,
            text="—",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        self._meeting_name_label.grid(row=1, column=0, padx=16, pady=4, sticky="w")

        self._meeting_time_label = ctk.CTkLabel(
            self._meeting_card,
            text="",
            font=ctk.CTkFont(size=13),
            text_color="#AAAAAA",
        )
        self._meeting_time_label.grid(row=2, column=0, padx=16, pady=(0, 4), sticky="w")

        self._countdown_label = ctk.CTkLabel(
            self._meeting_card,
            text="",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color="#44AAFF",
        )
        self._countdown_label.grid(row=1, column=1, rowspan=2, padx=16, pady=8, sticky="e")

        # Start/Stop button
        self._btn = ctk.CTkButton(
            self,
            text="▶  تشغيل البوت",
            font=ctk.CTkFont(size=16, weight="bold"),
            height=50,
            corner_radius=12,
            fg_color="#226633",
            hover_color="#338844",
            command=self._toggle_bot,
        )
        self._btn.grid(row=3, column=0, padx=60, pady=20, sticky="ew")

    # ── Status update (only redraws changed widgets) ─────────────────────────

    def update_status(self, status: str):
        if status == self._last_status:
            return
        self._last_status = status

        color = STATUS_COLORS.get(status, "#FFFFFF")
        bg    = STATUS_BG.get(status, "#1A1A1A")
        sub   = STATUS_SUBS.get(status, "")

        status_ar = {"RUNNING": "يعمل", "STOPPED": "متوقف", "IN MEETING": "في جلسة"}.get(status, status)

        self._status_card.configure(fg_color=bg)
        self._status_label.configure(text=f"● {status_ar}", text_color=color)
        self._status_sub.configure(text=sub)

        if status == "STOPPED":
            self._bot_running = False
            self._btn.configure(text="▶  تشغيل البوت", fg_color="#226633", hover_color="#338844")
        else:
            self._bot_running = True
            self._btn.configure(text="■  إيقاف البوت", fg_color="#662222", hover_color="#883333")

    def _toggle_bot(self):
        self._bot_running = not self._bot_running
        if self._bot_running:
            self._last_status = None   # force redraw
            self.update_status("RUNNING")
        else:
            self._last_status = None
            self.update_status("STOPPED")
        self.on_start_stop(self._bot_running)

    # ── Next-meeting background refresh (every 15 seconds) ───────────────────

    def _refresh_next_meeting(self):
        """Run in background thread — recalculate next meeting every 15s."""
        import time as _time

        def _worker():
            try:
                meeting, seconds = self.scheduler.get_next_meeting()
                self._next_meeting = meeting
                self._next_seconds_at = seconds
                self._next_calc_ts = _time.monotonic()
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()
        # Schedule next refresh in 15 seconds
        self.after(15000, self._refresh_next_meeting)

    # ── 1-second tick — only updates labels if value changed ─────────────────

    def _tick(self):
        import time as _time

        meeting = self._next_meeting
        secs_at = self._next_seconds_at
        calc_ts = self._next_calc_ts

        if meeting and secs_at is not None and calc_ts > 0:
            elapsed = _time.monotonic() - calc_ts
            remaining = int(secs_at - elapsed)

            if remaining >= 0:
                name = meeting.get("name", "")
                day  = meeting.get("day", "")
                t    = meeting.get("time", "")
                hrs  = remaining // 3600
                mins = (remaining % 3600) // 60
                secs = remaining % 60
                countdown = f"{hrs:02d}:{mins:02d}:{secs:02d}"

                # Only call configure() if value changed
                if name != self._last_name:
                    self._meeting_name_label.configure(text=name)
                    self._last_name = name
                time_str = f"{day}  ·  {t}"
                if time_str != self._last_time_str:
                    self._meeting_time_label.configure(text=time_str)
                    self._last_time_str = time_str
                if countdown != self._last_countdown:
                    self._countdown_label.configure(text=countdown)
                    self._last_countdown = countdown
            else:
                # Meeting passed — trigger refresh now
                self._next_meeting = None
                self._refresh_next_meeting()
        else:
            if self._last_name != "":
                self._meeting_name_label.configure(text="لا توجد اجتماعات مجدولة")
                self._meeting_time_label.configure(text="")
                self._countdown_label.configure(text="")
                self._last_name = ""
                self._last_time_str = ""
                self._last_countdown = ""

        self.after(1000, self._tick)
