from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

import typer

from .config import Config
from .ai.context import capture as capture_context
from .output.rich_formatter import console, print_error

app = typer.Typer(
    name="shellagentq",
    help="[bold cyan]ShellAgentQ[/] — your smart CLI assistant powered by Claude.",
    add_completion=True,
    rich_markup_mode="rich",
    no_args_is_help=True,
)


def _get_config() -> Config:
    cfg = Config.load()
    try:
        cfg.validate()
    except EnvironmentError as e:
        print_error(str(e))
        raise typer.Exit(1)
    return cfg


# ------------------------------------------------------------------ #
# Existing commands                                                    #
# ------------------------------------------------------------------ #

@app.command()
def explain(
    error: Optional[str] = typer.Argument(None, help="Error text to explain"),
    file: Optional[Path] = typer.Option(None, "--file", "-f", help="Read error from a file"),
):
    """
    Explain any error in plain English.

    Pipe errors directly:  [cyan]command 2>&1 | saq explain[/]
    Or pass as argument:   [cyan]saq explain "error text"[/]
    """
    from .features.error_explainer import explain_error

    cfg = _get_config()
    ctx = capture_context(cfg.history_lines)

    if file:
        if not file.exists():
            print_error(f"File not found: {file}")
            raise typer.Exit(1)
        text = file.read_text()
    elif error:
        text = error
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        print_error(
            "Provide error text as argument or pipe it: [cyan]command 2>&1 | saq explain[/]"
        )
        raise typer.Exit(1)

    if not text.strip():
        print_error("No error text provided.")
        raise typer.Exit(1)

    explain_error(text, cfg, ctx)


@app.command()
def do(
    task: str = typer.Argument(..., help="Describe what you want to do"),
    run: bool = typer.Option(False, "--run", "-r", help="Auto-run without confirmation"),
    dry_run: bool = typer.Option(False, "--dry-run", "-d", help="Show command but do not run"),
):
    """
    Generate and optionally run a shell command.

    Example: [cyan]saq do "find all files over 100MB"[/]
    """
    from .features.cmd_generator import generate_command

    cfg = _get_config()
    if run:
        cfg.auto_run = True
    ctx = capture_context(cfg.history_lines)
    generate_command(task, cfg, ctx, dry_run=dry_run)


