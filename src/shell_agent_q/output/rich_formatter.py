from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm
from rich.syntax import Syntax
from rich.text import Text

console = Console()


def print_command_block(command: str, title: str = "Generated Command") -> None:
    syntax = Syntax(command, "bash", theme="monokai", word_wrap=True)
    console.print(Panel(syntax, title=f"[bold cyan]{title}[/]", border_style="cyan"))


def print_script_block(script: str, title: str = "Generated Script") -> None:
    syntax = Syntax(script, "bash", theme="monokai", line_numbers=True, word_wrap=True)
    console.print(Panel(syntax, title=f"[bold green]{title}[/]", border_style="green"))


def print_error(message: str) -> None:
    console.print(f"[bold red]Error:[/] {message}")


def print_success(message: str) -> None:
    console.print(f"[bold green]✓[/] {message}")


def print_warning(message: str) -> None:
    console.print(f"[yellow]⚠[/] {message}")


def print_info(message: str) -> None:
    console.print(f"[cyan]ℹ[/] {message}")


def confirm_run(command: str) -> bool:
    console.print()
    print_command_block(command, title="Command to Run")
    return Confirm.ask("[yellow]Run this command?[/]")


def confirm_commit(message: str) -> bool:
    console.print()
    console.print(
        Panel(
            Text(message, style="white"),
            title="[bold cyan]Generated Commit Message[/]",
            border_style="cyan",
        )
    )
    return Confirm.ask("[yellow]Use this commit message?[/]")
