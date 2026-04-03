from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path
from typing import Any

TOOL_DEFINITIONS = [
    {
        "name": "read_file",
        "description": "Read the contents of a file at the given path.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative file path"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "list_directory",
        "description": "List files in a directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory path"},
                "show_hidden": {"type": "boolean", "description": "Include hidden files"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "run_command",
        "description": (
            "Run a read-only shell command and return stdout + stderr. "
            "Only safe, non-destructive commands. Do not use for writes or deletions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "timeout_seconds": {"type": "integer", "default": 30},
            },
            "required": ["command"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file (creates or overwrites).",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["path", "content"],
        },
    },
]

# Patterns that are never allowed in run_command
_BLOCKED_PATTERNS = [
    "rm ", "rm\t", "sudo", ":(){ :|:& };:", "mkfs", "dd if=",
    "> /dev/", "chmod 777", "curl | sh", "wget | sh", "bash <(",
    "eval ", "exec ", "shutdown", "reboot", "halt", "poweroff",
    "kill ", "killall", "pkill", "truncate", "shred",
]


def _tool_read_file(path: str) -> str:
    try:
        return Path(path).expanduser().read_text(errors="replace")
    except FileNotFoundError:
        return f"Error: file not found: {path}"
    except PermissionError:
        return f"Error: permission denied: {path}"


def _tool_list_directory(path: str, show_hidden: bool = False) -> str:
    try:
        p = Path(path).expanduser()
        entries = sorted(p.iterdir(), key=lambda e: (e.is_file(), e.name.lower()))
        names = []
        for entry in entries:
            if not show_hidden and entry.name.startswith("."):
                continue
            suffix = "/" if entry.is_dir() else ""
            names.append(entry.name + suffix)
        return "\n".join(names) if names else "(empty)"
    except FileNotFoundError:
        return f"Error: directory not found: {path}"
    except PermissionError:
        return f"Error: permission denied: {path}"


def _tool_run_command(command: str, timeout_seconds: int = 30) -> str:
    cmd_lower = command.lower()
    for pattern in _BLOCKED_PATTERNS:
        if pattern in cmd_lower:
            return f"Error: command blocked for safety reasons (matched '{pattern}')"
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            cwd=os.getcwd(),
        )
        output = result.stdout
        if result.stderr:
            output += "\nSTDERR:\n" + result.stderr
        return output.strip() or "(no output)"
    except subprocess.TimeoutExpired:
        return f"Error: command timed out after {timeout_seconds}s"
    except Exception as e:
        return f"Error: {e}"


def _tool_write_file(path: str, content: str) -> str:
    try:
        p = Path(path).expanduser()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return f"Written {len(content)} bytes to {path}"
    except PermissionError:
        return f"Error: permission denied: {path}"
    except Exception as e:
        return f"Error: {e}"


_TOOL_MAP = {
    "read_file": lambda inp: _tool_read_file(inp["path"]),
    "list_directory": lambda inp: _tool_list_directory(
        inp["path"], inp.get("show_hidden", False)
    ),
    "run_command": lambda inp: _tool_run_command(
        inp["command"], inp.get("timeout_seconds", 30)
    ),
    "write_file": lambda inp: _tool_write_file(inp["path"], inp["content"]),
}


def dispatch_tools(final_message: Any) -> list[dict]:
    results = []
    for block in final_message.content:
        if block.type != "tool_use":
            continue
        handler = _TOOL_MAP.get(block.name)
        if handler:
            try:
                result_str = handler(block.input)
                is_error = result_str.startswith("Error:")
            except Exception as e:
                result_str = f"Error: unexpected exception: {e}"
                is_error = True
        else:
            result_str = f"Error: unknown tool '{block.name}'"
            is_error = True

        results.append(
            {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result_str,
                "is_error": is_error,
            }
        )
    return results
