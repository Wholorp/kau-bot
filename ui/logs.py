import tkinter as tk
import customtkinter as ctk
import datetime
import os


LEVEL_COLORS = {
    "INFO": "#FFFFFF",
    "WARNING": "#FFD700",
    "ERROR": "#FF4444",
    "SUCCESS": "#44FF88",
    "DEBUG": "#AAAAAA",
}


class LogsTab(ctk.CTkFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self._log_entries = []
        self._build_ui()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Toolbar
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 0))

        ctk.CTkLabel(toolbar, text="Log Viewer", font=ctk.CTkFont(size=16, weight="bold")).pack(
            side="left", padx=5
        )

        ctk.CTkButton(
            toolbar, text="Clear Logs", width=100, command=self.clear_logs,
            fg_color="#555555", hover_color="#666666"
        ).pack(side="right", padx=5)

        ctk.CTkButton(
            toolbar, text="Export Logs", width=110, command=self.export_logs,
            fg_color="#2255AA", hover_color="#3366BB"
        ).pack(side="right", padx=5)

        # Log text area
        self._text = tk.Text(
            self,
            bg="#1A1A2E",
            fg="#FFFFFF",
            font=("Courier New", 12),
            wrap="word",
            state="disabled",
            relief="flat",
            bd=0,
            padx=10,
            pady=10,
        )
        self._text.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)

        scrollbar = ctk.CTkScrollbar(self, command=self._text.yview)
        scrollbar.grid(row=1, column=1, sticky="ns", pady=10)
        self._text.configure(yscrollcommand=scrollbar.set)

        # Tag colors
        for level, color in LEVEL_COLORS.items():
            self._text.tag_config(level, foreground=color)

    def append_log(self, message: str, level: str = "INFO"):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        entry = f"[{ts}] [{level}] {message}\n"
        self._log_entries.append(entry)

        self._text.configure(state="normal")
        self._text.insert("end", entry, level)
        self._text.configure(state="disabled")
        self._text.see("end")

    def clear_logs(self):
        self._log_entries.clear()
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")

    def export_logs(self):
        if not self._log_entries:
            return

        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(desktop, f"kau_bot_logs_{ts}.txt")

        try:
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(self._log_entries)

            # Show success popup
            popup = ctk.CTkToplevel(self)
            popup.title("Export Successful")
            popup.geometry("350x120")
            popup.grab_set()
            ctk.CTkLabel(popup, text=f"Logs exported to:\n{path}", wraplength=320).pack(
                pady=20, padx=20
            )
            ctk.CTkButton(popup, text="OK", command=popup.destroy).pack(pady=5)
        except Exception as e:
            popup = ctk.CTkToplevel(self)
            popup.title("Export Failed")
            popup.geometry("350x120")
            popup.grab_set()
            ctk.CTkLabel(popup, text=f"Failed to export:\n{e}", wraplength=320).pack(pady=20, padx=20)
            ctk.CTkButton(popup, text="OK", command=popup.destroy).pack(pady=5)
