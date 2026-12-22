"""Home network monitor: pings devices, stores results, sends Telegram alerts."""

import json
import os
import platform
import re
import sqlite3
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

FOLDER = Path(__file__).parent


# ---------- 1. Settings ----------

def load_config():
    """Read the device list and timings from config.json."""
    # "utf-8-sig" also accepts files saved by Windows Notepad with a BOM
    with open(FOLDER / "config.json", encoding="utf-8-sig") as file:
        return json.load(file)


def load_env():
    """Read secrets from the .env file into environment variables."""
    env_file = FOLDER / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ[key.strip()] = value.strip()


# ---------- 2. Ping ----------

def parse_ping(output):
    """Return the delay in ms from ping output, or None if there was no reply."""
    # A real reply always contains "TTL". Windows can report success even for
    # "Destination host unreachable", so the exit code alone is not enough.
    if "ttl=" not in output.lower():
        return None
    # Linux/macOS: "ttl=117 time=12.3 ms"
    match = re.search(r"time[=<]([\d.]+)", output)
    if match is None:
        # Windows in any language: "<something>=12ms TTL=117"
        match = re.search(r"[=<](\d+)\s*[^\s\d=<]+\s+TTL=", output)
    return float(match.group(1)) if match else 0.0


def ping(address):
    """Ping an address once. Return the delay in ms, or None if it is down."""
    if platform.system() == "Windows":
        command = ["ping", "-4", "-n", "1", "-w", "1000", address]
    else:
        command = ["ping", "-c", "1", address]
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, errors="replace", timeout=5
        )
    except subprocess.TimeoutExpired:
        return None
    return parse_ping(result.stdout)


# ---------- 3. Database ----------

def open_database(path):
    """Open the database file and create the table on the first run."""
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE IF NOT EXISTS checks "
        "(checked_at TEXT, name TEXT, is_up INTEGER, delay_ms REAL)"
    )
    return db


def save_check(db, name, delay):
    """Save the result of one ping."""
    now = datetime.now().isoformat(timespec="seconds")
    is_up = 1 if delay is not None else 0
    db.execute("INSERT INTO checks VALUES (?, ?, ?, ?)", (now, name, is_up, delay))
    db.commit()


def print_stats(db):
    """Print uptime and average delay for every device."""
    rows = db.execute(
        "SELECT name, COUNT(*), AVG(is_up) * 100, AVG(delay_ms) "
        "FROM checks GROUP BY name ORDER BY name"
    ).fetchall()
    if not rows:
        print("No data yet. Run the monitor first.")
    for name, count, uptime, delay in rows:
        delay_text = f"{delay:.1f} ms" if delay is not None else "-"
        print(f"{name:<20} uptime {uptime:6.2f}%  avg {delay_text:<10} checks {count}")


# ---------- 4. Alerts ----------

def send_telegram(text):
    """Send a Telegram message. Return True if it was delivered."""
    token = os.environ.get("TELEGRAM_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("  (Telegram is not set up, alert shown only here)")
        return True
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    try:
        with urllib.request.urlopen(url, data=data, timeout=10):
            print("  Telegram: message delivered")
            return True
    except OSError as error:
        print(f"  Telegram error: {error}")
        return False


def update_state(state, is_up, fails_before_alert):
    """Update a device's state. Return "down", "up" or None if nothing changed."""
    if is_up:
        state["fails"] = 0
        if state["down"]:
            state["down"] = False
            return "up"
        return None

    state["fails"] += 1
    if state["fails"] >= fails_before_alert and not state["down"]:
        state["down"] = True
        return "down"
    return None


# ---------- 5. Main loop ----------

def run(config, db):
    """Check every device again and again until Ctrl+C is pressed."""
    states = {d["name"]: {"fails": 0, "down": False} for d in config["devices"]}
    unsent = []  # alerts waiting for delivery, e.g. while the internet is down

    while True:
        for device in config["devices"]:
            name = device["name"]
            delay = ping(device["address"])
            save_check(db, name, delay)

            clock = datetime.now().strftime("%H:%M:%S")
            print(f"{clock}  {name:<20} {'DOWN' if delay is None else f'{delay} ms'}")

            change = update_state(
                states[name], delay is not None, config["fails_before_alert"]
            )
            if change == "down":
                unsent.append(f"🔴 {name} is DOWN (since about {clock})")
            elif change == "up":
                unsent.append(f"🟢 {name} is back UP ({clock})")

        while unsent and send_telegram(unsent[0]):
            print(f"  ALERT: {unsent.pop(0)}")

        time.sleep(config["interval_seconds"])


def main():
    # Lets old Windows consoles print emoji without crashing
    sys.stdout.reconfigure(errors="replace")
    load_env()

    if "--test-alert" in sys.argv:
        send_telegram("✅ Home network monitor: test message")
        return

    db = open_database(FOLDER / "monitor.db")
    if "--stats" in sys.argv:
        print_stats(db)
        return

    print("Monitor started. Press Ctrl+C to stop.")
    try:
        run(load_config(), db)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
