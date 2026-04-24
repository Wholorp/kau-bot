import threading
import customtkinter as ctk


class SettingsTab(ctk.CTkFrame):
    def __init__(self, parent, config_manager, logger=None, **kwargs):
        super().__init__(parent, **kwargs)
        self.config_manager = config_manager
        self.logger = logger
        self._loaded = False
        self._build_ui()          # build widgets only — values loaded lazily

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        self.grid_rowconfigure(0, weight=1)
        scroll.grid_columnconfigure(0, weight=1)
        self._scroll = scroll

        row = 0

        # === Credentials ===
        row = self._section_title(scroll, "Credentials", row)

        row = self._text_field(scroll, "KAU Username", "_username", row)
        row = self._password_field(scroll, "KAU Password", "_password", row)
        row = self._password_field(scroll, "TOTP Secret Key", "_totp_secret", row)

        self._test_btn = ctk.CTkButton(
            scroll, text="Test Login", width=140,
            fg_color="#2255AA", hover_color="#3366BB",
            command=self._test_login,
        )
        self._test_btn.grid(row=row, column=0, padx=24, pady=8, sticky="w")
        row += 1

        # === Bot Settings ===
        row = self._section_title(scroll, "Bot Settings", row)

        row = self._slider_field(scroll, "Join Early (seconds)", "_join_early", row, 0, 300, 60)
        row = self._slider_field(scroll, "Check Interval (seconds)", "_check_interval", row, 5, 120, 30)

        row = self._switch_field(scroll, "Enable Camera", "_enable_camera", row)
        row = self._switch_field(scroll, "Enable Microphone", "_enable_mic", row)
        row = self._switch_field(scroll, "Headless Mode", "_headless", row)
        row = self._switch_field(scroll, "Auto-logout After Meeting", "_auto_logout", row)
        row = self._switch_field(scroll, "Screenshot on Join", "_screenshot", row)

        # === Email Notifications ===
        row = self._section_title(scroll, "Email Notifications", row)

        row = self._switch_field(scroll, "Enable Email Notifications", "_email_enabled", row)
        row = self._text_field(scroll, "SMTP Server", "_smtp_server", row, placeholder="smtp.gmail.com")
        row = self._text_field(scroll, "SMTP Port", "_smtp_port", row, placeholder="587")
        row = self._text_field(scroll, "Sender Email", "_sender_email", row)
        row = self._password_field(scroll, "App Password", "_app_password", row)
        row = self._text_field(scroll, "Receiver Email", "_receiver_email", row)

        # Save button
        ctk.CTkButton(
            scroll, text="Save Settings", height=44, font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#226633", hover_color="#338844", command=self._save,
        ).grid(row=row, column=0, padx=24, pady=20, sticky="ew")

    # ---- Builder helpers ----

    def _section_title(self, parent, text, row):
        frame = ctk.CTkFrame(parent, fg_color="#2A2A3E", corner_radius=8)
        frame.grid(row=row, column=0, sticky="ew", padx=16, pady=(16, 4))
        ctk.CTkLabel(frame, text=text, font=ctk.CTkFont(size=14, weight="bold"),
                     text_color="#AAAAFF").pack(anchor="w", padx=12, pady=8)
        return row + 1

    def _text_field(self, parent, label, attr, row, placeholder=""):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", padx=24, pady=4)
        frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(frame, text=label, width=200, anchor="w").grid(row=0, column=0, sticky="w")
        entry = ctk.CTkEntry(frame, placeholder_text=placeholder)
        entry.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        setattr(self, attr, entry)
        return row + 1

    def _password_field(self, parent, label, attr, row):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", padx=24, pady=4)
        frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(frame, text=label, width=200, anchor="w").grid(row=0, column=0, sticky="w")
        entry = ctk.CTkEntry(frame, show="●")
        entry.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        setattr(self, attr, entry)

        def toggle_show():
            if entry.cget("show") == "●":
                entry.configure(show="")
                show_btn.configure(text="Hide")
            else:
                entry.configure(show="●")
                show_btn.configure(text="Show")

        show_btn = ctk.CTkButton(frame, text="Show", width=55, height=28,
                                 fg_color="#444444", hover_color="#555555",
                                 command=toggle_show)
        show_btn.grid(row=0, column=2, padx=(4, 0))
        return row + 1

    def _switch_field(self, parent, label, attr, row):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", padx=24, pady=4)
        frame.grid_columnconfigure(0, weight=1)
        var = ctk.BooleanVar()
        switch = ctk.CTkSwitch(frame, text=label, variable=var)
        switch.grid(row=0, column=0, sticky="w")
        setattr(self, attr, var)
        return row + 1

    def _slider_field(self, parent, label, attr, row, from_, to, default):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=0, sticky="ew", padx=24, pady=4)
        frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(frame, text=label, width=200, anchor="w").grid(row=0, column=0, sticky="w")

        var = ctk.IntVar(value=default)
        slider = ctk.CTkSlider(frame, from_=from_, to=to, variable=var,
                                number_of_steps=int(to - from_))
        slider.grid(row=0, column=1, sticky="ew", padx=(8, 8))

        val_label = ctk.CTkLabel(frame, textvariable=var, width=40, anchor="e")
        val_label.grid(row=0, column=2, sticky="e")
        setattr(self, attr, var)
        return row + 1

    # ---- Load / Save ----

    def reload_if_needed(self):
        """Called by app.py when user switches to Settings tab."""
        if not self._loaded:
            self._load_values()
            self._loaded = True

    def _load_values(self):
        config = self.config_manager.get_config()
        creds = config.get("credentials", {})
        bot = config.get("bot_settings", {})
        email = config.get("email_notifications", {})

        self._set_entry(self._username, creds.get("username", ""))
        self._set_entry(self._password, creds.get("password", ""))
        self._set_entry(self._totp_secret, creds.get("totp_secret", ""))

        self._join_early.set(bot.get("join_early_seconds", 60))
        self._check_interval.set(bot.get("check_interval_seconds", 30))
        self._enable_camera.set(bot.get("enable_camera", False))
        self._enable_mic.set(bot.get("enable_microphone", False))
        self._headless.set(bot.get("headless_mode", False))
        self._auto_logout.set(bot.get("auto_logout", True))
        self._screenshot.set(bot.get("screenshot_on_join", True))

        self._email_enabled.set(email.get("enabled", False))
        self._set_entry(self._smtp_server, email.get("smtp_server", "smtp.gmail.com"))
        self._set_entry(self._smtp_port, str(email.get("smtp_port", 587)))
        self._set_entry(self._sender_email, email.get("sender_email", ""))
        self._set_entry(self._app_password, email.get("app_password", ""))
        self._set_entry(self._receiver_email, email.get("receiver_email", ""))

    def _set_entry(self, entry: ctk.CTkEntry, value: str):
        entry.delete(0, "end")
        entry.insert(0, value)

    def _save(self):
        config = self.config_manager.get_config()

        config["credentials"] = {
            "username": self._username.get().strip(),
            "password": self._password.get(),
            "totp_secret": self._totp_secret.get().strip(),
        }
        config["bot_settings"] = {
            "join_early_seconds": self._join_early.get(),
            "check_interval_seconds": self._check_interval.get(),
            "enable_camera": self._enable_camera.get(),
            "enable_microphone": self._enable_mic.get(),
            "headless_mode": self._headless.get(),
            "auto_logout": self._auto_logout.get(),
            "screenshot_on_join": self._screenshot.get(),
        }
        try:
            port = int(self._smtp_port.get().strip() or "587")
        except ValueError:
            port = 587
        config["email_notifications"] = {
            "enabled": self._email_enabled.get(),
            "smtp_server": self._smtp_server.get().strip(),
            "smtp_port": port,
            "sender_email": self._sender_email.get().strip(),
            "app_password": self._app_password.get(),
            "receiver_email": self._receiver_email.get().strip(),
        }

        self.config_manager.save_config(config)

        if self.logger:
            self.logger("Settings saved successfully", "SUCCESS")

        popup = ctk.CTkToplevel(self)
        popup.title("Saved")
        popup.geometry("280x100")
        popup.grab_set()
        ctk.CTkLabel(popup, text="Settings saved!", font=ctk.CTkFont(size=14)).pack(pady=20)
        ctk.CTkButton(popup, text="OK", command=popup.destroy).pack()

    def _test_login(self):
        self._test_btn.configure(text="Testing...", state="disabled")

        username = self._username.get().strip()
        password = self._password.get()
        totp_secret = self._totp_secret.get().strip()
        headless = self._headless.get()

        def run_test():
            result = {"success": False, "message": ""}
            driver = None
            try:
                from bot.driver import get_driver
                from bot.login import login

                driver = get_driver(headless=headless)

                def capture_log(msg, level):
                    if self.logger:
                        self.logger(msg, level)

                ok = login(driver, username, password, totp_secret, logger=capture_log)
                if ok:
                    result["success"] = True
                    result["message"] = "Login test successful!"
                else:
                    result["message"] = "Login failed — check credentials."
            except Exception as e:
                result["message"] = f"Error: {e}"
            finally:
                if driver:
                    try:
                        driver.quit()
                    except Exception:
                        pass

            self.after(0, lambda: self._show_test_result(result))

        threading.Thread(target=run_test, daemon=True).start()

    def _show_test_result(self, result: dict):
        self._test_btn.configure(text="Test Login", state="normal")

        popup = ctk.CTkToplevel(self)
        popup.title("Login Test Result")
        popup.geometry("360x140")
        popup.grab_set()

        color = "#44FF88" if result["success"] else "#FF4444"
        ctk.CTkLabel(
            popup, text=result["message"], text_color=color,
            font=ctk.CTkFont(size=14), wraplength=320,
        ).pack(pady=30, padx=20)
        ctk.CTkButton(popup, text="OK", command=popup.destroy).pack(pady=5)
