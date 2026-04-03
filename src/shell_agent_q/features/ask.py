from __future__ import annotations

from ..ai.assistant import ClaudeAssistant
from ..config import Config
from ..output.streaming import StreamingDisplay

_SYSTEM = """\
You are ShellAgentQ, an expert developer assistant in the user's terminal.
Answer clearly and concisely. Use markdown for code and structure when helpful.
"""


def ask_question(question: str, config: Config) -> None:
    assistant = ClaudeAssistant(config)
    with StreamingDisplay(title="Thinking...") as display:
        assistant.stream(
            prompt=question,
            system=_SYSTEM,
            on_token=display.on_token,
            use_tools=False,
        )
