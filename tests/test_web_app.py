"""
tests/test_web_app.py

Integration tests for running IRIS as a web application.

What is REAL here: Container, AutonomousAgent, LLM, MemoryManager, FAISS
vector store, JSON storage, conversation store, and the Streamlit UI
(driven with streamlit.testing.AppTest).

What is FAKED: only the two things that need a network/GPU —
    * the Ollama server  (ollama.Client)
    * the sentence-transformers embedding model

So these tests prove the wiring, persistence and error handling. They do not
prove the quality of a real model's answers or real semantic similarity.

Run from the project root:   python -m pytest tests/test_web_app.py -q
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import types
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

pytest.importorskip("faiss")
pytest.importorskip("ollama")
pytest.importorskip("streamlit")


# ── Fakes ─────────────────────────────────────────────────────────────────────

class FakeSentenceTransformer:
    """Deterministic bag-of-words hashing embedder (384-d, L2-normalised)."""

    def __init__(self, *_a, **_k) -> None: ...

    def encode(self, texts, convert_to_numpy=True, **_k):
        out = np.zeros((len(texts), 384), dtype="float32")
        for i, t in enumerate(texts):
            for w in re.findall(r"\w+", t.lower()):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 384] += 1.0
            n = np.linalg.norm(out[i])
            if n:
                out[i] /= n
        return out


class FakeOllama:
    """Shared state for the fake Ollama server."""
    up: bool = True
    models: list[str] = ["llama3.2:latest"]
    reply: str = "Fake IRIS reply."
    calls: list[dict] = []


class FakeClient:
    def __init__(self, host: str | None = None, **_k) -> None:
        self.host = host

    def list(self):
        if not FakeOllama.up:
            raise ConnectionError("connection refused")
        return {"models": [{"model": m} for m in FakeOllama.models]}

    def chat(self, model, messages, **_k):
        if not FakeOllama.up:
            raise ConnectionError("connection refused")
        FakeOllama.calls.append({"model": model, "messages": messages})
        return {"message": {"role": "assistant", "content": FakeOllama.reply}}


class _Silent:
    """Stand-in for Speaker / Listener (no audio hardware in tests)."""
    def speak(self, *_a, **_k): ...
    def stop(self): ...
    def listen(self): return ""


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Isolated working dir + fake Ollama + fake embedder."""
    monkeypatch.chdir(tmp_path)

    try:
        import sentence_transformers  # noqa: F401
    except ImportError:               # not installed in this environment
        monkeypatch.setitem(
            sys.modules, "sentence_transformers",
            types.SimpleNamespace(SentenceTransformer=FakeSentenceTransformer),
        )
    import memory.embeddings as emb
    monkeypatch.setattr(emb, "SentenceTransformer", FakeSentenceTransformer)

    import ollama
    monkeypatch.setattr(ollama, "Client", FakeClient)

    import app.container as cont
    monkeypatch.setattr(cont, "Speaker", _Silent)
    monkeypatch.setattr(cont, "Listener", _Silent)

    from ui.utils import conversation_store
    monkeypatch.setattr(conversation_store, "STORE_PATH", tmp_path / "data" / "conversations.json")

    FakeOllama.up = True
    FakeOllama.models = ["llama3.2:latest"]
    FakeOllama.reply = "Fake IRIS reply."
    FakeOllama.calls = []
    return tmp_path


def _container():
    from app.container import Container
    return Container()


def _history(tmp: Path) -> list[dict]:
    return json.loads((tmp / "memory" / "history.json").read_text(encoding="utf-8"))


# ── Backend: LLM + memory wiring ──────────────────────────────────────────────

def test_message_reaches_llm_and_exchange_is_saved(env):
    c = _container()
    result = c.agent.run("tell me about the moon")

    assert result.succeeded()
    assert result.output == "Fake IRIS reply."
    sent = FakeOllama.calls[-1]
    assert sent["model"] == "llama3.2"
    assert sent["messages"][0]["role"] == "system"                 # system prompt
    assert sent["messages"][-1] == {"role": "user", "content": "tell me about the moon"}

    turns = _history(env)
    assert len(turns) == 1 and turns[0]["user"] == "tell me about the moon"
    assert c.memory_manager._vector_store.size() == 1


def test_direct_answer_is_not_stored_twice(env):
    """One exchange → exactly one vector (no extra '[AGENT SUCCESS]' duplicate)."""
    c = _container()
    c.agent.run("tell me about the moon")
    assert c.memory_manager._vector_store.size() == 1


def test_identical_exchange_not_saved_twice(env):
    c = _container()
    c.memory_manager.save_conversation("hi", "hello")
    c.memory_manager.save_conversation("hi", "hello")
    assert len(_history(env)) == 1
    assert c.memory_manager._vector_store.size() == 1


