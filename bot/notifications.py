import smtplib
import os
import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders


def send_email_notification(config: dict, subject: str, body: str, attachment_path: str = None):
    """Send email notification via SMTP."""
    email_cfg = config.get("email_notifications", {})
    if not email_cfg.get("enabled", False):
        return False

    smtp_server = email_cfg.get("smtp_server", "smtp.gmail.com")
    smtp_port = email_cfg.get("smtp_port", 587)
    sender = email_cfg.get("sender_email", "")
    password = email_cfg.get("app_password", "")
    receiver = email_cfg.get("receiver_email", "")

    if not all([sender, password, receiver]):
        return False

    try:
        msg = MIMEMultipart()
        msg["From"] = sender
        msg["To"] = receiver
        msg["Subject"] = f"[KAU Meeting Bot] {subject}"
        msg.attach(MIMEText(body, "plain"))

        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename={os.path.basename(attachment_path)}",
            )
            msg.attach(part)

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(sender, password)
            server.sendmail(sender, receiver, msg.as_string())
        return True
    except Exception as e:
        print(f"[Email Error] {e}")
        return False


def take_screenshot(driver, label: str = "screenshot") -> str:
    """Take a screenshot and save it with a timestamp."""
    screenshots_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "screenshots")
    os.makedirs(screenshots_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(screenshots_dir, f"{label}_{ts}.png")
    try:
        driver.save_screenshot(path)
        return path
    except Exception:
        return ""
