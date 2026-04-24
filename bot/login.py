import time
import pyotp
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException


KAU_LOGIN_URL = (
    "https://iam.kau.edu.sa/oamsso-bin/kaulogin.pl"
    "?resource_url=https%3A%2F%2Fsso.kau.edu.sa%252F"
)
KAU_LOGOUT_URL = "https://iam.kau.edu.sa/oamsso-bin/logout.pl"
LMS_URL = "https://lms.kau.edu.sa/"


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


def _click_passplus_totp_link(driver, logger=None) -> bool:
    """
    Step 1 — KAU IAM page shows two login options.
    Click the PassPlus / TOTP link (id='nafathLink2', href to passplus.kau.edu.sa).
    """
    selectors = [
        (By.ID, "nafathLink2"),                                          # exact id
        (By.CSS_SELECTOR, "a[href*='passplus.kau.edu.sa']"),             # href match
        (By.CSS_SELECTOR, "a.btn-success[href*='passplus']"),            # class + href
        (By.XPATH, "//a[contains(@href,'passplus.kau.edu.sa')]"),        # xpath fallback
    ]
    el = _wait_for_any(driver, selectors, timeout=10)
    if el:
        driver.execute_script("arguments[0].click();", el)
        _log(logger, "Clicked PassPlus/TOTP login link", "INFO")
        time.sleep(3)
        return True
    _log(logger, "PassPlus link not found on login page", "WARNING")
    return False


def _enter_passplus_credentials(driver, username: str, password: str, logger=None) -> bool:
    """
    Step 2 — On passplus.kau.edu.sa enter username + password.
    """
    user_selectors = [
        (By.ID, "username"),
        (By.NAME, "username"),
        (By.CSS_SELECTOR, "input[type='text']:not([readonly])"),
        (By.CSS_SELECTOR, "input[name*='user' i]"),
    ]
    user_field = _wait_for_any(driver, user_selectors, timeout=15)
    if not user_field:
        _log(logger, "Username field not found on PassPlus page", "ERROR")
        return False
    user_field.clear()
    user_field.send_keys(username)
    _log(logger, "Entered username", "INFO")

    pass_selectors = [
        (By.ID, "password"),
        (By.NAME, "password"),
        (By.CSS_SELECTOR, "input[type='password']"),
    ]
    pass_field = _wait_for_any(driver, pass_selectors, timeout=10)
    if not pass_field:
        _log(logger, "Password field not found on PassPlus page", "ERROR")
        return False
    pass_field.clear()
    pass_field.send_keys(password)
    _log(logger, "Entered password", "INFO")

    submit_selectors = [
        (By.CSS_SELECTOR, "input[type='submit']"),
        (By.CSS_SELECTOR, "button[type='submit']"),
        (By.XPATH, "//button[contains(text(),'Sign In') or contains(text(),'Login') or contains(text(),'دخول')]"),
    ]
    submit_btn = _wait_for_any(driver, submit_selectors, timeout=10)
    if submit_btn:
        submit_btn.click()
    else:
        pass_field.submit()
    _log(logger, "Submitted PassPlus credentials", "INFO")
    time.sleep(2)
    return True


def _select_totp_verification(driver, logger=None) -> bool:
    """
    Step 3 — PassPlus shows two verification options (Email / TOTP).
    Click the TOTP button: data-testid='login-page-sign-in-with-totp'
    """
    selectors = [
        (By.CSS_SELECTOR, "button[data-testid='login-page-sign-in-with-totp']"),  # exact match
        (By.ID, "icon-1"),                                                          # id fallback
        (By.XPATH, "//button[@data-testid='login-page-sign-in-with-totp']"),
        (By.XPATH, "//button[contains(.,'TOTP')]"),
        (By.XPATH, "//button[contains(.,'Sign In With') and contains(.,'TOTP')]"),
    ]
    el = _wait_for_any(driver, selectors, timeout=12)
    if el:
        driver.execute_script("arguments[0].click();", el)
        _log(logger, "Selected TOTP verification method", "INFO")
        time.sleep(2)
        return True
    _log(logger, "TOTP verification button not found", "WARNING")
    return False


def _find_totp_field(driver, timeout: int = 12):
    """Locate the TOTP 6-digit code input field."""
    selectors = [
        (By.ID, "OTPcode"),
        (By.ID, "token"),
        (By.ID, "otp"),
        (By.NAME, "OTPcode"),
        (By.NAME, "token"),
        (By.NAME, "otp"),
        (By.CSS_SELECTOR, "input[type='tel']"),
        (By.CSS_SELECTOR, "input[type='number']"),
        (By.CSS_SELECTOR, "input[autocomplete='one-time-code']"),
        (By.XPATH, "//input[contains(@id,'otp') or contains(@id,'OTP') or contains(@id,'token')]"),
        (By.XPATH, "//input[contains(@placeholder,'code') or contains(@placeholder,'OTP') or contains(@placeholder,'رمز')]"),
        (By.XPATH, "//input[@maxlength='6']"),
    ]
    return _wait_for_any(driver, selectors, timeout)


def login(driver, username: str, password: str, totp_secret: str, logger=None) -> bool:
    """
    Full KAU login flow:
      1. Open KAU IAM page → click PassPlus/TOTP link (id=nafathLink2)
      2. On passplus.kau.edu.sa → enter username + password
      3. Verification choice page → click TOTP button (data-testid=login-page-sign-in-with-totp)
      4. Enter TOTP 6-digit code → submit
    Returns True on success.
    """
    try:
        # 1. Open KAU login page
        _log(logger, "Opening KAU IAM login page...", "INFO")
        driver.get(KAU_LOGIN_URL)
        time.sleep(2)

        # 2. Click PassPlus/TOTP link
        _click_passplus_totp_link(driver, logger)

        # 3. Enter credentials on PassPlus
        if not _enter_passplus_credentials(driver, username, password, logger):
            return False

        # 4. Select TOTP verification
        _select_totp_verification(driver, logger)

        # 5. Enter TOTP code
        totp_field = _find_totp_field(driver, timeout=15)
        if totp_field:
            if not totp_secret:
                _log(logger, "TOTP secret not configured!", "ERROR")
                return False

            code = pyotp.TOTP(totp_secret).now()
            _log(logger, f"Generated TOTP code: {code}", "INFO")
            totp_field.clear()
            totp_field.send_keys(code)
            time.sleep(0.3)

            otp_submit_selectors = [
                (By.CSS_SELECTOR, "input[type='submit']"),
                (By.CSS_SELECTOR, "button[type='submit']"),
                (By.XPATH, "//button[contains(text(),'Submit') or contains(text(),'Verify') or contains(text(),'تحقق') or contains(text(),'تأكيد')]"),
                (By.XPATH, "//input[@value='Submit' or @value='Verify']"),
            ]
            otp_btn = _wait_for_any(driver, otp_submit_selectors, timeout=8)
            if otp_btn:
                otp_btn.click()
            else:
                totp_field.submit()
            _log(logger, "Submitted TOTP code", "INFO")
            time.sleep(3)
        else:
            _log(logger, "TOTP input field not found — may already be authenticated", "WARNING")

        _log(logger, "KAU login completed successfully", "SUCCESS")
        return True

    except Exception as e:
        _log(logger, f"Login error: {e}", "ERROR")
        return False


def logout(driver, logger=None):
    """Logout from KAU IAM."""
    try:
        _log(logger, "Logging out...", "INFO")
        driver.get(KAU_LOGOUT_URL)
        time.sleep(2)
        _log(logger, "Logged out", "SUCCESS")
    except Exception as e:
        _log(logger, f"Logout error: {e}", "WARNING")
