"""Trade log file management."""

import json
import os
from datetime import datetime, timezone

LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "trades_log.json")


def append_trade_log(trade: dict) -> None:
    """Append a trade record to the JSON log file."""
    trade["logged_at"] = datetime.now(timezone.utc).isoformat()

    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

    existing = []
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, "r") as f:
                existing = json.load(f)
        except (json.JSONDecodeError, IOError):
            existing = []

    existing.append(trade)

    with open(LOG_FILE, "w") as f:
        json.dump(existing, f, indent=2)


def read_trade_log() -> list:
    """Read all trade records from the log file."""
    if not os.path.exists(LOG_FILE):
        return []
    try:
        with open(LOG_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return []
