from __future__ import annotations

import re
from pathlib import Path

import typer

from ..ai.assistant import ClaudeAssistant
from ..ai.context import TerminalContext
from ..config import Config
from ..features.workflow_memory import WorkflowMemory
from ..output.rich_formatter import print_error, print_info, print_success, print_warning
from ..output.streaming import StreamingDisplay

_SYSTEM_PROMPT = """\
You are a shell scripting expert for {os_info}.
{context_block}
{patterns_block}

Generate a complete, production-quality bash script for the described task.
Requirements:
- Start with #!/usr/bin/env bash
- Add set -euo pipefail immediately after the shebang
- Include a brief comment header describing the script's purpose
- Add comments explaining each major section
- Include error handling with trap for cleanup where appropriate
- Make it idempotent where possible
- Use meaningful variable names

Output ONLY the script inside a ```bash code block. No explanation outside the block."""


def _extract_script(text: str) -> str | None:
    match = re.search(r"```(?:bash|sh|shell)?\n(.*?)\n```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    # Fallback: if it starts with a shebang
    stripped = text.strip()
    if stripped.startswith("#!/"):
        return stripped
    return None


def build_script(
    task: str,
    config: Config,
    context: TerminalContext,
    output_path: Path | None = None,
) -> str | None:
    assistant = ClaudeAssistant(config)

    patterns_block = ""
    with WorkflowMemory(config.db_path) as mem:
        patterns = mem.get_relevant_patterns(task)
        patterns_block = mem.format_for_context(patterns)

    system = _SYSTEM_PROMPT.format(
        os_info=context.os_info,
        context_block=context.to_system_prompt_block(),
        patterns_block=patterns_block,
    )

    with StreamingDisplay(title="Generating script...") as display:
        assistant.stream(prompt=task, system=system, on_token=display.on_token)

    script = _extract_script(display.text)
    if not script:
        print_error("Could not extract a script from the response.")
        return None

    # Save to file
    if output_path:
        save_path = output_path
    else:
        raw = typer.prompt("\nSave to file? (press Enter to skip)", default="")
        save_path = Path(raw) if raw.strip() else None

    if save_path:
        save_path.write_text(script)
        save_path.chmod(0o755)
        print_success(f"Script saved and made executable: {save_path}")
        with WorkflowMemory(config.db_path) as mem:
            mem.record_session("script", task, str(save_path), context.cwd)

    return script