def test_store_memory_skips_exact_duplicates(env):
    mm = _container().memory_manager
    mm.store_memory("fact: the sky is blue")
    mm.store_memory("fact: the sky is blue")
    assert mm._vector_store.size() == 1


def test_previous_turns_are_sent_as_context(env):
    c = _container()
    c.agent.run("my favourite colour is teal")
    c.agent.run("what do you know about colours")
    msgs = FakeOllama.calls[-1]["messages"]
    assert any("favourite colour is teal" in m["content"] for m in msgs)


def test_semantic_retrieval_finds_stored_memory(env):
    mm = _container().memory_manager
    mm.save_conversation("my dog is called Biscuit", "Nice name for a dog!")
    found = mm.retrieve_memory("my dog is called Biscuit")
    assert found and "Biscuit" in found[0].text


def test_uploaded_file_text_is_not_saved_to_memory(env):
    import config.settings as cfg
    c = _container()
    prompt = (f"{cfg.FILE_CONTEXT_PREFIX}\n\nSECRET_FILE_BODY - delete 2+2 "
              + cfg.FILE_CONTEXT_SEPARATOR + "what does the file say about the moon")
    c.agent.run(prompt)

    # The model still sees the file ...
    assert "SECRET_FILE_BODY" in FakeOllama.calls[-1]["messages"][-1]["content"]
    # ... but memory only keeps the question.
    saved = _history(env)[0]["user"]
    assert "SECRET_FILE_BODY" not in saved and "about the moon" in saved


def test_selected_model_is_used(env):
    c = _container()
    c.llm.set_model("mistral")
    c.agent.run("tell me about the sun")
    assert FakeOllama.calls[-1]["model"] == "mistral"


def test_questions_with_hyphens_slashes_reach_the_llm(env):
    """Regression: any '-' or '/' used to route to the calculator -> 'Invalid expression.'"""
    c = _container()
    for q in ("explain state-of-the-art models", "what is TCP/IP", "give me information about whales"):
        FakeOllama.calls.clear()
        r = c.agent.run(q)
        assert r.succeeded() and r.output == "Fake IRIS reply.", q
        assert FakeOllama.calls, f"LLM was not called for: {q}"


def test_calculator_still_works_and_is_safe(env):
    from tools.calculator import Calculator
    calc = Calculator()
    assert calc.execute("calculate 6 * 7") == "42"
    assert calc.execute("calculate 15% of 2400") == "360"
    assert calc.execute("10 / 4") == "2.5"
    assert calc.execute("calculate 1 / 0") == "Error: Division by zero."
    assert not calc.can_handle("__import__('os').system('echo hi')")
    assert not calc.can_handle("what is state-of-the-art")
    assert calc.execute("calculate 9 ** 99999") == "Invalid expression."


def test_agent_routing_ignores_uploaded_file_text(env):
    import config.settings as cfg
    from core.agent import AutonomousAgent, DecisionType
    agent = AutonomousAgent()
    uploaded = f"{cfg.FILE_CONTEXT_PREFIX}\n\nplease delete 5 - 3 and write build{cfg.FILE_CONTEXT_SEPARATOR}hello there friend"
    assert agent._reason(uploaded) == DecisionType.DIRECT
    assert not agent._is_destructive(uploaded)
    assert not agent._is_destructive("tell me some information")
    assert agent._is_destructive("delete all my files")


# ── Backend: error handling ───────────────────────────────────────────────────

def test_ollama_down_gives_clear_error_and_saves_nothing(env):
    FakeOllama.up = False
    c = _container()
    result = c.agent.run("tell me about the moon")

    assert not result.succeeded()
    assert "Cannot reach Ollama" in result.error
    assert result.iterations == 1                       # no pointless retries
    assert _history(env) == []                          # nothing saved
    assert c.memory_manager._vector_store.size() == 0   # nothing "learned"


def test_missing_model_tells_user_to_pull_it(env):
    FakeOllama.models = ["other:latest"]
    c = _container()
    result = c.agent.run("tell me about the moon")
    # chat() succeeds against the fake, so check the health check directly:
    from brain.llm import check_ollama
    ok, msg = check_ollama("llama3.2")
    assert not ok and "ollama pull llama3.2" in msg
    assert result.succeeded()   # (fake chat does not enforce installed models)


def test_health_check_ok(env):
    from brain.llm import check_ollama
    ok, msg = check_ollama("llama3.2")
    assert ok, msg


