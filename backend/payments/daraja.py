"""Tiny Daraja client (OAuth token + STK push). Uses only the standard library."""

import base64
import json
import urllib.error
import time
import urllib.request
from datetime import datetime

from . import config


# Safaricom can be slow. Two calls (token, then push) must finish well inside the
# web server's 30 second limit, or the whole request is killed with no message.
REQUEST_TIMEOUT = 12


class DarajaError(Exception):
    """Safaricom could not be reached or refused the request."""


def normalise_phone(text):
    """07XXXXXXXX / 01XXXXXXXX / +2547XXXXXXXX / 2547XXXXXXXX -> 2547XXXXXXXX, or None."""
    digits = "".join(ch for ch in str(text or "") if ch.isdigit())
    if digits.startswith("0") and len(digits) == 10:
        digits = "254" + digits[1:]
    if len(digits) == 12 and digits.startswith("254") and digits[3] in "17":
        return digits
    return None


def _request(url, data=None, headers=None, method=None):
    body = json.dumps(data).encode() if data is not None else None
    request = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:300]
        raise DarajaError(f"Safaricom refused the request ({exc.code}). {detail}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise DarajaError("Safaricom is not answering right now. Please try again in a minute.") from exc


_token = {"key": None, "value": None, "expires": 0.0}


def access_token():
    """Safaricom tokens last an hour; reuse one instead of asking on every payment."""
    key = (config.base_url(), config.get("MPESA_CONSUMER_KEY"), config.get("MPESA_CONSUMER_SECRET"))
    if _token["key"] == key and time.monotonic() < _token["expires"]:
        return _token["value"]
    value = _fetch_token()
    _token.update(key=key, value=value, expires=time.monotonic() + 50 * 60)
    return value


def _fetch_token():
    pair = f"{config.get('MPESA_CONSUMER_KEY')}:{config.get('MPESA_CONSUMER_SECRET')}".encode()
    headers = {"Authorization": "Basic " + base64.b64encode(pair).decode()}
    data = _request(f"{config.base_url()}/oauth/v1/generate?grant_type=client_credentials", headers=headers)
    token = data.get("access_token")
    if not token:
        raise DarajaError("Safaricom did not give an access token. Check the consumer key and secret.")
    return token


def stk_push(phone, amount_kes, reference, description):
    """Ask the phone to approve a payment. Returns (merchant_request_id, checkout_request_id)."""
    shortcode, timestamp, password = _stamp_and_password()
    callback = f"{config.get('MPESA_CALLBACK_BASE_URL').rstrip('/')}/api/mpesa/callback/{config.get('MPESA_CALLBACK_TOKEN')}/"
    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": int(amount_kes),
        "PartyA": phone,
        "PartyB": shortcode,
        "PhoneNumber": phone,
        "CallBackURL": callback,
        "AccountReference": reference[:12],
        "TransactionDesc": description[:13],
    }
    headers = {"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"}
    data = _request(f"{config.base_url()}/mpesa/stkpush/v1/processrequest", payload, headers, "POST")
    if str(data.get("ResponseCode")) != "0":
        raise DarajaError(data.get("errorMessage") or data.get("ResponseDescription") or "Safaricom rejected the request.")
    return data.get("MerchantRequestID", ""), data.get("CheckoutRequestID", "")


def _stamp_and_password():
    shortcode = config.get("MPESA_SHORTCODE")
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(f"{shortcode}{config.get('MPESA_PASSKEY')}{timestamp}".encode()).decode()
    return shortcode, timestamp, password


def stk_query(checkout_request_id):
    """Ask Safaricom how a payment prompt ended, for when its callback never reached us.

    Returns None while the customer has not finished yet, otherwise
    {"success": bool, "code": int, "description": str}.
    """
    shortcode, timestamp, password = _stamp_and_password()
    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "CheckoutRequestID": checkout_request_id,
    }
    headers = {"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"}
    try:
        data = _request(f"{config.base_url()}/mpesa/stkpushquery/v1/query", payload, headers, "POST")
    except DarajaError as exc:
        # While the customer is still at the PIN screen Safaricom answers with an error.
        if "being processed" in str(exc).lower():
            return None
        raise
    if "ResultCode" not in data:
        return None
    code = int(data["ResultCode"])
    return {"success": code == 0, "code": code, "description": str(data.get("ResultDesc") or "")}
