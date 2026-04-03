from __future__ import annotations

from typing import Callable

import anthropic

from ..config import Config
from .tools import TOOL_DEFINITIONS, dispatch_tools


class ClaudeAssistant:
    def __init__(self, config: Config):
        self._client = anthropic.Anthropic(api_key=config.api_key)
        self._config = config

    def stream_messages(
        self,
        messages: list[dict],
        system: str,
        on_token: Callable[[str], None],
    ) -> str:
        """Stream a response for an existing messages list (used by chat mode)."""
        full_text = ""
        with self._client.messages.stream(
            model=self._config.model,
            max_tokens=self._config.max_tokens,
            system=system,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                on_token(text)
                full_text += text
        return full_text

    def stream(
        self,
        prompt: str,
        system: str,
        on_token: Callable[[str], None],
        use_tools: bool = False,
    ) -> str:
        messages: list[dict] = [{"role": "user", "content": prompt}]
        full_text = ""
        tools = TOOL_DEFINITIONS if use_tools else None

        while True:
            kwargs: dict = dict(
                model=self._config.model,
                max_tokens=self._config.max_tokens,
                system=system,
                messages=messages,
            )
            if tools:
                kwargs["tools"] = tools

            with self._client.messages.stream(**kwargs) as stream:
                for text in stream.text_stream:
                    on_token(text)
                    full_text += text
                final = stream.get_final_message()

            if final.stop_reason == "tool_use":
                tool_results = dispatch_tools(final)
                messages.append({"role": "assistant", "content": final.content})
                messages.append({"role": "user", "content": tool_results})
            else:
                break

        return full_text
