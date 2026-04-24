import time
import datetime
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException

from bot.login import login, logout, LMS_URL
from bot.notifications import send_email_notification


def _log(logger, message: str, level: str = "INFO"):
    if logger:
        logger(message, level)
    else:
        print(f"[{level}] {message}")


def _wait_for_any(driver, selectors: list, timeout: int = 15):
    """Return first visible element found among selectors, or None."""
    end = time.time() + timeout
    while time.time() < end:
        for by, value in selectors:
            try:
                el = driver.find_element(by, value)
                if el.is_displayed():
                    return el
            except NoSuchElementException:
                pass
        time.sleep(0.5)
    return None


def _navigate_to_lms(driver, logger=None) -> bool:
    """Go to the KAU LMS homepage after login."""
    _log(logger, f"Navigating to LMS: {LMS_URL}", "INFO")
    driver.get(LMS_URL)
    time.sleep(3)

    # Verify we landed on LMS (not redirected back to login)
    current = driver.current_url.lower()
    if "lms.kau.edu.sa" in current or "blackboard" in current:
        _log(logger, "LMS loaded successfully", "SUCCESS")
        return True

    # If redirected to login again, SSO cookie carried us — still ok
    _log(logger, f"LMS URL: {driver.current_url}", "INFO")
    return True


def _navigate_to_course(driver, course_url: str, logger=None) -> bool:
    """Navigate to the specific course URL on the LMS."""
    _log(logger, f"Navigating to course: {course_url}", "INFO")
    driver.get(course_url)
    time.sleep(4)
    _log(logger, f"Course page loaded: {driver.current_url}", "INFO")
    return True


def _search_in_all_frames(driver, selectors: list, logger=None):
    """
    Search for an element across the main document and all nested iframes.
    Returns (element, found_in_iframe) or (None, False).
    Blackboard Ultra renders course content inside iframes.
    """
    # Try main document first
    el = _wait_for_any(driver, selectors, timeout=3)
    if el:
        return el, False

    # Collect all iframes (including nested)
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
    except Exception:
        return None, False

    _log(logger, f"Searching across {len(iframes)} iframe(s)...", "INFO")

    for i, iframe in enumerate(iframes):
        try:
            driver.switch_to.frame(iframe)
            el = _wait_for_any(driver, selectors, timeout=3)
            if el:
                _log(logger, f"Found element in iframe #{i}", "INFO")
                return el, True

            # One level deeper (nested iframes)
            nested = driver.find_elements(By.TAG_NAME, "iframe")
            for j, nested_frame in enumerate(nested):
                try:
                    driver.switch_to.frame(nested_frame)
                    el = _wait_for_any(driver, selectors, timeout=2)
                    if el:
                        _log(logger, f"Found element in nested iframe #{i}.{j}", "INFO")
                        return el, True
                    driver.switch_to.parent_frame()
                except Exception:
                    try:
                        driver.switch_to.parent_frame()
                    except Exception:
                        pass

            driver.switch_to.default_content()
        except Exception:
            try:
                driver.switch_to.default_content()
            except Exception:
                pass

    driver.switch_to.default_content()
    return None, False


