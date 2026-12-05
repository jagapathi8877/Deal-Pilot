from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


def authorized_client(token_path: Path, enabled: bool):
    if not enabled:
        raise RuntimeError("Calendar is disconnected")
    credentials = Credentials.from_authorized_user_file(
        str(token_path), ["https://www.googleapis.com/auth/calendar.app.created"]
    )
    return build("calendar", "v3", credentials=credentials, cache_discovery=False)
