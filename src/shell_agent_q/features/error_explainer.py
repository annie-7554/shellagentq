from __future__ import annotations

from ..ai.assistant import ClaudeAssistant
from ..ai.context import TerminalContext
from ..config import Config
from ..output.streaming import StreamingDisplay

_SYSTEM_PROMPT = """\
You are an expert programmer and sysadmin. The user will show you a shell error, \
stack trace, or unexpected output.
{context_block}

Explain clearly and concisely:
1. **What went wrong** — one plain English sentence
2. **Root cause** — why it happened
3. **How to fix it** — exact commands or code changes where possible

Be direct. No filler. Use Markdown formatting."""


def explain_error(error_text: str, config: Config, context: TerminalContext) -> None:
    assistant = ClaudeAssistant(config)
    system = _SYSTEM_PROMPT.format(context_block=context.to_system_prompt_block())
    prompt = f"Explain this error:\n\n```\n{error_text.strip()}\n```"

    with StreamingDisplay(title="Analyzing error...") as display:
        assistant.stream(prompt=prompt, system=system, on_token=display.on_token)
