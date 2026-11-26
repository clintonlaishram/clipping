"""Instagram Reels + Facebook Page Reels through Meta's Graph API.

Uploads go straight from your Mac to Meta (resumable upload) — no public
hosting needed. Setup: SETUP.md step 6, then `python -m gtc meta-login`,
which turns your short-lived token into a non-expiring Page token.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

import httpx

from . import DATA, ROOT
from .config import settings

log = logging.getLogger("gtc.meta")

TOKENS = DATA / "meta_tokens.json"


class MetaError(RuntimeError):
    pass


def graph() -> str:
    return f"https://graph.facebook.com/{settings().get('posting', {}).get('graph_version', 'v23.0')}"


def _check(r: httpx.Response) -> dict:
    try:
        data = r.json()
    except ValueError:
        raise MetaError(f"Meta HTTP {r.status_code}: {r.text[:200]}")
    if r.status_code >= 400 or "error" in data:
        err = data.get("error", {})
        raise MetaError(f"Meta error {err.get('code', r.status_code)}: {err.get('message', r.text)[:250]}")
    return data


def connected() -> bool:
    return TOKENS.exists()


def creds() -> dict:
    if not TOKENS.exists():
        raise MetaError("Instagram/Facebook not connected — run: python -m gtc meta-login")
    return json.loads(TOKENS.read_text())


def login(client: httpx.Client | None = None) -> dict:
    """Exchanges META_USER_TOKEN (from Graph API Explorer) for a long-lived
    token, finds your Page + linked Instagram account and saves the Page token."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    app_id, secret = os.getenv("META_APP_ID", ""), os.getenv("META_APP_SECRET", "")
    short = os.getenv("META_USER_TOKEN", "")
    if not (app_id and secret and short):
        raise MetaError("Fill META_APP_ID, META_APP_SECRET and META_USER_TOKEN in .env first (SETUP.md step 6)")
    c = client or httpx.Client(timeout=60)
    long_user = _check(c.get(f"{graph()}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": secret,
        "fb_exchange_token": short}))["access_token"]
    pages = _check(c.get(f"{graph()}/me/accounts", params={
        "fields": "id,name,access_token,instagram_business_account{id,username}",
        "access_token": long_user})).get("data", [])
    want = os.getenv("META_PAGE_ID", "").strip()
    pages = [p for p in pages if not want or p["id"] == want]
    if not pages:
        raise MetaError("No Facebook Page found for this login (or META_PAGE_ID doesn't match)")
    page = next((p for p in pages if p.get("instagram_business_account")), pages[0])
    ig = page.get("instagram_business_account") or {}
    data = {"page_id": page["id"], "page_name": page["name"], "page_token": page["access_token"],
            "ig_user_id": ig.get("id"), "ig_username": ig.get("username")}
    TOKENS.parent.mkdir(parents=True, exist_ok=True)
    TOKENS.write_text(json.dumps(data))
    TOKENS.chmod(0o600)
    return {k: v for k, v in data.items() if k != "page_token"}


def _upload_bytes(c: httpx.Client, url: str, token: str, video: Path) -> None:
    size = video.stat().st_size
    with open(video, "rb") as f:
        r = c.post(url, content=f.read(), headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
            "Content-Type": "application/octet-stream"}, timeout=600)
    data = _check(r)
    if data.get("success") is False:
        raise MetaError(f"upload rejected: {data}")


def post_instagram(video: Path, caption: str, client: httpx.Client | None = None,
                   wait: float = 5.0, max_wait: float = 600) -> dict:
    cr = creds()
    if not cr.get("ig_user_id"):
        raise MetaError("No Instagram account is linked to the Facebook Page")
    c = client or httpx.Client(timeout=120)
    tok, ig = cr["page_token"], cr["ig_user_id"]
    cont = _check(c.post(f"{graph()}/{ig}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200],
        "share_to_feed": "true", "access_token": tok}))
    _upload_bytes(c, cont["uri"], tok, video)
    waited = 0.0
    while True:
        st = _check(c.get(f"{graph()}/{cont['id']}", params={
            "fields": "status_code,status", "access_token": tok}))
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise MetaError(f"Instagram processing failed: {st.get('status')}")
        if waited >= max_wait:
            raise MetaError("Instagram processing timed out")
        time.sleep(wait)
        waited += wait
    media = _check(c.post(f"{graph()}/{ig}/media_publish", data={
        "creation_id": cont["id"], "access_token": tok}))
    link = _check(c.get(f"{graph()}/{media['id']}", params={
        "fields": "permalink", "access_token": tok})).get("permalink")
    return {"id": media["id"], "url": link or f"https://instagram.com/{cr.get('ig_username', '')}"}


def post_facebook(video: Path, description: str, client: httpx.Client | None = None) -> dict:
    cr = creds()
    c = client or httpx.Client(timeout=120)
    tok, page = cr["page_token"], cr["page_id"]
    start = _check(c.post(f"{graph()}/{page}/video_reels", data={
        "upload_phase": "start", "access_token": tok}))
    _upload_bytes(c, start["upload_url"], tok, video)
    _check(c.post(f"{graph()}/{page}/video_reels", data={
        "upload_phase": "finish", "video_id": start["video_id"], "video_state": "PUBLISHED",
        "description": description[:5000], "access_token": tok}))
    return {"id": start["video_id"], "url": f"https://www.facebook.com/reel/{start['video_id']}"}


def delete_facebook(video_id: str, client: httpx.Client | None = None) -> None:
    cr = creds()
    _check((client or httpx.Client(timeout=60)).delete(
        f"{graph()}/{video_id}", params={"access_token": cr["page_token"]}))