@app.command()
def script(
    task: str = typer.Argument(..., help="Describe the script to generate"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save script to this file"),
):
    """
    Generate a complete shell script.

    Example: [cyan]saq script "backup postgres to S3 daily"[/]
    """
    from .features.script_builder import build_script

    cfg = _get_config()
    ctx = capture_context(cfg.history_lines)
    build_script(task, cfg, ctx, output_path=output)


@app.command()
def review(
    log_file: Path = typer.Argument(..., help="Log file to analyze"),
):
    """
    Analyze a log file and surface problems.

    Example: [cyan]saq review server.log[/]
    """
    from .features.log_analyzer import analyze_log

    cfg = _get_config()
    ctx = capture_context(cfg.history_lines)

    if not log_file.exists():
        print_error(f"File not found: {log_file}")
        raise typer.Exit(1)

    analyze_log(log_file, cfg, ctx)


@app.command()
def commit():
    """
    Read git diff and generate a commit message.

    Stages your changes with [cyan]git add[/] first, then run: [cyan]saq commit[/]
    """
    from .features.cmd_generator import generate_commit_message

    cfg = _get_config()
    ctx = capture_context(cfg.history_lines)
    generate_commit_message(cfg, ctx)


@app.command(name="install-shell")
def install_shell(
    shell: Optional[str] = typer.Option(None, "--shell", "-s", help="Shell to configure (zsh/bash)"),
):
    """
    Install shell integration hooks into .zshrc or .bashrc.

    Adds error detection and the [cyan]saq[/] helper functions to your shell.
    """
    from .shell_integration import install

    install(shell)


@app.command()
def config_show():
    """Show current configuration."""
    cfg = Config.load()
    import dataclasses
    d = dataclasses.asdict(cfg)
    d["api_key"] = ("*" * 8 + cfg.api_key[-4:]) if len(cfg.api_key) > 4 else "(not set)"
    d["db_path"] = str(d["db_path"])
    for k, v in d.items():
        console.print(f"[cyan]{k}[/]: {v}")


# ------------------------------------------------------------------ #
# Ask command                                                          #
# ------------------------------------------------------------------ #

@app.command()
def ask(
    question: str = typer.Argument(..., help="Question to ask Claude"),
):
    """
    Ask Claude a quick question and get an answer.

    Example: [cyan]saq ask "what is a deadlock?"[/]
    """
    from .features.ask import ask_question

    cfg = _get_config()
    ask_question(question, cfg)


# ------------------------------------------------------------------ #
# Chat command                                                         #
# ------------------------------------------------------------------ #

@app.command()
def chat():
    """
    Start a persistent multi-turn conversation with Claude.

    Commands inside chat:
      [cyan]/help[/]   show help
      [cyan]/clear[/]  clear conversation history
      [cyan]/exit[/]   exit  (Ctrl+D also works)
    """
    from .features.chat import run_chat

    cfg = _get_config()
    run_chat(cfg)


# ------------------------------------------------------------------ #
# Agent command                                                        #
# ------------------------------------------------------------------ #

@app.command()
def agent(
    task: str = typer.Argument(..., help="Task for the agent to complete autonomously"),
    max_turns: int = typer.Option(30, "--max-turns", "-t", help="Maximum agent turns"),
    cwd: Optional[str] = typer.Option(None, "--cwd", "-C", help="Working directory (default: current)"),
):
    """
    Run an autonomous agent that reads files, searches code, and browses the web.

    The agent decides its own steps — you just describe the goal.

    Examples:
      [cyan]saq agent "find all security issues in this codebase"[/]
      [cyan]saq agent "explain how the auth flow works"[/]
      [cyan]saq agent "find all TODO comments and summarize them"[/]

    Requires [bold]claude-agent-sdk[/] and Claude Code CLI.
    Install: [cyan]pip install "shell-agent-q[agents]"[/]
    """
    from .agents.runner import run_agent

    _get_config()  # validates API key is set
    run_agent(task=task, cwd=cwd or os.getcwd(), max_turns=max_turns)


# ------------------------------------------------------------------ #
# Evaluate command                                                     #
# ------------------------------------------------------------------ #

@app.command()
def evaluate(
    path: str = typer.Argument(..., help="Local path to the applicant's repository"),
    type: Optional[str] = typer.Option(
        None, "--type", "-t",
        help="Assignment type: react or laravel (auto-detected if omitted)",
    ),
):
    """
    Evaluate a React or Laravel applicant assignment against the official rubric.

    Scores the submission on Code Quality, Functionality, UI/UX, Validation,
    Error Handling, and Git Usage (0-10 each), then saves an evaluation_report.md
    inside the repository directory.

    Examples:
      [cyan]saq evaluate /path/to/repo[/]
      [cyan]saq evaluate /path/to/repo --type react[/]
      [cyan]saq evaluate /path/to/repo --type laravel[/]
    """
    from .features.evaluator import evaluate_submission

    cfg = _get_config()
    evaluate_submission(cfg, Path(path).expanduser().resolve(), submission_type=type)


# ------------------------------------------------------------------ #
# Skill sub-commands                                                   #
# ------------------------------------------------------------------ #

skill_app = typer.Typer(
    name="skill",
    help="Manage and run reusable prompt skills.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
app.add_typer(skill_app)


@skill_app.command("list")
def skill_list():
    """List all available skills (built-in + your own)."""
    from .skills.loader import load_all_skills
    from rich.table import Table

    skills = load_all_skills()
    if not skills:
        console.print("[yellow]No skills found.[/]")
        console.print("Create one with: [cyan]saq skill create <name>[/]")
        return

    table = Table(title="Available Skills", border_style="cyan", show_lines=False)
    table.add_column("Name", style="bold cyan", no_wrap=True)
    table.add_column("Description")
    table.add_column("Input", style="dim", no_wrap=True)
    table.add_column("Agent", style="dim", no_wrap=True, justify="center")
    table.add_column("Source", style="dim", no_wrap=True)

    for s in skills:
        table.add_row(
            s.name,
            s.description,
            s.input.from_,
            "✓" if s.agent.enabled else "—",
            "builtin" if s.is_builtin else "user",
        )
    console.print(table)
    console.print(
        "\nRun a skill: [cyan]saq skill run <name>[/]  "
        "· Show detail: [cyan]saq skill show <name>[/]  "
        "· Create: [cyan]saq skill create <name>[/]"
    )


@skill_app.command("run")
def skill_run(
    name: str = typer.Argument(..., help="Skill name to run"),
    input_value: Optional[str] = typer.Argument(
        None, help="Input value (for 'arg' or 'file' source skills)"
    ),
):
    """
    Run a skill by name.

    Examples:
      [cyan]git diff | saq skill run review-pr[/]
      [cyan]saq skill run explain-codebase "focus on the auth module"[/]
      [cyan]saq skill run write-tests src/shell_agent_q/config.py[/]
      [cyan]saq skill run find-bugs "only check src/"[/]
    """
    from .skills.loader import get_skill
    from .skills.executor import execute_skill

    cfg = _get_config()
    skill = get_skill(name)
    if skill is None:
        print_error(
            f"Skill [bold]{name}[/] not found. "
            "Run [cyan]saq skill list[/] to see available skills."
        )
        raise typer.Exit(1)

    execute_skill(skill, cfg, arg_value=input_value)


@skill_app.command("show")
def skill_show(
    name: str = typer.Argument(..., help="Skill name to display"),
):
    """Show the full YAML definition of a skill."""
    from .skills.loader import get_skill
    from rich.panel import Panel
    from rich.syntax import Syntax

    skill = get_skill(name)
    if skill is None:
        print_error(f"Skill [bold]{name}[/] not found.")
        raise typer.Exit(1)

    # Try to read the raw YAML source; fall back to reconstructing it
    content = None
    if skill.source_path and Path(skill.source_path).exists():
        content = Path(skill.source_path).read_text()

    if content is None:
        # For builtin skills loaded via importlib.resources, reconstruct YAML
        import importlib.resources
        try:
            resource = importlib.resources.files("shell_agent_q.skills.builtin").joinpath(
                f"{name}.yaml"
            )
            content = resource.read_text(encoding="utf-8")
        except (FileNotFoundError, TypeError):
            content = f"name: {skill.name}\ndescription: {skill.description}\n"

    syntax = Syntax(content, "yaml", theme="monokai", line_numbers=True)
    source_label = "builtin" if skill.is_builtin else str(skill.source_path)
    console.print(
        Panel(syntax, title=f"[bold cyan]{skill.name}[/] ({source_label})", border_style="cyan")
    )


@skill_app.command("create")
def skill_create(
    name: str = typer.Argument(..., help="Name for the new skill (e.g. summarize-pr)"),
):
    """
    Scaffold a new skill YAML file in [cyan]~/.shellagentq/skills/[/].

    Example: [cyan]saq skill create summarize-pr[/]
    """
    from .skills.loader import scaffold_skill_yaml, _SKILLS_DIR
    from .output.rich_formatter import print_success, print_info

    _SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = _SKILLS_DIR / f"{name}.yaml"

    if output_path.exists():
        print_error(f"Skill [bold]{name}[/] already exists at {output_path}")
        raise typer.Exit(1)

    output_path.write_text(scaffold_skill_yaml(name))
    print_success(f"Created: {output_path}")
    print_info(f"Edit the file, then run: [cyan]saq skill run {name}[/]")


if __name__ == "__main__":
    app()
