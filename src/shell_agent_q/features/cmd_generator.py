from __future__ import annotations

import os
import re
import subprocess

from ..ai.assistant import ClaudeAssistant
from ..ai.context import TerminalContext
from ..config import Config
from ..features.workflow_memory import WorkflowMemory
from ..output.rich_formatter import (
    confirm_run,
    console,
    print_error,
    print_info,
    print_success,
    print_warning,
)
from ..output.streaming import StreamingDisplay

_SYSTEM_PROMPT = """\
You are a shell expert for {os_info} running {shell}.
{context_block}
{patterns_block}

Given a task description, respond with ONLY a single shell command or short pipeline \
wrapped in a ```bash code block. No explanation unless the user asks.
If multiple steps are needed, chain them with && or use a one-liner."""

_COMMIT_SYSTEM_PROMPT = """\
You are a senior software engineer. Given a git diff, write a concise, imperative \
commit message following the conventional commits format (feat/fix/refactor/docs/chore).
One line summary only — 72 characters max. No body unless the diff is complex.
Return ONLY the commit message string, no code block, no quotes."""


def _extract_code_block(text: str) -> str | None:
    match = re.search(r"```(?:bash|sh|shell)?\n(.*?)\n```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    # Fallback: if the whole response looks like a single command, use it
    stripped = text.strip().strip("`")
    if "\n" not in stripped and stripped:
        return stripped
    return None


def _stream_subprocess_output(command: str) -> int:
    proc = subprocess.Popen(
        command,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        cwd=os.getcwd(),
    )
    assert proc.stdout
    for line in proc.stdout:
        console.print(line, end="")
    proc.wait()
    return proc.returncode


def generate_command(
    task: str,
    config: Config,
    context: TerminalContext,
    dry_run: bool = False,
) -> str | None:
    assistant = ClaudeAssistant(config)

    patterns_block = ""
    with WorkflowMemory(config.db_path) as mem:
        patterns = mem.get_relevant_patterns(task)
        patterns_block = mem.format_for_context(patterns)

    system = _SYSTEM_PROMPT.format(
        os_info=context.os_info,
        shell=context.shell,
        context_block=context.to_system_prompt_block(),
        patterns_block=patterns_block,
    )

    with StreamingDisplay(title="Generating command...") as display:
        assistant.stream(prompt=task, system=system, on_token=display.on_token)

    command = _extract_code_block(display.text)
    if not command:
        print_error("Could not extract a command from the response.")
        return None

    if dry_run:
        return command

    should_run = config.auto_run or confirm_run(command)
    if should_run:
        print_info(f"Running: {command}")
        rc = _stream_subprocess_output(command)
        if rc == 0:
            print_success("Command completed successfully.")
        else:
            print_warning(f"Command exited with code {rc}.")
        # Record successful commands to memory
        with WorkflowMemory(config.db_path) as mem:
            mem.record_command(command, description=task[:100])
            mem.record_session("do", task, command[:200], context.cwd)

    return command


def generate_commit_message(config: Config, context: TerminalContext) -> None:
    import subprocess as sp

    result = sp.run(["git", "diff", "--cached"], capture_output=True, text=True, cwd=os.getcwd())
    diff = result.stdout.strip()
    if not diff:
        result = sp.run(["git", "diff"], capture_output=True, text=True, cwd=os.getcwd())
        diff = result.stdout.strip()
    if not diff:
        print_error("No git changes found. Stage your changes first: git add ...")
        return

    # Truncate very large diffs
    if len(diff) > 8000:
        diff = diff[:8000] + "\n... (diff truncated)"
        print_warning("Diff truncated to 8000 chars for context window.")

    assistant = ClaudeAssistant(config)

    with StreamingDisplay(title="Generating commit message...") as display:
        assistant.stream(
            prompt=f"Write a commit message for this diff:\n\n```diff\n{diff}\n```",
            system=_COMMIT_SYSTEM_PROMPT,
            on_token=display.on_token,
        )

    message = display.text.strip().strip('"').strip("'")

    from ..output.rich_formatter import confirm_commit

    if confirm_commit(message):
        rc = sp.run(
            ["git", "commit", "-m", message], cwd=os.getcwd()
        ).returncode
        if rc == 0:
            print_success("Committed!")
        else:
            print_error("git commit failed.")
