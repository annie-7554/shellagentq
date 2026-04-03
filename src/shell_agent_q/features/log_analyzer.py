from __future__ import annotations

from pathlib import Path

from ..ai.assistant import ClaudeAssistant
from ..ai.context import TerminalContext
from ..config import Config
from ..output.rich_formatter import print_warning
from ..output.streaming import StreamingDisplay

_MAX_LINES = 500

_SYSTEM_PROMPT = """\
You are an expert site reliability engineer and systems debugger.
{context_block}

Analyze the log file content and provide:
1. **Summary** — what this log is from and overall health
2. **Errors & Exceptions** — list each unique error with line numbers if visible
3. **Warnings** — notable warnings that may indicate problems
4. **Patterns** — repeating issues that suggest systemic problems
5. **Root Cause Analysis** — most likely causes ranked by probability
6. **Remediation** — specific steps to fix each issue

Be concrete. Reference actual log lines. Use Markdown."""


def analyze_log(log_path: Path, config: Config, context: TerminalContext) -> None:
    content = log_path.read_text(errors="replace")
    lines = content.splitlines()

    if len(lines) > _MAX_LINES:
        print_warning(f"Log has {len(lines)} lines — analyzing last {_MAX_LINES} lines.")
        content = "\n".join(lines[-_MAX_LINES:])

    assistant = ClaudeAssistant(config)
    system = _SYSTEM_PROMPT.format(context_block=context.to_system_prompt_block())
    prompt = f"Analyze this log from `{log_path.name}`:\n\n```\n{content}\n```"

    with StreamingDisplay(title=f"Analyzing {log_path.name}...") as display:
        assistant.stream(prompt=prompt, system=system, on_token=display.on_token)
