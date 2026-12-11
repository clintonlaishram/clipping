"""Loads settings.yaml and .env secrets."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

import yaml
from dotenv import load_dotenv

from . import ROOT


@dataclass
class Secrets:
    telegram_token: str = ""
    review_chat_id: int | None = None
    allowed_user_ids: set[int] = field(default_factory=set)
    anthropic_api_key: str = ""
    pixabay_key: str = ""


@lru_cache
def settings() -> dict:
    with open(ROOT / "config" / "settings.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache
def secrets() -> Secrets:
    load_dotenv(ROOT / ".env")
    chat = os.getenv("TELEGRAM_REVIEW_CHAT_ID", "").strip()
    users = os.getenv("TELEGRAM_ALLOWED_USER_IDS", "")
    return Secrets(
        telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        review_chat_id=int(chat) if chat else None,
        allowed_user_ids={int(u) for u in users.replace(" ", "").split(",") if u},
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
        pixabay_key=os.getenv("PIXABAY_API_KEY", "").strip(),
    )
