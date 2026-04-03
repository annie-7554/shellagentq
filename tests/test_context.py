from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from shell_agent_q.ai.context import TerminalContext, _read_shell_history, capture


def test_terminal_context_to_system_prompt_block():
    ctx = TerminalContext(
        cwd="/home/user/project",
        shell="zsh",
        os_info="macOS 14.0 (arm64)",
        history=["git status", "ls -la", "python main.py"],
        env_vars={"VIRTUAL_ENV": "/home/user/.venvs/myenv"},
    )
    block = ctx.to_system_prompt_block()
    assert "<terminal_context>" in block
    assert "cwd: /home/user/project" in block
    assert "shell: zsh" in block
    assert "git status" in block
    assert "myenv" in block  # virtualenv basename


def test_read_shell_history_zsh(tmp_path):
    zsh_hist = tmp_path / ".zsh_history"
    zsh_hist.write_text(
        ": 1700000000:0;git status\n"
        ": 1700000001:0;ls -la\n"
        ": 1700000002:0;python main.py\n"
    )
    with patch("shell_agent_q.ai.context.Path") as mock_path_cls:
        mock_home = MagicMock()
        mock_path_cls.home.return_value = mock_home
        mock_home.__truediv__ = lambda self, x: zsh_hist if x == ".zsh_history" else tmp_path / x
        result = _read_shell_history("zsh", 10)
    assert "git status" in result
    assert "python main.py" in result


def test_read_shell_history_bash(tmp_path):
    bash_hist = tmp_path / ".bash_history"
    bash_hist.write_text("echo hello\ngit log\ncat README.md\n")
    with patch("shell_agent_q.ai.context.Path") as mock_path_cls:
        mock_home = MagicMock()
        mock_path_cls.home.return_value = mock_home
        mock_home.__truediv__ = lambda self, x: bash_hist if x == ".bash_history" else tmp_path / x
        result = _read_shell_history("bash", 10)
    assert "git log" in result
    assert "echo hello" in result


def test_read_shell_history_limit(tmp_path):
    bash_hist = tmp_path / ".bash_history"
    commands = [f"cmd_{i}" for i in range(100)]
    bash_hist.write_text("\n".join(commands) + "\n")
    with patch("shell_agent_q.ai.context.Path") as mock_path_cls:
        mock_home = MagicMock()
        mock_path_cls.home.return_value = mock_home
        mock_home.__truediv__ = lambda self, x: bash_hist if x == ".bash_history" else tmp_path / x
        result = _read_shell_history("bash", 10)
    assert len(result) == 10
    assert result[-1] == "cmd_99"


def test_read_shell_history_missing_file():
    result = _read_shell_history("zsh", 50)
    # Should return empty list without raising
    assert isinstance(result, list)