def test_empty_model_reply_is_an_error(env):
    FakeOllama.reply = "   "
    c = _container()
    result = c.agent.run("tell me about the moon")
    assert not result.succeeded() and "empty response" in result.error
    assert _history(env) == []


# ── Persistence across restarts ───────────────────────────────────────────────

def test_memory_survives_restart(env):
    c1 = _container()
    c1.agent.run("remember that my cat is called Miso")

    c2 = _container()                      # fresh Container == application restart
    assert len(c2.memory_manager._history) == 1
    assert c2.memory_manager._vector_store.size() == 1
    assert "Miso" in c2.memory_manager.load_history()[0]["content"]


def test_conversation_store_roundtrip_and_skips_empty(env):
    from ui.utils import conversation_store as cs
    convs = {
        "a": {"id": "a", "name": "First", "created": "2026-01-01 10:00:00", "pinned": True,
              "messages": [{"role": "user", "content": "hi", "decision": "", "timestamp": "t",
                            "_workflow_result": object()}]},
        "b": {"id": "b", "name": "Empty", "created": "2026-01-02 10:00:00", "messages": []},
    }
    cs.save(convs, "a")
    loaded, active = cs.load()
    assert active == "a" and list(loaded) == ["a"] and loaded["a"]["pinned"] is True
    assert "_workflow_result" not in loaded["a"]["messages"][0]


def test_corrupt_conversation_file_is_kept_and_ignored(env):
    from ui.utils import conversation_store as cs
    cs.STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    cs.STORE_PATH.write_text("{ not json", encoding="utf-8")
    assert cs.load() == ({}, None)
    assert cs.STORE_PATH.with_suffix(".json.corrupt").exists()


# ── Streamlit UI (AppTest) ────────────────────────────────────────────────────

@pytest.fixture
def ui(env, monkeypatch):
    from streamlit.testing.v1 import AppTest
    import streamlit as st

    st.cache_resource.clear()
    st.cache_data.clear()
    monkeypatch.setattr(os, "chdir", lambda *_a, **_k: None)   # keep tmp cwd

    def new_session():
        at = AppTest.from_file(str(ROOT / "ui" / "app.py"), default_timeout=90)
        at.session_state["user"] = "tester"       # already logged in
        at.session_state["is_admin"] = True
        at.session_state["advanced"] = True       # the original full interface
        at.run()
        return at

    return new_session


def _chat_texts(at) -> list[str]:
    return [md.value for m in at.chat_message for md in m.markdown]


def test_ui_loads_chat_page_without_errors(ui):
    at = ui()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.chat_input) == 1


def test_ui_chat_roundtrip_and_restart_persistence(ui, env):
    import streamlit as st

    at = ui()
    at.chat_input[0].set_value("hello iris").run(timeout=90)
    assert not at.exception, [e.value for e in at.exception]
    texts = _chat_texts(at)
    assert "hello iris" in texts and "Fake IRIS reply." in texts

    # Saved to disk, named after the first message
    saved = json.loads((env / "data" / "conversations.json").read_text(encoding="utf-8"))
    assert saved["conversations"][0]["name"] == "hello iris"
    assert [m["role"] for m in saved["conversations"][0]["messages"]] == ["user", "assistant"]

    # "Restart": drop cached container and open a brand-new browser session
    st.cache_resource.clear()
    at2 = ui()
    assert not at2.exception, [e.value for e in at2.exception]
    texts2 = _chat_texts(at2)
    assert "hello iris" in texts2 and "Fake IRIS reply." in texts2
    assert len(_history(env)) == 1          # backend memory also survived


def test_ui_shows_useful_error_when_ollama_is_down(ui, env):
    FakeOllama.up = False
    at = ui()
    at.chat_input[0].set_value("hello iris").run(timeout=90)
    assert not at.exception, [e.value for e in at.exception]
    assert any("Cannot reach Ollama" in t for t in _chat_texts(at))   # visible in the chat
    assert any("unavailable" in m.value for m in at.sidebar.markdown)  # sidebar status
    assert _history(env) == []              # failed request not memorised
    saved = json.loads((env / "data" / "conversations.json").read_text(encoding="utf-8"))
    assert saved["conversations"][0]["messages"][-1]["decision"] == "error"


def test_ui_new_chat_and_clear_all(ui, env):
    at = ui()
    at.chat_input[0].set_value("first question").run(timeout=90)
    next(b for b in at.sidebar.button if "New Chat" in b.label).click().run(timeout=90)
    assert not at.exception
    assert "first question" not in _chat_texts(at)           # fresh empty chat
    saved = json.loads((env / "data" / "conversations.json").read_text(encoding="utf-8"))
    assert len(saved["conversations"]) == 1                   # old chat kept, empty one not stored
