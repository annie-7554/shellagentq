from __future__ import annotations

import os
from pathlib import Path

from .output.rich_formatter import console, print_error, print_success, print_warning

_MARKER = "# ShellAgentQ shell integration — DO NOT EDIT THIS LINE"

_ZSH_SNIPPET = """\
{marker}
_saq_last_exit=0
_saq_last_command=""

function _saq_preexec() {{
    _saq_last_command="$1"
}}

function _saq_precmd() {{
    _saq_last_exit=$?
    if [[ $_saq_last_exit -ne 0 && -n "$_saq_last_command" ]]; then
        echo ""
        echo "\\033[33m[saq]\\033[0m Command exited with code $_saq_last_exit — run 'saq explain' to analyze"
        _saq_last_command=""
    fi
}}

autoload -Uz add-zsh-hook
add-zsh-hook preexec _saq_preexec
add-zsh-hook precmd _saq_precmd
source "{snippet_path}"
{marker_end}
"""

_BASH_SNIPPET = """\
{marker}
_saq_last_exit=0
_saq_last_command=""

_saq_preexec() {{
    _saq_last_command="$BASH_COMMAND"
}}

_saq_precmd() {{
    _saq_last_exit=$?
    if [[ $_saq_last_exit -ne 0 && -n "$_saq_last_command" ]]; then
        echo ""
        echo -e "\\033[33m[saq]\\033[0m Command exited with code $_saq_last_exit — run 'saq explain' to analyze"
        _saq_last_command=""
    fi
}}

trap '_saq_preexec' DEBUG
PROMPT_COMMAND="_saq_precmd;${{PROMPT_COMMAND:-}}"
source "{snippet_path}"
{marker_end}
"""

_MARKER_END = "# END ShellAgentQ shell integration"

_ZSH_CORE = """\
# ShellAgentQ zsh integration core
export SAQ_SHELL=zsh
"""

_BASH_CORE = """\
# ShellAgentQ bash integration core
export SAQ_SHELL=bash
"""


def _detect_shell() -> str:
    shell = os.environ.get("SHELL", "")
    name = Path(shell).name
    if "zsh" in name:
        return "zsh"
    if "bash" in name:
        return "bash"
    return "unknown"


def install(shell: str | None = None) -> None:
    detected = shell or _detect_shell()
    if detected not in ("zsh", "bash"):
        print_error(f"Unsupported shell: {detected}. Only zsh and bash are supported.")
        return

    saq_dir = Path.home() / ".shellagentq"
    saq_dir.mkdir(parents=True, exist_ok=True)

    if detected == "zsh":
        snippet_path = saq_dir / "shell_integration.zsh"
        rc_path = Path.home() / ".zshrc"
        snippet_path.write_text(_ZSH_CORE)
        block = _ZSH_SNIPPET.format(
            marker=_MARKER,
            marker_end=_MARKER_END,
            snippet_path=snippet_path,
        )
    else:
        snippet_path = saq_dir / "shell_integration.bash"
        rc_path = Path.home() / ".bashrc"
        snippet_path.write_text(_BASH_CORE)
        block = _BASH_SNIPPET.format(
            marker=_MARKER,
            marker_end=_MARKER_END,
            snippet_path=snippet_path,
        )

    # Idempotent: only add if marker not already present
    rc_content = rc_path.read_text() if rc_path.exists() else ""
    if _MARKER in rc_content:
        print_warning(f"Shell integration already installed in {rc_path}.")
        return

    with rc_path.open("a") as f:
        f.write(f"\n{block}\n")

    print_success(f"Shell integration installed to {rc_path}")
    console.print(f"[cyan]Reload your shell:[/] source {rc_path}")


def print_snippet(shell: str | None = None) -> None:
    detected = shell or _detect_shell()
    saq_dir = Path.home() / ".shellagentq"
    snippet_path = saq_dir / f"shell_integration.{detected}"

    if detected == "zsh":
        block = _ZSH_SNIPPET.format(
            marker=_MARKER, marker_end=_MARKER_END, snippet_path=snippet_path
        )
    else:
        block = _BASH_SNIPPET.format(
            marker=_MARKER, marker_end=_MARKER_END, snippet_path=snippet_path
        )
    console.print(block)
