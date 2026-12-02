"""YouTube Shorts: one-time login (OAuth, you click Allow in the browser),
uploads, status checks (copyright / rejection), delete."""

from __future__ import annotations

import logging
from pathlib import Path

from . import DATA, ROOT
from .config import settings

log = logging.getLogger("gtc.youtube")

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly",
          "https://www.googleapis.com/auth/youtube"]
TOKEN = DATA / "youtube_token.json"


class YouTubeError(RuntimeError):
    pass


def client_secret() -> Path:
    return ROOT / "config" / "youtube_client_secret.json"


def connected() -> bool:
    return TOKEN.exists()


def login() -> str:
    """Opens the browser for you to allow GrandTheftClipper to upload. Saves a refresh token."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    if not client_secret().exists():
        raise YouTubeError(f"Missing {client_secret()} — see SETUP.md step 5")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret()), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", open_browser=True)
    TOKEN.parent.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(creds.to_json())
    TOKEN.chmod(0o600)
    ch = _service().channels().list(part="snippet", mine=True).execute()
    items = ch.get("items") or []
    return items[0]["snippet"]["title"] if items else "(no channel on this Google account)"


def _service():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    if not TOKEN.exists():
        raise YouTubeError("YouTube not connected — run: python -m gtc youtube-login")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds.valid and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError as e:
            if "invalid_grant" not in str(e):
                raise
            # While the Google Cloud app is in "Testing", logins expire after 7 days.
            # Drop the dead token so connected() turns False and approved posts wait
            # (with a Telegram reminder to log in again) instead of failing.
            TOKEN.unlink(missing_ok=True)
            raise YouTubeError("YouTube login expired — run: python -m gtc youtube-login") from e
        TOKEN.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(video: Path, title: str, description: str, tags: list[str], service=None,
           publish_at: str | None = None) -> dict:
    """Uploads a Short. Returns {"id", "url", "privacy"}. YouTube keeps uploads
    from unverified API projects private until Google's audit passes."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    yt = service or _service()
    privacy = settings().get("posting", {}).get("youtube_privacy", "public")
    body = {
        "snippet": {"title": title[:100], "description": description[:4900],
                    "tags": [t.lstrip("#") for t in tags][:15], "categoryId": "20"},  # 20 = Gaming
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": False},
    }
    if publish_at:      # YouTube's own scheduler: uploaded now as private, goes public at publish_at
        body["status"].update(privacyStatus="private", publishAt=publish_at)
    media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    try:
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
    except HttpError as e:
        raise YouTubeError(f"YouTube upload failed: {e.status_code if hasattr(e, 'status_code') else ''} "
                           f"{getattr(e, 'reason', e)}"[:300])
    vid = resp["id"]
    return {"id": vid, "url": f"https://youtube.com/shorts/{vid}",
            "privacy": "scheduled" if publish_at else resp.get("status", {}).get("privacyStatus", privacy)}


def status(ids: list[str], service=None) -> dict[str, dict]:
    """{video_id: {"problem": str|None, "privacy": …}} — rejected / blocked / removed."""
    yt = service or _service()
    out = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        resp = yt.videos().list(part="status,contentDetails", id=",".join(chunk)).execute()
        found = {it["id"]: it for it in resp.get("items", [])}
        for vid in chunk:
            it = found.get(vid)
            if not it:
                out[vid] = {"problem": "video removed or not found"}
                continue
            st, cd = it.get("status", {}), it.get("contentDetails", {})
            problem = None
            if st.get("uploadStatus") == "rejected":
                problem = f"rejected: {st.get('rejectionReason', 'unknown')}"
            elif st.get("uploadStatus") == "failed":
                problem = f"processing failed: {st.get('failureReason', 'unknown')}"
            elif (cd.get("regionRestriction") or {}).get("blocked"):
                problem = "blocked in some countries (likely a copyright claim)"
            out[vid] = {"problem": problem, "privacy": st.get("privacyStatus")}
    return out


def delete(video_id: str, service=None) -> None:
    (service or _service()).videos().delete(id=video_id).execute()


def set_thumbnail(video_id: str, image: Path, service=None) -> None:
    """Custom thumbnail. Needs a phone-verified channel (youtube.com/verify)."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    try:
        (service or _service()).thumbnails().set(
            videoId=video_id, media_body=MediaFileUpload(str(image), mimetype="image/jpeg")).execute()
    except HttpError as e:
        raise YouTubeError(f"thumbnail upload failed: {getattr(e, 'reason', e)}"[:300])


def ensure_playlist(title: str, description: str = "", service=None) -> str:
    """Id of the channel's public playlist called `title` (made if missing)."""
    yt = service or _service()
    req = yt.playlists().list(part="snippet", mine=True, maxResults=50)
    while req is not None:
        resp = req.execute()
        for it in resp.get("items", []):
            if it["snippet"]["title"].strip().lower() == title.strip().lower():
                return it["id"]
        req = yt.playlists().list_next(req, resp)
    made = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": title[:150], "description": description[:5000]},
        "status": {"privacyStatus": "public"}}).execute()
    return made["id"]


def add_to_playlist(playlist_id: str, video_id: str, service=None) -> None:
    (service or _service()).playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
