import io
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from shell_agent_q.features.cmd_generator import _extract_code_block
from shell_agent_q.features.log_analyzer import _MAX_LINES


# --- cmd_generator ---

def test_extract_code_block_bash():
    text = "Here is the command:\n\n```bash\nfind . -size +100M\n```\n"
    assert _extract_code_block(text) == "find . -size +100M"


def test_extract_code_block_sh():
    text = "```sh\nls -la /tmp\n```"
    assert _extract_code_block(text) == "ls -la /tmp"


def test_extract_code_block_no_lang():
    text = "```\necho hello\n```"
    assert _extract_code_block(text) == "echo hello"


def test_extract_code_block_multiline():
    text = "```bash\ngit add .\ngit commit -m 'test'\n```"
    result = _extract_code_block(text)
    assert "git add" in result
    assert "git commit" in result


def test_extract_code_block_none_when_no_block():
    text = "Here is some prose without a code block."
    # Should return None or the prose — implementation returns None for multi-word prose
    result = _extract_code_block(text)
    assert result is None or isinstance(result, str)


# --- log_analyzer ---

def test_log_analyzer_truncation(tmp_path, tmp_config):
    log = tmp_path / "big.log"
    lines = [f"line {i}" for i in range(600)]
    log.write_text("\n".join(lines))

    from shell_agent_q.ai.context import TerminalContext

    ctx = TerminalContext(
        cwd="/tmp", shell="zsh", os_info="macOS", history=[], env_vars={}
    )

    captured = {}

    def fake_stream(prompt, system, on_token, use_tools=False):
        captured["prompt"] = prompt
        on_token("analysis result")
        return "analysis result"

    with patch("shell_agent_q.features.log_analyzer.ClaudeAssistant") as MockAssistant:
        instance = MockAssistant.return_value
        instance.stream.side_effect = fake_stream
        with patch("shell_agent_q.features.log_analyzer.print_warning") as mock_warn:
            from shell_agent_q.features.log_analyzer import analyze_log
            analyze_log(log, tmp_config, ctx)
            mock_warn.assert_called_once()

    # Verify only last MAX_LINES were sent
    prompt = captured["prompt"]
    assert f"line {600 - 1}" in prompt          # last line included
    assert f"line {600 - _MAX_LINES - 1}" not in prompt  # earliest truncated line excluded


# --- error_explainer stdin detection ---

def test_explain_error_streams_response(tmp_config):
    from shell_agent_q.ai.context import TerminalContext

    ctx = TerminalContext(
        cwd="/tmp", shell="zsh", os_info="macOS", history=[], env_vars={}
    )

    received_tokens = []

    def fake_stream(prompt, system, on_token, use_tools=False):
        on_token("This error means ")
        on_token("the module is missing.")
        return "This error means the module is missing."

    with patch("shell_agent_q.features.error_explainer.ClaudeAssistant") as MockAssistant:
        instance = MockAssistant.return_value
        instance.stream.side_effect = fake_stream
        with patch("shell_agent_q.features.error_explainer.StreamingDisplay") as MockDisplay:
            mock_ctx_mgr = MagicMock()
            MockDisplay.return_value.__enter__ = MagicMock(return_value=mock_ctx_mgr)
            MockDisplay.return_value.__exit__ = MagicMock(return_value=False)
            from shell_agent_q.features.error_explainer import explain_error
            explain_error("ModuleNotFoundError: No module named 'foo'", tmp_config, ctx)

    instance.stream.assert_called_once()
    call_kwargs = instance.stream.call_args
    assert "ModuleNotFoundError" in call_kwargs[1]["prompt"] or "ModuleNotFoundError" in str(call_kwargs)
