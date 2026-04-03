from __future__ import annotations

import os
import platform
import re
from dataclasses import dataclass, field
from pathlib import Path

SAFE_ENV_KEYS = {
    "PATH", "HOME", "USER", "SHELL", "TERM", "LANG",
    "PWD", "VIRTUAL_ENV", "CONDA_DEFAULT_ENV", "EDITOR",
}


@dataclass
class TerminalContext:
    cwd: str
    shell: str
    os_info: str
    history: list[str]
    env_vars: dict[str, str]

    def to_system_prompt_block(self) -> str:
        recent = ", ".join(self.history[-10:]) if self.history else "none"
        venv = self.env_vars.get("VIRTUAL_ENV") or self.env_vars.get("CONDA_DEFAULT_ENV", "")
        lines = [
            "<terminal_context>",
            f"  cwd: {self.cwd}",
            f"  shell: {self.shell}",
            f"  os: {self.os_info}",
            f"  recent_commands: {recent}",
        ]
        if venv:
            lines.append(f"  virtualenv: {Path(venv).name}")
        lines.append("</terminal_context>")
        return "\n".join(lines)


def capture(history_lines: int = 50) -> TerminalContext:
    shell = os.environ.get("SHELL", "unknown")
    shell_name = Path(shell).name if shell != "unknown" else "unknown"
    os_info = f"{platform.system()} {platform.release()} ({platform.machine()})"
    env_vars = {k: v for k, v in os.environ.items() if k in SAFE_ENV_KEYS}

    return TerminalContext(
        cwd=os.getcwd(),
        shell=shell_name,
        os_info=os_info,
        history=_read_shell_history(shell_name, history_lines),
        env_vars=env_vars,
    )


def _read_shell_history(shell: str, limit: int) -> list[str]:
    try:
        if "zsh" in shell:
            hist_file = Path.home() / ".zsh_history"
            if hist_file.exists():
                raw = hist_file.read_text(errors="replace").splitlines()
                commands = []
                for line in raw:
                    m = re.match(r"^:\s*\d+:\d+;(.+)$", line)
                    if m:
                        commands.append(m.group(1).strip())
                    elif line and not line.startswith(":"):
                        commands.append(line.strip())
                return [c for c in commands if c][-limit:]
        elif "bash" in shell:
            hist_file = Path.home() / ".bash_history"
            if hist_file.exists():
                lines = hist_file.read_text(errors="replace").splitlines()
                return [l.strip() for l in lines if l.strip()][-limit:]
    except (OSError, PermissionError):
        pass
    return []
