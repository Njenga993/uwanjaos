"""
Send email through Brevo's HTTPS API (port 443).

Some hosts (Shika Deploy, among others) block outbound SMTP on port 587, so the
usual SMTP backend cannot reach Brevo there. This backend posts each message to
https://api.brevo.com/v3/smtp/email instead. It needs no extra package.

Turn it on by setting BREVO_API_KEY in the server's environment (see settings.py).
The key is a Brevo "API key" (not the SMTP key), and the sender address must be a
verified sender in Brevo.
"""

import base64
import json
import urllib.error
import urllib.request
from email.utils import parseaddr

from django.core.mail import EmailMessage
from django.core.mail.backends.base import BaseEmailBackend

API_URL = "https://api.brevo.com/v3/smtp/email"


def _person(address):
    """'Name <a@b.com>' -> {'name': 'Name', 'email': 'a@b.com'}."""
    name, email = parseaddr(str(address))
    person = {"email": email or str(address)}
    if name:
        person["name"] = name
    return person


class BrevoAPIEmailBackend(BaseEmailBackend):
    def __init__(self, fail_silently=False, api_key="", timeout=15, **kwargs):
        # Django 6.1's BaseEmailBackend rejects fail_silently (deprecated), so it is
        # kept here and NOT passed up. alias and the other options still are.
        super().__init__(**kwargs)
        self.fail_silently = fail_silently
        self.api_key = api_key
        self.timeout = timeout

    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages or []:
            try:
                self._post(self.payload(message))
            except Exception:
                if not self.fail_silently:
                    raise
            else:
                sent += 1
        return sent

    @staticmethod
    def payload(message: EmailMessage):
        data = {
            "sender": _person(message.from_email),
            "to": [_person(a) for a in message.to],
            "subject": message.subject,
        }
        if message.cc:
            data["cc"] = [_person(a) for a in message.cc]
        if message.bcc:
            data["bcc"] = [_person(a) for a in message.bcc]
        if message.reply_to:
            data["replyTo"] = _person(message.reply_to[0])

        html = None
        text = message.body
        if message.content_subtype == "html":
            html, text = message.body, None
        for content, mimetype in getattr(message, "alternatives", []):
            if mimetype == "text/html":
                html = content
        if html:
            data["htmlContent"] = html
        if text:
            data["textContent"] = text
        if "htmlContent" not in data and "textContent" not in data:
            data["textContent"] = " "  # Brevo needs some content

        attachments = []
        for item in message.attachments:
            if isinstance(item, tuple) and len(item) >= 2:
                filename, content = item[0], item[1]
                if isinstance(content, str):
                    content = content.encode()
                attachments.append(
                    {"name": filename, "content": base64.b64encode(content).decode()}
                )
        if attachments:
            data["attachment"] = attachments
        return data

    def _post(self, data):
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(data).encode(),
            method="POST",
            headers={
                "api-key": self.api_key,
                "accept": "application/json",
                "content-type": "application/json",
                "user-agent": "uwanjaos",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                response.read()
        except urllib.error.HTTPError as error:
            # Brevo explains the problem in the body (for example an unverified sender).
            detail = error.read().decode(errors="replace")[:300]
            raise RuntimeError(f"Brevo API returned {error.code}: {detail}") from error
