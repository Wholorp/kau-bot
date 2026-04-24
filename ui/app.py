import customtkinter as ctk

from ui.dashboard import DashboardTab
from ui.meetings import MeetingsTab
from ui.settings import SettingsTab
from ui.logs import LogsTab


class KAUBotApp(ctk.CTk):
    def __init__(self, config_manager, scheduler):
        super().__init__()
        self.config_manager = config_manager
        self.scheduler = scheduler

        self.title("بوت الحضور التلقائي")
        self.geometry("1050x720")
        self.minsize(900, 650)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self._build_ui()
        self._poll_status()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Tab names map Arabic → internal key
        self._tab_keys = {
            "الرئيسية": "dashboard",
            "الاجتماعات": "meetings",
            "الإعدادات": "settings",
            "السجلات":   "logs",
        }

        self._tabs = ctk.CTkTabview(
            self, corner_radius=10,
            command=self._on_tab_change,
        )
        self._tabs.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        for tab_name in self._tab_keys:
            self._tabs.add(tab_name)
            self._tabs.tab(tab_name).grid_columnconfigure(0, weight=1)
            self._tabs.tab(tab_name).grid_rowconfigure(0, weight=1)

        # Logs (built first — logger needed by other tabs)
        self._logs_tab = LogsTab(self._tabs.tab("السجلات"))
        self._logs_tab.grid(row=0, column=0, sticky="nsew")

        self.scheduler.logger = self._log

        # Dashboard
        self._dashboard_tab = DashboardTab(
            self._tabs.tab("الرئيسية"),
            on_start_stop=self._on_start_stop,
            scheduler=self.scheduler,
        )
        self._dashboard_tab.grid(row=0, column=0, sticky="nsew")

        # Meetings — built but list loaded lazily on first visit
        self._meetings_tab = MeetingsTab(
            self._tabs.tab("الاجتماعات"),
            config_manager=self.config_manager,
        )
        self._meetings_tab.grid(row=0, column=0, sticky="nsew")

        # Settings — values loaded lazily on first visit
        self._settings_tab = SettingsTab(
            self._tabs.tab("الإعدادات"),
            config_manager=self.config_manager,
            logger=self._log,
        )
        self._settings_tab.grid(row=0, column=0, sticky="nsew")

        self._log("بوت الحضور التلقائي — جاهز", "SUCCESS")
        self._log("أدخل بياناتك في تبويب الإعدادات ثم اضغط تشغيل البوت", "INFO")

    def _on_tab_change(self):
        """Called when user switches tabs — trigger lazy refresh after animation."""
        tab = self._tabs.get()
        if tab == "الاجتماعات":
            # Defer list rebuild until AFTER the tab switch animation finishes
            self.after(50, self._meetings_tab.refresh_if_dirty)
        elif tab == "الإعدادات":
            self.after(50, self._settings_tab.reload_if_needed)

    def _log(self, message: str, level: str = "INFO"):
        self._logs_tab.append_log(message, level)

    def _on_start_stop(self, running: bool):
        if running:
            self.scheduler.start()
            self._log("Bot started — monitoring schedule", "SUCCESS")
        else:
            self.scheduler.stop()
            self._log("Bot stopped", "INFO")

    def _poll_status(self):
        """Sync dashboard status every 1s — skips redraw if status unchanged."""
        try:
            self._dashboard_tab.update_status(self.scheduler.get_status())
        except Exception:
            pass
        self.after(1000, self._poll_status)
