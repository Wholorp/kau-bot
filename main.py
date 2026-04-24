"""
KAU Meeting Bot — Entry Point
"""

import json
import os
import sys

import customtkinter as ctk

from bot.scheduler import MeetingScheduler
from ui.app import KAUBotApp


CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

DEFAULT_CONFIG = {
    "credentials": {
        "username": "",
        "password": "",
        "totp_secret": "",
    },
    "bot_settings": {
        "join_early_seconds": 60,
        "check_interval_seconds": 30,
        "enable_camera": False,
        "enable_microphone": False,
        "headless_mode": False,
        "auto_logout": True,
        "screenshot_on_join": True,
    },
    "email_notifications": {
        "enabled": False,
        "smtp_server": "smtp.gmail.com",
        "smtp_port": 587,
        "sender_email": "",
        "app_password": "",
        "receiver_email": "",
    },
    "meetings": [],
}


class ConfigManager:
    """Thread-safe config reader/writer with mtime-based caching."""

    def __init__(self, path: str):
        self.path = path
        self._config = None
        self._last_mtime = 0
        self._ensure_config()

    def _ensure_config(self):
        if not os.path.exists(self.path):
            self._config = dict(DEFAULT_CONFIG)
            self._write()
        else:
            self._read()

    def _read(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self._config = json.load(f)
            self._last_mtime = os.path.getmtime(self.path)
            # Merge any missing keys from default
            for key, value in DEFAULT_CONFIG.items():
                if key not in self._config:
                    self._config[key] = value
        except Exception as e:
            print(f"[Config] Failed to read config: {e} — using defaults")
            self._config = dict(DEFAULT_CONFIG)

    def _write(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
            self._last_mtime = os.path.getmtime(self.path)
        except Exception as e:
            print(f"[Config] Failed to write config: {e}")

    def get_config(self) -> dict:
        # Only re-read from disk if the file was modified externally
        try:
            mtime = os.path.getmtime(self.path)
        except OSError:
            mtime = 0
        if mtime != self._last_mtime:
            self._read()
        return self._config

    def save_config(self, config: dict):
        self._config = config
        self._write()


def main():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    config_manager = ConfigManager(CONFIG_PATH)
    scheduler = MeetingScheduler(config_provider=config_manager.get_config)

    app = KAUBotApp(config_manager=config_manager, scheduler=scheduler)
    app.mainloop()


if __name__ == "__main__":
    main()
