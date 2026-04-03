import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from shell_agent_q.ai.tools import (
    _tool_list_directory,
    _tool_read_file,
    _tool_run_command,
    _tool_write_file,
    dispatch_tools,
)


def test_read_file_success(tmp_path):
    f = tmp_path / "hello.txt"
    f.write_text("hello world")
    result = _tool_read_file(str(f))
    assert result == "hello world"


def test_read_file_not_found():
    result = _tool_read_file("/nonexistent/path/file.txt")
    assert result.startswith("Error: file not found")


def test_list_directory(tmp_path):
    (tmp_path / "a.py").write_text("")
    (tmp_path / "b.txt").write_text("")
    (tmp_path / ".hidden").write_text("")
    result = _tool_list_directory(str(tmp_path))
    assert "a.py" in result
    assert "b.txt" in result
    assert ".hidden" not in result


def test_list_directory_show_hidden(tmp_path):
    (tmp_path / ".hidden").write_text("")
    result = _tool_list_directory(str(tmp_path), show_hidden=True)
    assert ".hidden" in result


def test_list_directory_not_found():
    result = _tool_list_directory("/no/such/dir")
    assert result.startswith("Error:")


def test_run_command_safe():
    result = _tool_run_command("echo hello")
    assert "hello" in result


def test_run_command_blocked_rm():
    result = _tool_run_command("rm -rf /")
    assert result.startswith("Error: command blocked")


def test_run_command_blocked_sudo():
    result = _tool_run_command("sudo apt-get install vim")
    assert result.startswith("Error: command blocked")


def test_run_command_timeout():
    result = _tool_run_command("sleep 100", timeout_seconds=1)
    assert "timed out" in result


def test_write_file(tmp_path):
    path = str(tmp_path / "out.sh")
    result = _tool_write_file(path, "#!/bin/bash\necho hi\n")
    assert "Written" in result
    assert Path(path).read_text() == "#!/bin/bash\necho hi\n"


def test_dispatch_tools_routes_correctly(tmp_path):
    f = tmp_path / "test.txt"
    f.write_text("dispatch test")

    block = MagicMock()
    block.type = "tool_use"
    block.name = "read_file"
    block.id = "toolu_123"
    block.input = {"path": str(f)}

    final = MagicMock()
    final.content = [block]

    results = dispatch_tools(final)
    assert len(results) == 1
    assert results[0]["tool_use_id"] == "toolu_123"
    assert "dispatch test" in results[0]["content"]
    assert results[0]["is_error"] is False


def test_dispatch_tools_unknown_tool():
    block = MagicMock()
    block.type = "tool_use"
    block.name = "unknown_tool_xyz"
    block.id = "toolu_999"
    block.input = {}

    final = MagicMock()
    final.content = [block]

    results = dispatch_tools(final)
    assert results[0]["is_error"] is True
    assert "unknown tool" in results[0]["content"]
