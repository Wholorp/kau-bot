import time
import threading
import datetime
import pytz

from bot.driver import get_driver
from bot.meeting import join_and_attend_meeting
from bot.notifications import send_email_notification


RIYADH_TZ = pytz.timezone("Asia/Riyadh")

# Day name → weekday number (Monday=0)
DAY_MAP = {
    "sunday": 6,
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
}


class MeetingScheduler:
    """Background thread that monitors schedule and joins meetings."""

    def __init__(self, config_provider, logger=None):
        """
        config_provider: callable that returns the latest config dict.
        logger: callable(message, level) for UI log output.
        """
        self.config_provider = config_provider
        self.logger = logger
        self._stop_event = threading.Event()
        self._in_meeting = threading.Event()
        self._thread = None
        self._meeting_thread = None
        self._driver = None
        self._status = "STOPPED"
        self._status_lock = threading.Lock()

    def _log(self, message: str, level: str = "INFO"):
        if self.logger:
            self.logger(message, level)
        else:
            print(f"[{level}] {message}")

    def set_status(self, status: str):
        with self._status_lock:
            self._status = status

    def get_status(self) -> str:
        with self._status_lock:
            return self._status

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self.set_status("RUNNING")
        self._log("Scheduler started", "SUCCESS")

    def stop(self):
        self._stop_event.set()
        if self._in_meeting.is_set():
            self._log("Stopping bot — will leave current meeting", "WARNING")
        self.set_status("STOPPED")
        self._log("Scheduler stopped", "INFO")
        if self._driver:
            try:
                self._driver.quit()
            except Exception:
                pass
            self._driver = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def get_next_meeting(self) -> tuple:
        """Return (meeting_dict, seconds_until) for the next scheduled meeting."""
        config = self.config_provider()
        meetings = config.get("meetings", [])
        bot_settings = config.get("bot_settings", {})
        join_early = bot_settings.get("join_early_seconds", 60)

        now = datetime.datetime.now(RIYADH_TZ)
        current_weekday = now.weekday()  # Monday=0
        current_time = now.time()

        best_meeting = None
        best_seconds = float("inf")

        for meeting in meetings:
            if not meeting.get("enabled", True):
                continue

            day_name = meeting.get("day", "").lower()
            day_num = DAY_MAP.get(day_name)
            if day_num is None:
                continue

            time_str = meeting.get("time", "00:00")
            try:
                meeting_time = datetime.datetime.strptime(time_str, "%H:%M").time()
            except ValueError:
                continue

            # Calculate days until next occurrence
            days_ahead = (day_num - current_weekday) % 7
            if days_ahead == 0:
                meeting_dt_today = datetime.datetime.combine(now.date(), meeting_time)
                meeting_dt_today = RIYADH_TZ.localize(meeting_dt_today)
                join_time = meeting_dt_today - datetime.timedelta(seconds=join_early)
                if now < join_time:
                    days_ahead = 0
                else:
                    days_ahead = 7

            next_date = now.date() + datetime.timedelta(days=days_ahead)
            meeting_dt = datetime.datetime.combine(next_date, meeting_time)
            meeting_dt = RIYADH_TZ.localize(meeting_dt)
            join_dt = meeting_dt - datetime.timedelta(seconds=join_early)
            seconds_until = (join_dt - now).total_seconds()

            if 0 <= seconds_until < best_seconds:
                best_seconds = seconds_until
                best_meeting = meeting

        if best_meeting:
            return best_meeting, int(best_seconds)
        return None, None

    def _run_loop(self):
        config = self.config_provider()
        interval = config.get("bot_settings", {}).get("check_interval_seconds", 30)

        self._log(f"Scheduler loop started (check every {interval}s)", "INFO")

        while not self._stop_event.is_set():
            try:
                config = self.config_provider()
                interval = config.get("bot_settings", {}).get("check_interval_seconds", 30)
                meetings = config.get("meetings", [])
                bot_settings = config.get("bot_settings", {})
                join_early = bot_settings.get("join_early_seconds", 60)
                headless = bot_settings.get("headless_mode", False)

                now = datetime.datetime.now(RIYADH_TZ)
                current_weekday = now.weekday()

                for meeting in meetings:
                    if not meeting.get("enabled", True):
                        continue
                    if self._in_meeting.is_set():
                        break

                    day_name = meeting.get("day", "").lower()
                    day_num = DAY_MAP.get(day_name)
                    if day_num is None:
                        continue

                    time_str = meeting.get("time", "00:00")
                    try:
                        meeting_time = datetime.datetime.strptime(time_str, "%H:%M").time()
                    except ValueError:
                        continue

                    if day_num != current_weekday:
                        continue

                    # Check if it's time to join (within join_early window)
                    meeting_dt = RIYADH_TZ.localize(
                        datetime.datetime.combine(now.date(), meeting_time)
                    )
                    join_dt = meeting_dt - datetime.timedelta(seconds=join_early)
                    end_join_window = meeting_dt + datetime.timedelta(minutes=5)

                    if join_dt <= now <= end_join_window:
                        self._log(
                            f"Time to join meeting: {meeting.get('name', 'Unknown')}",
                            "SUCCESS",
                        )
                        self._start_meeting_thread(meeting, config, headless)
                        break

            except Exception as e:
                self._log(f"Scheduler loop error: {e}", "ERROR")
                send_email_notification(
                    self.config_provider(),
                    "Scheduler Error",
                    f"KAU Meeting Bot encountered a scheduler error:\n{e}",
                )

            self._stop_event.wait(interval)

        self._log("Scheduler loop ended", "INFO")

    def _start_meeting_thread(self, meeting: dict, config: dict, headless: bool):
        """Launch the meeting join flow in a dedicated thread."""
        if self._in_meeting.is_set():
            return

        def run():
            self._in_meeting.set()
            self.set_status("IN MEETING")
            driver = None
            try:
                driver = get_driver(headless=headless)
                self._driver = driver
                join_and_attend_meeting(
                    driver, meeting, config, logger=self.logger, stop_event=self._stop_event
                )
            except Exception as e:
                self._log(f"Meeting thread error: {e}", "ERROR")
                send_email_notification(
                    self.config_provider(),
                    f"Meeting Error — {meeting.get('name', 'Unknown')}",
                    f"Error during meeting '{meeting.get('name')}':\n{e}",
                )
                if driver:
                    try:
                        from bot.notifications import take_screenshot
                        take_screenshot(driver, "error")
                    except Exception:
                        pass
            finally:
                if driver:
                    try:
                        driver.quit()
                    except Exception:
                        pass
                self._driver = None
                self._in_meeting.clear()
                if not self._stop_event.is_set():
                    self.set_status("RUNNING")
                self._log("Meeting session ended", "INFO")

        self._meeting_thread = threading.Thread(target=run, daemon=True)
        self._meeting_thread.start()
