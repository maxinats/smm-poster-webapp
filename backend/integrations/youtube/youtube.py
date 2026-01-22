import os
from pathlib import Path
import google_auth_oauthlib.flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from backend.utils.meta import load_meta, save_meta

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

current_dir = Path(__file__).parent
CLIENT_SECRET_FILE = current_dir / "client_secret.json"
TOKEN_FILE = current_dir / "token.json"

def get_credentials():
    creds = None

    # 1. Load token (if there is one)
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # 2. If expired
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    # 3. No token -> log in
    if not creds or not creds.valid:
        flow = google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file(
            CLIENT_SECRET_FILE, SCOPES
        )
        creds = flow.run_local_server(
            port=8080,
            access_type="offline",
            prompt="consent"
        )

        # Save token
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return creds

def upload_publication(
        video_path: Path,
        title: str,
        description: str = None,
        tags=None,
        privacy_status="private"
):
    path = str(video_path / "video.mp4")
    creds = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)

    request_body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags or [],
            "categoryId": "22",  # People & Blogs
        },
        "status": {
            "privacyStatus": privacy_status,
        },
    }

    media = MediaFileUpload(
        path,
        chunksize=-1,
        resumable=True,
        mimetype="video/*"
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=request_body,
        media_body=media
    )

    response = None
    while response is None:
        status, response = request.next_chunk()

    meta = load_meta(video_path)
    
    if response["status"]["uploadStatus"] == "uploaded":
        meta["youtube"]["status"] = "uploaded"
    else:
        meta["youtube"]["status"] = "error"
        
    save_meta(video_path, meta)

    return response


