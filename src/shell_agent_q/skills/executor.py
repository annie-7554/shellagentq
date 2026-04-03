from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from ..agents.runner import run_agent
from ..ai.assistant import ClaudeAssistant
from ..config import Config
from ..output.rich_formatter import print_error, print_info
from ..output.streaming import StreamingDisplay
from .schema import SkillDefinition


def _resolve_input(skill: SkillDefinition, arg_value: str | None) -> str | None:
    source = skill.input.from_

    if source == "arg":
        if arg_value is None:
            print_error(
                f"Skill [bold]{skill.name}[/] requires an argument. "
                f"Usage: saq skill run {skill.name} \"<your input>\""
            )
            return None
        return arg_value

    if source == "stdin":
        if sys.stdin.isatty():
            print_info(
                f"Skill [bold]{skill.name}[/] — "
                f"{skill.input.description or 'enter input (Ctrl+D when done)'}:"
            )
        try:
            text = sys.stdin.read().strip()
            return text or None
        except KeyboardInterrupt:
            return None

    if source == "file":
        path_str = arg_value or skill.input.path
        if not path_str:
            print_error(
                f"Skill [bold]{skill.name}[/] requires a file path. "
                f"Usage: saq skill run {skill.name} <path/to/file>"
            )
            return None
        p = Path(path_str).expanduser()
        if not p.exists():
            print_error(f"File not found: {p}")
            return None
        return p.read_text(errors="replace")

    if source == "git-diff":
        result = subprocess.run(
            ["git", "diff", "--cached"], capture_output=True, text=True
        )
        diff = result.stdout.strip()
        if not diff:
            result = subprocess.run(["git", "diff"], capture_output=True, text=True)
            diff = result.stdout.strip()
        if not diff:
            print_error("No git diff found. Stage your changes first, or run inside a git repo.")
            return None
        return diff

    print_error(f"Unknown input source '{source}' in skill '{skill.name}'")
    return None


def _build_prompt(skill: SkillDefinition, resolved_input: str) -> str:
    try:
        return skill.prompt.format(input=resolved_input)
    except KeyError as e:
        print_error(f"Skill prompt references unknown variable: {e}")
        return skill.prompt.replace("{input}", resolved_input)


def execute_skill(
    skill: SkillDefinition,
    config: Config,
    arg_value: str | None = None,
) -> None:
    resolved = _resolve_input(skill, arg_value)
    if resolved is None:
        return

    prompt = _build_prompt(skill, resolved)
    system = skill.system.strip() or "You are a helpful expert assistant."

    if skill.agent.enabled:
        _run_as_agent(skill, prompt, config)
    else:
        _run_direct(skill, prompt, system, config)


def _run_direct(
    skill: SkillDefinition,
    prompt: str,
    system: str,
    config: Config,
) -> None:
    assistant = ClaudeAssistant(config)
    with StreamingDisplay(title=f"Running skill: {skill.name}...") as display:
        assistant.stream(
            prompt=prompt,
            system=system,
            on_token=display.on_token,
            use_tools=False,
        )


def _run_as_agent(
    skill: SkillDefinition,
    prompt: str,
    config: Config,
) -> None:
    # Blend the skill's system context into the user message so it stacks
    # with the agent SDK's own system prompt
    full_prompt = prompt
    if skill.system.strip():
        full_prompt = f"[Context]\n{skill.system.strip()}\n\n[Task]\n{prompt}"

    run_agent(
        task=full_prompt,
        cwd=os.getcwd(),
        max_turns=skill.agent.max_turns,
        allowed_tools=skill.agent.tools,
    )
