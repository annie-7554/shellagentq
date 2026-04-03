from __future__ import annotations

from rich.console import Console
from rich.markdown import Markdown
from rich.rule import Rule

from ..ai.assistant import ClaudeAssistant
from ..config import Config
from ..output.rich_formatter import console, print_info

_SYSTEM = """\
You are ShellAgentQ, an expert developer assistant embedded in the user's terminal.
Answer concisely. Use markdown for code, lists, and structure when helpful.
If the user asks you to run a command or edit a file, explain what they should do — \
you cannot execute commands directly in chat mode, but other `saq` commands can.
"""

_HELP_TEXT = """\
[bold cyan]saq chat[/] — persistent conversation with Claude

  [cyan]/help[/]   show this message
  [cyan]/clear[/]  clear conversation history (start fresh)
  [cyan]/exit[/]   exit chat  (or Ctrl+D / Ctrl+C)
"""


def run_chat(config: Config) -> None:
    assistant = ClaudeAssistant(config)
    messages: list[dict] = []

    console.print(Rule("[bold cyan]ShellAgentQ Chat[/]", style="cyan"))
    console.print("[dim]Type [cyan]/help[/] for commands, [cyan]/exit[/] to quit.[/]\n")

    while True:
        try:
            user_input = input("[bold]you ›[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Bye.[/]")
            break

        if not user_input:
            continue

        if user_input.lower() in ("/exit", "/quit"):
            console.print("[dim]Bye.[/]")
            break

        if user_input.lower() == "/clear":
            messages.clear()
            console.print("[dim]Conversation cleared.[/]\n")
            continue

        if user_input.lower() == "/help":
            console.print(_HELP_TEXT)
            continue

        messages.append({"role": "user", "content": user_input})

        console.print("[dim]saq ›[/] ", end="")
        reply_parts: list[str] = []

        def on_token(text: str) -> None:
            reply_parts.append(text)
            print(text, end="", flush=True)

        try:
            assistant.stream_messages(messages, system=_SYSTEM, on_token=on_token)
        except Exception as exc:
            console.print(f"\n[red]Error: {exc}[/]")
            messages.pop()  # remove unanswered user turn
            continue

        reply = "".join(reply_parts)
        print()  # newline after streamed output
        messages.append({"role": "assistant", "content": reply})
        console.print()