def _find_and_join_collaborate(driver, logger=None) -> bool:
    """
    On the LMS course page find "الانضمام إلى جلسة" (Class Collaborate).
    Searches the main document AND all iframes (Blackboard Ultra uses iframes heavily).
    """
    collaborate_selectors = [
        # Exact attribute from the user's page source
        (By.XPATH, "//span[@bb-translate='course.outline.collab.ultraCollabContent.roomEnabled']"),
        (By.XPATH, "//span[@class='call-to-action' and @bb-translate='course.outline.collab.ultraCollabContent.roomEnabled']"),
        # Arabic text
        (By.XPATH, "//span[contains(text(),'الانضمام إلى جلسة')]"),
        (By.XPATH, "//a[contains(text(),'الانضمام إلى جلسة')]"),
        (By.XPATH, "//span[@class='call-to-action' and contains(text(),'الانضمام')]"),
        # English fallbacks
        (By.XPATH, "//a[contains(text(),'Class Collaborate')]"),
        (By.XPATH, "//a[contains(@href,'collaborate')]"),
        (By.CSS_SELECTOR, "a[href*='collaborate']"),
        (By.CSS_SELECTOR, "span.call-to-action"),
    ]

    # Wait for page to fully load
    time.sleep(3)

    collab_el, in_iframe = _search_in_all_frames(driver, collaborate_selectors, logger)

    if not collab_el:
        _log(logger, f"Page: {driver.title} | URL: {driver.current_url}", "WARNING")
        _log(logger, "Class Collaborate not found on this page", "ERROR")
        return False

    # ── CLICK 1: "الانضمام إلى جلسة" ────────────────────────────────────────
    _log(logger, "Step 1 — clicking 'الانضمام إلى جلسة'...", "INFO")
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", collab_el)
    time.sleep(0.5)
    driver.execute_script("arguments[0].click();", collab_el)

    try:
        driver.switch_to.default_content()
    except Exception:
        pass

    # Wait for the session list to expand (up to 6 seconds)
    time.sleep(6)

    # ── CLICK 2: The session item that appeared ───────────────────────────────
    # Session name is dynamic: "الإسبوع X_CourseName_نظري_Instructor"
    # Match by "الإسبوع" (week) keyword which is always present, or by any
    # new clickable item that appeared under Class Collaborate section.
    session_selectors = [
        # Contains "الإسبوع" (week) — the session title always starts with it
        (By.XPATH, "//a[contains(text(),'الإسبوع') or contains(text(),'الاسبوع')]"),
        (By.XPATH, "//span[contains(text(),'الإسبوع') or contains(text(),'الاسبوع')]/ancestor::a[1]"),
        (By.XPATH, "//button[contains(text(),'الإسبوع') or contains(text(),'الاسبوع')]"),
        # Blackboard Ultra session list item
        (By.XPATH, "//li[contains(@class,'session')]//a"),
        (By.XPATH, "//div[contains(@class,'session')]//a"),
        (By.CSS_SELECTOR, "a[href*='session']"),
        (By.CSS_SELECTOR, "a[href*='collab']"),
        # Generic: any link that contains "نظري" or "عملي" (lecture type)
        (By.XPATH, "//a[contains(text(),'نظري') or contains(text(),'عملي')]"),
        (By.XPATH, "//span[contains(text(),'نظري') or contains(text(),'عملي')]/ancestor::a[1]"),
    ]

    session_el, _ = _search_in_all_frames(driver, session_selectors, logger)

    if not session_el:
        _log(logger, "Session item not found after expanding", "ERROR")
        return False

    session_text = session_el.text.strip() or session_el.get_attribute("title") or "?"
    _log(logger, f"Step 2 — clicking session: '{session_text}'", "INFO")

    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", session_el)
    time.sleep(0.5)

    handles_before = set(driver.window_handles)
    driver.execute_script("arguments[0].click();", session_el)

    try:
        driver.switch_to.default_content()
    except Exception:
        pass

    # Wait for BB Collaborate to open in a new tab (up to 10 seconds)
    new_handle = None
    for _ in range(20):
        time.sleep(0.5)
        new = set(driver.window_handles) - handles_before
        if new:
            new_handle = new.pop()
            break

    if new_handle:
        driver.switch_to.window(new_handle)
        _log(logger, "Switched to BB Collaborate session tab", "INFO")
        time.sleep(5)
    else:
        _log(logger, "No new tab — session may have loaded in current tab", "INFO")
        time.sleep(4)

    page = driver.page_source.lower()
    if any(kw in page for kw in ["leave session", "raise hand", "chat", "attendees", "bbcollab"]):
        _log(logger, "Inside BB Collaborate session — confirmed!", "SUCCESS")
        return True

    _log(logger, "Join attempted", "WARNING")
    return True


def _handle_media(driver, enable_camera: bool, enable_mic: bool, logger=None):
    """Mute mic/camera inside the Collaborate session if not wanted."""
    time.sleep(2)

    if not enable_mic:
        mic_selectors = [
            (By.CSS_SELECTOR, "button[data-testid='microphone-button']"),
            (By.CSS_SELECTOR, "button[aria-label*='microphone' i]"),
            (By.CSS_SELECTOR, "button[aria-label*='Mute' i]"),
            (By.XPATH, "//button[contains(@aria-label,'Microphone') or contains(@aria-label,'Audio')]"),
        ]
        for by, value in mic_selectors:
            try:
                el = driver.find_element(by, value)
                if el.is_displayed():
                    pressed = (el.get_attribute("aria-pressed") or "").lower()
                    if pressed == "true":
                        el.click()
                        _log(logger, "Muted microphone", "INFO")
                    break
            except NoSuchElementException:
                pass

    if not enable_camera:
        cam_selectors = [
            (By.CSS_SELECTOR, "button[data-testid='camera-button']"),
            (By.CSS_SELECTOR, "button[aria-label*='camera' i]"),
            (By.CSS_SELECTOR, "button[aria-label*='video' i]"),
        ]
        for by, value in cam_selectors:
            try:
                el = driver.find_element(by, value)
                if el.is_displayed():
                    pressed = (el.get_attribute("aria-pressed") or "").lower()
                    if pressed == "true":
                        el.click()
                        _log(logger, "Disabled camera", "INFO")
                    break
            except NoSuchElementException:
                pass


