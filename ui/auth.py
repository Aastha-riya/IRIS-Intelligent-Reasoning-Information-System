"""Login / sign-up page. Accounts live in data/users.json as salted PBKDF2 hashes."""
import hashlib, hmac, json, os, re, secrets, time
from pathlib import Path

import streamlit as st
import config.settings  # noqa: F401  (loads .env)

USERS = Path(__file__).resolve().parents[1] / "data" / "users.json"


def _load() -> dict:
    # A damaged file raises on purpose, so accounts are never silently overwritten.
    return json.loads(USERS.read_text(encoding="utf-8")) if USERS.exists() else {}


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000).hex()


def require_login() -> None:
    """Stop the script here until the visitor has logged in."""
    if st.session_state.get("user"):
        return
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.markdown("<h1 style='text-align:center'>IRIS</h1>", unsafe_allow_html=True)
        login, signup = st.tabs(["Log in", "Sign up"])
        with login, st.form("login"):
            name = st.text_input("Username").strip().lower()
            pw = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", use_container_width=True):
                user = _load().get(name)
                if user and hmac.compare_digest(user["hash"], _hash(pw, user["salt"])):
                    st.session_state["user"] = name
                    st.session_state["is_admin"] = user["admin"]
                    st.rerun()
                time.sleep(2)  # slow down guessing
                st.error("Wrong username or password.")
        with signup, st.form("signup"):
            new = st.text_input("Choose a username").strip().lower()
            pw1 = st.text_input("Choose a password (8+ characters)", type="password")
            code = st.text_input("Invite code", type="password")
            if st.form_submit_button("Create account", use_container_width=True):
                invite = os.getenv("IRIS_PASSWORD", "")
                users = _load()
                if not invite:
                    st.error("Set IRIS_PASSWORD in .env to enable sign-up.")
                elif not hmac.compare_digest(code.encode(), invite.encode()):
                    time.sleep(2)
                    st.error("Wrong invite code.")
                elif not re.fullmatch(r"[a-z0-9_]{3,20}", new) or new in users:
                    st.error("Use a free username: 3-20 letters, numbers or _.")
                elif len(pw1) < 8:
                    st.error("Password is too short.")
                else:
                    salt = secrets.token_hex(16)
                    users[new] = {"salt": salt, "hash": _hash(pw1, salt), "admin": not users}
                    USERS.parent.mkdir(exist_ok=True)
                    USERS.write_text(json.dumps(users, indent=2), encoding="utf-8")
                    st.success("Account created. Now log in.")
    st.stop()
