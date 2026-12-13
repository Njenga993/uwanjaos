"""Tiny Daraja client (OAuth token + STK push). Uses only the standard library."""

import base64
import json
import urllib.error
import urllib.request
from datetime import datetime

from . import config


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
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:300]
        raise DarajaError(f"Safaricom refused the request ({exc.code}). {detail}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise DarajaError("Could not reach Safaricom. Check the internet connection.") from exc


def access_token():
    pair = f"{config.get('MPESA_CONSUMER_KEY')}:{config.get('MPESA_CONSUMER_SECRET')}".encode()
    headers = {"Authorization": "Basic " + base64.b64encode(pair).decode()}
    data = _request(f"{config.base_url()}/oauth/v1/generate?grant_type=client_credentials", headers=headers)
    token = data.get("access_token")
    if not token:
        raise DarajaError("Safaricom did not give an access token. Check the consumer key and secret.")
    return token


def stk_push(phone, amount_kes, reference, description):
    """Ask the phone to approve a payment. Returns (merchant_request_id, checkout_request_id)."""
    shortcode = config.get("MPESA_SHORTCODE")
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(f"{shortcode}{config.get('MPESA_PASSKEY')}{timestamp}".encode()).decode()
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
