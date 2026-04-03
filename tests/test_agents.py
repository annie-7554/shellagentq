from __future__ import annotations

import sys
from unittest.mock import MagicMock, patch

import pytest


def test_format_tool_label_read():
    from shell_agent_q.agents.runner import _format_tool_label
    assert _format_tool_label("Read", {"file_path": "/some/path/foo.py"}) == "Read → foo.py"


def test_format_tool_label_edit():
    from shell_agent_q.agents.runner import _format_tool_label
    assert _format_tool_label("Edit", {"file_path": "/a/b/bar.py"}) == "Edit → bar.py"


def test_format_tool_label_bash_short():
    from shell_agent_q.agents.runner import _format_tool_label
    label = _format_tool_label("Bash", {"command": "git status"})
    assert label == "Bash: git status"


def test_format_tool_label_bash_truncation():
    from shell_agent_q.agents.runner import _format_tool_label
    long_cmd = "x" * 100
    label = _format_tool_label("Bash", {"command": long_cmd})
    assert label.startswith("Bash: ")
    assert "..." in label
    assert len(label) < 80


def test_format_tool_label_glob():
    from shell_agent_q.agents.runner import _format_tool_label
    assert _format_tool_label("Glob", {"pattern": "**/*.py"}) == "Glob: **/*.py"


def test_format_tool_label_web_search():
    from shell_agent_q.agents.runner import _format_tool_label
    label = _format_tool_label("WebSearch", {"query": "python asyncio tutorial"})
    assert "WebSearch" in label
    assert "python asyncio" in label


def test_format_tool_label_unknown():
    from shell_agent_q.agents.runner import _format_tool_label
    assert _format_tool_label("SomeFutureTool", {"x": "y"}) == "SomeFutureTool"


def test_check_sdk_available_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "claude_agent_sdk", None)
    import importlib
    import shell_agent_q.agents.runner as runner_mod
    importlib.reload(runner_mod)
    with patch.object(runner_mod, "print_error"):
        result = runner_mod._check_sdk_available()
    assert result is False


def test_run_agent_returns_empty_when_sdk_missing():
    with patch("shell_agent_q.agents.runner._check_sdk_available", return_value=False):
        from shell_agent_q.agents.runner import run_agent
        result = run_agent("do something")
    assert result == ""