def _leave_session(driver, logger=None):
    """Leave the Collaborate session."""
    leave_selectors = [
        (By.CSS_SELECTOR, "button[data-testid='leave-button']"),
        (By.CSS_SELECTOR, "button[aria-label*='Leave' i]"),
        (By.XPATH, "//button[normalize-space()='Leave Session']"),
        (By.XPATH, "//button[contains(text(),'Leave')]"),
        (By.XPATH, "//a[contains(text(),'Leave')]"),
    ]
    for by, value in leave_selectors:
        try:
            el = driver.find_element(by, value)
            if el.is_displayed():
                el.click()
                _log(logger, "Clicked Leave Session", "INFO")
                time.sleep(1)
                # Confirm if modal appears
                confirm = _wait_for_any(driver, [
                    (By.XPATH, "//button[contains(text(),'Leave') or contains(text(),'OK')]"),
                    (By.CSS_SELECTOR, "button[data-testid='confirm-leave']"),
                ], timeout=4)
                if confirm:
                    confirm.click()
                    _log(logger, "Confirmed leave", "INFO")
                return True
        except NoSuchElementException:
            pass
    _log(logger, "Leave button not found — closing browser", "WARNING")
    return False


def keepalive_scroll(driver):
    try:
        driver.execute_script("window.scrollBy(0,1);window.scrollBy(0,-1);")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def join_and_attend_meeting(driver, meeting: dict, config: dict, logger=None, stop_event=None) -> bool:
    """
    Full meeting flow:
      1. KAU IAM login (with TOTP)
      2. Navigate to LMS
      3. Navigate to course URL
      4. Find Class Collaborate → Join Session
      5. Stay for duration with keep-alive
      6. Leave → logout
    """
    credentials = config.get("credentials", {})
    bot_settings = config.get("bot_settings", {})

    username = credentials.get("username", "")
    password = credentials.get("password", "")
    totp_secret = credentials.get("totp_secret", "")

    meeting_name = meeting.get("name", "Unknown")
    course_url = meeting.get("join_url", "")          # LMS course URL
    duration_minutes = int(meeting.get("duration_minutes", 60))
    enable_camera = bot_settings.get("enable_camera", False)
    enable_mic = bot_settings.get("enable_microphone", False)
    screenshot_on_join = bot_settings.get("screenshot_on_join", True)
    auto_logout = bot_settings.get("auto_logout", True)

    _log(logger, f"Starting meeting flow: {meeting_name}", "INFO")

    # 1. Login
    if not login(driver, username, password, totp_secret, logger=logger):
        _log(logger, f"Login failed for: {meeting_name}", "ERROR")
        send_email_notification(config, f"Login Failed — {meeting_name}",
                                f"Bot failed to login for '{meeting_name}'.")
        return False

    # 2. Go to LMS
    _navigate_to_lms(driver, logger=logger)

    # 3. Navigate to course
    if not _navigate_to_course(driver, course_url, logger=logger):
        _log(logger, "Could not load course page", "ERROR")
        return False

    # 4. Join Class Collaborate
    if not _find_and_join_collaborate(driver, logger=logger):
        _log(logger, f"Could not join Collaborate session for: {meeting_name}", "ERROR")
        send_email_notification(config, f"Join Failed — {meeting_name}",
                                f"Could not find/join Collaborate for '{meeting_name}'.")
        return False

    # 5. Handle mic/camera
    _handle_media(driver, enable_camera, enable_mic, logger=logger)

    send_email_notification(config, f"Joined — {meeting_name}",
                            f"Joined '{meeting_name}' at {datetime.datetime.now().strftime('%H:%M:%S')}.")

    _log(logger, f"In session '{meeting_name}' — {duration_minutes} min", "SUCCESS")

    # 7. Stay for duration
    end_time = time.time() + duration_minutes * 60
    last_keepalive = time.time()

    while time.time() < end_time:
        if stop_event and stop_event.is_set():
            _log(logger, "Stop signal — leaving early", "WARNING")
            break
        if time.time() - last_keepalive >= 120:
            keepalive_scroll(driver)
            last_keepalive = time.time()
            remaining = int((end_time - time.time()) / 60)
            _log(logger, f"Keep-alive — {remaining} min left in '{meeting_name}'", "INFO")
        time.sleep(5)

    # 8. Leave
    _leave_session(driver, logger=logger)
    _log(logger, f"Left session: {meeting_name}", "SUCCESS")
    send_email_notification(config, f"Completed — {meeting_name}",
                            f"'{meeting_name}' done at {datetime.datetime.now().strftime('%H:%M:%S')}.")

    # 9. Logout
    if auto_logout:
        logout(driver, logger=logger)

    return True
