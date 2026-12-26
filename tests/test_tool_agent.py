from types import SimpleNamespace as NS

from core import tool_agent


def test_loop_runs_tool_then_answers(tmp_path, monkeypatch):
    call = NS(function=NS(name="write_file", arguments={"name": "a.txt", "content": "hi"}))
    replies = iter([NS(tool_calls=[call], content=""), NS(tool_calls=None, content="done")])

    class Fake:
        def __init__(self, **_): pass
        def chat(self, **_): return NS(message=next(replies))

    monkeypatch.setattr(tool_agent.ollama, "Client", Fake)
    assert tool_agent.run([{"role": "user", "content": "save hi"}], tmp_path, "m") == "done"
    assert (tmp_path / "a.txt").read_text() == "hi"


def test_files_cannot_escape_workspace(tmp_path):
    for name in ("../x", "/etc/passwd", "sub/x"):
        assert tool_agent.call_tool("read_file", {"name": name}, tmp_path).startswith("Tool error")


def test_calculator_tool(tmp_path):
    assert "360" in tool_agent.call_tool("calculate", {"expression": "(15/100)*2400"}, tmp_path)
