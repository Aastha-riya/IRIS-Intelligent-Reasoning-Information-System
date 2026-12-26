"""
ui/utils/session.py

Session state management for the IRIS Streamlit UI.

The Container (with all models) is built exactly once and stored in
st.session_state["iris_container"]. Every Streamlit rerun reuses the
same objects — no re-loading models on every keystroke.

Conversation model:
    Each conversation is a dict:
    {
        "id":       str (uuid),
        "name":     str,
        "messages": list[{role, content, decision, timestamp}],
        "created":  str (ISO timestamp),
    }

All conversations live in st.session_state["conversations"].
The active conversation ID is st.session_state["active_conv_id"].
"""

from __future__ import annotations

import re
import threading
import uuid
from datetime import datetime

import streamlit as st

from ui.utils import conversation_store


# ── Container ─────────────────────────────────────────────────────────────────

@st.cache_resource(show_spinner="🔧 Initialising IRIS — loading models...")
def _build_container():
    """Build the Container once per server process (shared by all browser tabs)."""
    from app.startup import Startup
    return Startup.initialize()


@st.cache_resource(show_spinner=False)
def get_run_lock() -> threading.Lock:
    """One lock so two browser tabs never run the agent / write memory at once."""
    return threading.Lock()


def get_container():
    """
    Return the IRIS Container.

    It is created once per server process (st.cache_resource), so refreshing
    the page or opening a second tab does not reload the embedding model or
    the FAISS index.
    """
    return _build_container()


@st.cache_data(ttl=10, show_spinner=False)
def get_ollama_status(model: str) -> tuple[bool, str]:
    """Cached (ok, message) health check of the Ollama server + model."""
    from brain.ollama_health import check_ollama
    return check_ollama(model)


# ── Agent status ──────────────────────────────────────────────────────────────

def get_agent_status() -> str:
    """Return the current agent status string ('idle', 'running', etc.)."""
    try:
        return get_container().agent.status.value
    except Exception:
        return "offline"


def get_thinking_stage() -> str:
    """Return the current thinking stage label (set during agent execution)."""
    return st.session_state.get("thinking_stage", "")


def set_thinking_stage(stage: str) -> None:
    st.session_state["thinking_stage"] = stage


# ── Conversation management ───────────────────────────────────────────────────

def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _store_path():
    """The first (admin) account keeps the original file; others get their own."""
    user = st.session_state.get("user")
    return conversation_store.STORE_PATH.with_name(f"conversations_{user}.json") if user and not st.session_state.get("is_admin") else None


def _all_conversations() -> dict[str, dict]:
    """Return the full conversations dict, loading saved chats on first use."""
    if "conversations" not in st.session_state:
        convs, active = conversation_store.load(_store_path())
        st.session_state["conversations"] = convs
        if active in convs:
            st.session_state["active_conv_id"] = active
    return st.session_state["conversations"]


def persist_conversations() -> None:
    """Write all conversations to disk. Call after any in-place change."""
    conversation_store.save(
        _all_conversations(), st.session_state.get("active_conv_id"), _store_path()
    )


def clear_all_conversations() -> None:
    """Delete every conversation, in this session and on disk."""
    st.session_state["conversations"] = {}
    st.session_state.pop("active_conv_id", None)
    conversation_store.delete_all(_store_path())


def _active_conv_id() -> str:
    """Return the active conversation ID, creating one if none exists."""
    convs = _all_conversations()
    if "active_conv_id" not in st.session_state or \
       st.session_state["active_conv_id"] not in convs:
        new_conv()
    return st.session_state["active_conv_id"]


def new_conv(name: str = "") -> str:
    """
    Create a new empty conversation and make it active.
    Returns the new conversation ID.
    """
    conv_id = str(uuid.uuid4())
    convs   = _all_conversations()
    count   = len(convs) + 1
    convs[conv_id] = {
        "id":       conv_id,
        "name":     name or f"Chat {count}",
        "messages": [],
        "created":  _now(),
    }
    st.session_state["active_conv_id"] = conv_id
    persist_conversations()
    return conv_id


def get_active_conv() -> dict:
    """Return the active conversation dict."""
    return _all_conversations()[_active_conv_id()]


def get_messages() -> list[dict]:
    """Return the message list for the active conversation."""
    return get_active_conv()["messages"]


def append_message(
    role:     str,
    content:  str,
    decision: str = "",
) -> None:
    """Append a message to the active conversation and save it to disk."""
    conv = get_active_conv()
    # First user message names a default-named chat ("Chat 3" → its opening words)
    if role == "user" and not conv["messages"] and re.fullmatch(r"Chat \d+", conv["name"]):
        title = " ".join(content.split())[:40].strip()
        if title:
            conv["name"] = title
    conv["messages"].append({
        "role":      role,
        "content":   content,
        "decision":  decision,
        "timestamp": _now(),
    })
    persist_conversations()


def clear_chat() -> None:
    """Clear messages from the active conversation (keeps the conversation)."""
    get_active_conv()["messages"] = []
    persist_conversations()


def delete_conv(conv_id: str) -> None:
    """Delete a conversation. If it was active, switch to a new one."""
    convs = _all_conversations()
    convs.pop(conv_id, None)
    if st.session_state.get("active_conv_id") == conv_id:
        if convs:
            st.session_state["active_conv_id"] = next(iter(convs))
        else:
            new_conv()
    persist_conversations()


def rename_conv(conv_id: str, new_name: str) -> None:
    """Rename a conversation."""
    convs = _all_conversations()
    if conv_id in convs:
        convs[conv_id]["name"] = new_name.strip() or convs[conv_id]["name"]
        persist_conversations()


def switch_conv(conv_id: str) -> None:
    """Switch to an existing conversation."""
    if conv_id in _all_conversations():
        st.session_state["active_conv_id"] = conv_id
        persist_conversations()


def list_conversations() -> list[dict]:
    """
    Return all conversations sorted by:
    1. Pinned conversations first
    2. Then by creation time, newest first.
    """
    newest_first = sorted(
        _all_conversations().values(), key=lambda c: c["created"], reverse=True
    )
    return sorted(newest_first, key=lambda c: not c.get("pinned", False))


def pin_conv(conv_id: str) -> None:
    """Toggle the pinned status of a conversation."""
    convs = _all_conversations()
    if conv_id in convs:
        convs[conv_id]["pinned"] = not convs[conv_id].get("pinned", False)
        persist_conversations()


def search_conversations(query: str) -> list[dict]:
    """
    Return conversations whose name or message content contains the query.
    Case-insensitive.
    """
    q = query.lower().strip()
    if not q:
        return list_conversations()

    results = []
    for conv in _all_conversations().values():
        # Match on conversation name
        if q in conv["name"].lower():
            results.append(conv)
            continue
        # Match on any message content
        if any(q in m.get("content", "").lower() for m in conv["messages"]):
            results.append(conv)

    return sorted(results, key=lambda c: c["created"], reverse=True)


# ── Legacy helpers (Phase 1 compatibility) ───────────────────────────────────

def get_chat_history() -> list[dict]:
    """Alias for get_messages() — kept for backward compatibility."""
    return get_messages()


# ── Page / theme state ────────────────────────────────────────────────────────

def get_active_page() -> str:
    return st.session_state.get("active_page", "Chat")


def set_active_page(page: str) -> None:
    st.session_state["active_page"] = page


def get_theme() -> str:
    return st.session_state.get("theme", "dark")


def toggle_theme() -> None:
    current = get_theme()
    st.session_state["theme"] = "light" if current == "dark" else "dark"
