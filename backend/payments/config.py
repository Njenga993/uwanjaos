"""
M-Pesa (Safaricom Daraja) settings, read from backend/.env or the environment.
Secrets live ONLY in backend/.env, which is never committed.

MPESA_MODE   sandbox (default) | production | simulate
             simulate never calls Safaricom: a payment waits until someone
             presses the demo "Simulate" button. For demos without internet.
"""

import os
from pathlib import Path

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def _load_env_file():
    if not _ENV_FILE.exists():
        return {}
    values = {}
    for line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def get(name, default=""):
    return os.environ.get(name) or _load_env_file().get(name, default)


def mode():
    return get("MPESA_MODE", "sandbox").lower()


def base_url():
    return "https://api.safaricom.co.ke" if mode() == "production" else "https://sandbox.safaricom.co.ke"


def is_simulated():
    return mode() == "simulate"


def missing_settings():
    if is_simulated():
        return []
    needed = ["MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY",
              "MPESA_CALLBACK_BASE_URL", "MPESA_CALLBACK_TOKEN"]
    return [name for name in needed if not get(name)]
