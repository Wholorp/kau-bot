"""
Chrome driver factory — cross-platform (macOS + Windows).
Uses undetected_chromedriver + webdriver-manager.
"""
import os
import sys
import subprocess

import undetected_chromedriver as uc
from webdriver_manager.chrome import ChromeDriverManager


def _get_chrome_major_version():
    """Return installed Chrome major version, or None."""
    if sys.platform == "darwin":
        import plistlib
        for p in [
            "/Applications/Google Chrome.app/Contents/Info.plist",
            "/Applications/Chromium.app/Contents/Info.plist",
        ]:
            try:
                with open(p, "rb") as f:
                    data = plistlib.load(f)
                ver = data.get("CFBundleShortVersionString", "")
                if ver:
                    return int(ver.split(".")[0])
            except Exception:
                pass

    elif sys.platform == "win32":
        import re, winreg
        paths = [
            r"SOFTWARE\Google\Chrome\BLBeacon",
            r"SOFTWARE\Chromium\BLBeacon",
            r"SOFTWARE\WOW6432Node\Google\Chrome\BLBeacon",
        ]
        for reg_path in paths:
            try:
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path)
                ver, _ = winreg.QueryValueEx(key, "version")
                winreg.CloseKey(key)
                if ver:
                    return int(ver.split(".")[0])
            except Exception:
                pass

    # Fallback: subprocess
    import re
    candidates = [
        ["google-chrome", "--version"],
        ["google-chrome-stable", "--version"],
        ["chromium-browser", "--version"],
        ["chromium", "--version"],
    ]
    for cmd in candidates:
        try:
            out = subprocess.check_output(
                cmd, stderr=subprocess.DEVNULL, timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            ).decode()
            m = re.search(r"(\d+)\.\d+\.\d+", out)
            if m:
                return int(m.group(1))
        except Exception:
            pass

    return None


def _fix_chromedriver(path: str):
    """Fix chromedriver permissions/signatures — macOS only."""
    if sys.platform != "darwin":
        return

    # Remove quarantine flag
    try:
        subprocess.run(
            ["xattr", "-d", "com.apple.quarantine", path],
            stderr=subprocess.DEVNULL, timeout=5,
        )
    except Exception:
        pass

    # Re-sign with ad-hoc signature
    try:
        subprocess.run(
            ["codesign", "--force", "--deep", "--sign", "-", path],
            stderr=subprocess.DEVNULL, timeout=10,
        )
    except Exception:
        pass

    try:
        os.chmod(path, 0o755)
    except Exception:
        pass


def get_driver(headless: bool = False) -> uc.Chrome:
    """
    Create a Chrome driver that matches the installed Chrome version.
    Persistent chrome_profile/ saves session between runs.
    Works on macOS and Windows 11.
    """
    profile_dir = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "chrome_profile"
    )
    os.makedirs(profile_dir, exist_ok=True)

    options = uc.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--window-size=1280,900")
    options.add_argument("--use-fake-ui-for-media-stream")

    # Persistent profile — cookies/sessions survive between runs
    options.add_argument(f"--user-data-dir={profile_dir}")
    options.add_argument("--profile-directory=Default")

    driver_path = ChromeDriverManager().install()
    _fix_chromedriver(driver_path)

    driver = uc.Chrome(
        options=options,
        driver_executable_path=driver_path,
        use_subprocess=True,
    )
    return driver
