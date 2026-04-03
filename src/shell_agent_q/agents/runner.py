from __future__ import annotations

import os
from pathlib import Path

import anyio
from rich.console import Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.spinner import Spinner
from rich.text import Text

from ..output.rich_formatter import console, print_error, print_success

_DEFAULT_TOOLS = [
    "Read", "Write", "Edit", "Bash", "Glob", "Grep", "WebSearch", "WebFetch",
]

_AGENT_SYSTEM_PROMPT = """\
You are an autonomous agent running inside ShellAgentQ, a developer CLI tool.
You have access to the user's local filesystem and shell environment.

Guidelines:
- Work step by step. Start by understanding the scope before acting.
- Prefer reading before writing. Understand before modifying.
- When done, give a clear, structured final summary of what you found or did.
- If you cannot complete the task safely, explain why instead of guessing.
"""


def _check_sdk_available() -> bool:
    try:
        import claude_agent_sdk  # noqa: F401
        return True
    except ImportError:
        print_error(
            "The [bold]claude-agent-sdk[/] package is not installed.\n"
            "Install it with:  [cyan]pip install \"shell-agent-q[agents]\"[/]\n"
            "Claude Code CLI must also be installed: https://claude.ai/code"
        )
        return False


def _format_tool_label(tool_name: str, tool_input: dict) -> str:
    if tool_name in ("Read", "Edit", "Write"):
        path = tool_input.get("file_path") or tool_input.get("path", "")
        return f"{tool_name} → {Path(path).name}" if path else tool_name
    if tool_name == "Bash":
        cmd = tool_input.get("command", "")
        short = cmd[:60] + "..." if len(cmd) > 60 else cmd
        return f"Bash: {short}"
    if tool_name in ("Glob", "Grep"):
        pattern = tool_input.get("pattern", "")
        return f"{tool_name}: {pattern}"
    if tool_name == "WebSearch":
        q = tool_input.get("query", "")
        return f"WebSearch: {q[:50]}"
    if tool_name == "WebFetch":
        url = tool_input.get("url", "")
        return f"WebFetch: {url[:50]}"
    return tool_name


class AgentRunner:
    def __init__(
        self,
        task: str,
        cwd: str,
        max_turns: int = 30,
        allowed_tools: list[str] | None = None,
    ):
        self._task = task
        self._cwd = cwd
        self._max_turns = max_turns
        self._allowed_tools = allowed_tools or _DEFAULT_TOOLS
        self._narrative = ""
        self._last_tool = ""
        self._result = ""

    def run(self) -> str:
        try:
            anyio.run(self._async_run)
        except KeyboardInterrupt:
            print_error("Agent interrupted.")
        except Exception as exc:
            msg = str(exc)
            print_error(f"Agent failed: {msg}")
            if any(k in msg.lower() for k in ("claude", "not found", "no such file")):
                print_error(
                    "Is Claude Code CLI installed and on your PATH? "
                    "Install from: https://claude.ai/code"
                )
        return self._result

    async def _async_run(self) -> None:
        from claude_agent_sdk import (
            AssistantMessage,
            ClaudeAgentOptions,
            ResultMessage,
            TextBlock,
            query,
        )

        # ToolUseBlock may not exist in all SDK versions — import gracefully
        try:
            from claude_agent_sdk import ToolUseBlock
        except ImportError:
            ToolUseBlock = None

        options = ClaudeAgentOptions(
            cwd=self._cwd,
            allowed_tools=self._allowed_tools,
            permission_mode="default",
            max_turns=self._max_turns,
            system_prompt=_AGENT_SYSTEM_PROMPT,
        )

        spinner = Spinner("dots", text=" Agent thinking...")
        tool_line = Text("", style="dim cyan")

        def _make_renderable():
            if self._narrative:
                return Group(
                    Panel(
                        Markdown(self._narrative),
                        title="[bold cyan]Agent[/]",
                        border_style="cyan",
                    ),
                    tool_line,
                )
            return Group(spinner, tool_line)

        with Live(
            _make_renderable(),
            console=console,
            refresh_per_second=15,
            transient=False,
        ) as live:
            async for message in query(prompt=self._task, options=options):
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            self._narrative += block.text
                        elif ToolUseBlock and isinstance(block, ToolUseBlock):
                            label = _format_tool_label(block.name, block.input)
                            tool_line.plain = f"  ⚙ {label}"
                        elif hasattr(block, "name") and hasattr(block, "input"):
                            # Fallback for SDK versions without ToolUseBlock export
                            label = _format_tool_label(block.name, block.input)
                            tool_line.plain = f"  ⚙ {label}"
                    live.update(_make_renderable())

                elif isinstance(message, ResultMessage):
                    self._result = message.result
                    tool_line.plain = ""
                    live.update(_make_renderable())

        if self._result:
            print_success("Agent completed.")


def run_agent(
    task: str,
    cwd: str | None = None,
    max_turns: int = 30,
    allowed_tools: list[str] | None = None,
) -> str:
    if not _check_sdk_available():
        return ""
    effective_cwd = cwd or os.getcwd()
    runner = AgentRunner(
        task=task,
        cwd=effective_cwd,
        max_turns=max_turns,
        allowed_tools=allowed_tools,
    )
    return runner.run()
