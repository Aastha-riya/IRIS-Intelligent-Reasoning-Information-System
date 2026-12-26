"""ChatGPT / Claude style screen: chat history on the left, centred conversation."""
import streamlit as st

import config.settings as cfg
from core import tool_agent
from ui.utils.prefs import get_pref

from ui.components.file_upload import render_file_upload
from ui.utils.session import (
    get_container, get_messages, list_conversations, new_conv, switch_conv, delete_conv,
    _active_conv_id, append_message,
)
from ui.views.chat import _handle_prompt, _render_history_with_actions

CSS = """<style>
.block-container {max-width: 820px; padding-bottom: 7rem;}
section[data-testid="stSidebar"] button {justify-content: flex-start; border: none;}
</style>"""


def render() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    folder = tool_agent.workspace(st.session_state["user"])

    active = _active_conv_id()
    with st.sidebar:
        st.markdown("### IRIS")
        if st.button("＋ New chat", use_container_width=True):
            if get_messages():
                new_conv()
            st.rerun()
        for conv in list_conversations():
            if not conv["messages"]:
                continue
            title, remove = st.columns([5, 1])
            kind = "primary" if conv["id"] == active else "secondary"
            if title.button(conv["name"][:28], key=f"c_{conv['id']}", type=kind, use_container_width=True):
                switch_conv(conv["id"])
                st.rerun()
            if remove.button("✕", key=f"d_{conv['id']}"):
                delete_conv(conv["id"])
                st.rerun()
        st.divider()
        st.caption(f"Signed in as {st.session_state['user']}")
        outputs = sorted(p for p in folder.iterdir() if p.is_file())
        if outputs:
            st.caption("Your files")
            for f in outputs:
                st.download_button(f.name, f.read_bytes(), f.name, key=f"f_{f.name}")
        classic = False
        if st.session_state.get("is_admin"):
            classic = st.toggle("Classic mode (shared memory)", key="classic")
            st.toggle("Advanced pages", key="advanced")
        if st.button("Log out", use_container_width=True):
            st.session_state.clear()
            st.rerun()

    messages = get_messages()
    if not messages:
        st.markdown("<h2 style='text-align:center;padding-top:20vh'>How can I help you today?</h2>",
                    unsafe_allow_html=True)
    elif classic:
        _render_history_with_actions(messages)
    else:
        for m in messages:
            st.chat_message(m["role"]).markdown(m["content"])

    if classic:
        with st.popover("📎 Attach"):
            files = render_file_upload()
        pending = st.session_state.pop("_regen_prompt", None)
        prompt = st.chat_input("Message IRIS") or pending
        if prompt:
            _handle_prompt(get_container(), prompt, files)
        return

    with st.popover("📎 Attach"):
        uploads = st.file_uploader("Text files", accept_multiple_files=True,
                                   type=["txt", "md", "csv", "json", "py"])
        for up in uploads or []:
            (folder / up.name.replace("\\", "/").split("/")[-1]).write_bytes(up.getvalue())

    prompt = st.chat_input("Message IRIS")
    if not prompt:
        return
    st.chat_message("user").markdown(prompt)
    append_message("user", prompt)
    with st.chat_message("assistant"):
        with st.status("Working...") as status:
            def step(name, args, result):
                st.markdown(f"**{name}**")
                st.code(f"{str(args)[:300]}\n→ {result[:500]}")
            try:
                reply = tool_agent.run(get_messages(), folder, get_pref("model") or cfg.DEFAULT_MODEL, step)
                status.update(label="Done", state="complete")
            except Exception as exc:
                reply = f"⚠️ Could not get a reply from Ollama: {exc}"
                status.update(label="Failed", state="error")
        st.markdown(reply)
    append_message("assistant", reply)
    st.rerun()
