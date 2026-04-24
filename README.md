# KAU Meeting Bot

Desktop bot that auto-joins King Abdulaziz University (KAU) online lectures on schedule. Handles login (username + password + TOTP), joins meetings at the right time, optional auto-logout.

## Features

- Scheduled meeting auto-join (by day + time)
- Automated KAU login with TOTP
- Toggle camera / microphone / headless mode
- Screenshots on join
- Optional email notifications
- Auto-logout after meetings
- Desktop UI (Tkinter + customtkinter)

## Requirements

- Python 3.9+
- Google Chrome installed

## Setup

```bash
git clone https://github.com/Wholorp/kau-bot.git
cd kau-bot

# create virtualenv + install deps
python3 -m venv .venv
source .venv/bin/activate     # on Windows: .venv\Scripts\activate
pip install -r requirements.txt

# copy example config
cp config.example.json config.json
# edit config.json: fill in credentials + meetings
```

## Run

**macOS / Linux:**
```bash
bash run.sh
```

**Windows:**
- Double-click `setup.bat` (first time)
- Double-click `run.bat`

**Manual:**
```bash
python main.py
```

## First run

1. Launch the app
2. Open the **Settings** tab → enter KAU username, password, TOTP secret
3. Open the **Meetings** tab → add your lecture schedule
4. Press **Start** on the dashboard

## Configuration

`config.json` (create from `config.example.json`) holds:

- `credentials`: KAU login + TOTP secret
- `bot_settings`: join timing, camera/mic toggles, headless, screenshots
- `email_notifications`: optional SMTP notifications on join/fail
- `meetings[]`: each meeting has `id`, `name`, `day`, `time`, `duration_minutes`

## Project Structure

```
bot/           Selenium automation, login, scheduler, meeting handling
ui/            Desktop UI (dashboard, meetings, settings, logs)
main.py        Entry point
config.json    User config (gitignored)
```
