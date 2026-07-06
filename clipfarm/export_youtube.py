"""Direct upload to YouTube Shorts via the YouTube Data API v3.

This is the only platform with a same-day path: create a Google Cloud project,
enable YouTube Data API v3, create OAuth Desktop credentials, save as
client_secret.json in the project root. First run opens a browser for consent.

TikTok (Content Posting API) and Instagram (Graph API) both require app
review/business accounts — see README for the phase-2 plan.

Note: a vertical video <=3 min uploads as a Short automatically; the #Shorts
tag is belt-and-suspenders.
"""
import json
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN_FILE = Path("yt_token.json")
CLIENT_SECRET_FILE = Path("client_secret.json")


def _get_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CLIENT_SECRET_FILE.exists():
                raise FileNotFoundError(
                    "client_secret.json missing. Create OAuth Desktop credentials in "
                    "Google Cloud Console (YouTube Data API v3) and save them here."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return creds


def upload_short(video_path: Path, title: str, description: str, tags: list[str],
                 privacy: str = "private") -> str:
    """Upload as a Short. Defaults to private so you can review before publishing.
    Returns the video URL."""
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    youtube = build("youtube", "v3", credentials=_get_credentials())
    body = {
        "snippet": {
            "title": title[:100],
            "description": f"{description}\n\n#Shorts",
            "tags": tags[:15],
            "categoryId": "22",
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  upload {int(status.progress() * 100)}%")
    video_id = response["id"]
    return f"https://youtube.com/shorts/{video_id}"
