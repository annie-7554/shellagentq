from __future__ import annotations

from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.spinner import Spinner

console = Console()


class StreamingDisplay:
    """
    Context manager that renders streaming tokens using Rich Live.

    Usage:
        with StreamingDisplay(title="Analyzing...") as display:
            assistant.stream(prompt, system, on_token=display.on_token)
        # display.text holds the full response
    """

    def __init__(self, title: str = "Thinking..."):
        self._buffer = ""
        self._live: Live | None = None
        self._title = title
        self._first_token = False

    def __enter__(self) -> "StreamingDisplay":
        self._live = Live(
            Spinner("dots", text=f" {self._title}"),
            console=console,
            refresh_per_second=15,
            transient=False,
        )
        self._live.__enter__()
        return self

    def on_token(self, token: str) -> None:
        self._buffer += token
        if self._live:
            self._live.update(Markdown(self._buffer))

    def __exit__(self, *args) -> None:
        if self._live:
            self._live.__exit__(*args)

    @property
    def text(self) -> str:
        return self._buffer
