"""
ui/utils/conversation_store.py

Disk persistence for the chat list shown in the web UI, so conversations
survive browser refreshes and application restarts.

Storage: <project>/data/conversations.json   (override with STORE_PATH)

This is the UI's conversation *list* (names, pins, message transcripts).
It is separate from the assistant's semantic memory, which MemoryManager
owns (memory/history.json + FAISS index) and which this module never touches.

Pure Python — no Streamlit imports — so it is easy to test.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from utils.logger import logger

_ROOT = Path(__file__).resolve().parents[2]
STORE_PATH: Path = _ROOT / "data" / "conversations.json"

_MESSAGE_KEYS = ("role", "content", "decision", "timestamp")


def _clean_message(msg: dict) -> dict:
    """Keep only JSON-safe, persistent message fields."""
    return {k: msg.get(k, "") for k in _MESSAGE_KEYS}


def save(conversations: dict[str, dict], active_id: str | None, path: Path | None = None) -> None:
    """
    Atomically write all non-empty conversations to disk.
    Empty conversations are skipped so blank "Chat N" entries don't pile up.
    """
    store = path or STORE_PATH
    payload = {
        "active": active_id,
        "conversations": [
            {
                "id":       c["id"],
                "name":     c.get("name", "Chat"),
                "created":  c.get("created", ""),
                "pinned":   bool(c.get("pinned", False)),
                "messages": [_clean_message(m) for m in c.get("messages", [])],
            }
            for c in conversations.values()
            if c.get("messages")
        ],
    }
    try:
        store.parent.mkdir(parents=True, exist_ok=True)
        tmp = store.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp, store)          # atomic on Windows, macOS and Linux
    except Exception as exc:
        logger.exception(f"ConversationStore: could not save conversations: {exc}")


def load(path: Path | None = None) -> tuple[dict[str, dict], str | None]:
    """Return (conversations_by_id, active_id). Missing/corrupt file → empty."""
    store = path or STORE_PATH
    if not store.exists():
        return {}, None
    try:
        with open(store, "r", encoding="utf-8") as f:
            data = json.load(f)
        convs: dict[str, dict] = {}
        for c in data.get("conversations", []):
            convs[c["id"]] = {
                "id":       c["id"],
                "name":     c.get("name", "Chat"),
                "created":  c.get("created", ""),
                "pinned":   bool(c.get("pinned", False)),
                "messages": [_clean_message(m) for m in c.get("messages", [])],
            }
        return convs, data.get("active")
    except Exception as exc:
        backup = store.with_suffix(".json.corrupt")
        try:
            shutil.copyfile(store, backup)
        except Exception:
            pass
        logger.error(f"ConversationStore: unreadable file ({exc}); copy kept at {backup}.")
        return {}, None


def delete_all(path: Path | None = None) -> None:
    """Remove every saved conversation from disk."""
    store = path or STORE_PATH
    try:
        if store.exists():
            store.unlink()
    except Exception as exc:
        logger.exception(f"ConversationStore: could not delete store: {exc}")
