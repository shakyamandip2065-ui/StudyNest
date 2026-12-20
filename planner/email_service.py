import base64
import json
import os
from email.message import EmailMessage
from pathlib import Path

from django.conf import settings
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


def send_studynest_email(to_email, subject, body):
    token_b64 = os.environ.get("STUDYNEST_GMAIL_TOKEN_B64")

    if token_b64:
        token_json = base64.b64decode(token_b64).decode("utf-8")
        token_data = json.loads(token_json)
        credentials = Credentials.from_authorized_user_info(
            token_data,
            SCOPES,
        )
        save_local_token = False
    else:
        token_file = Path(settings.BASE_DIR) / "private" / "token.json"
        credentials = Credentials.from_authorized_user_file(
            str(token_file),
            SCOPES,
        )
        save_local_token = True

    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

        if save_local_token:
            token_file.write_text(credentials.to_json())
            token_file.chmod(0o600)

    if not credentials.valid:
        raise RuntimeError("Gmail authentication is not valid.")

    service = build(
        "gmail",
        "v1",
        credentials=credentials,
        cache_discovery=False,
    )

    message = EmailMessage()
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    encoded_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode()

    service.users().messages().send(
        userId="me",
        body={"raw": encoded_message},
    ).execute()

    return True
